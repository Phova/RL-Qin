"""
AlphaQin Gymnasium 环境 — 对接 GameEngine
状态向量 ~34维，离散动作空间 5 类
"""

import numpy as np
import gymnasium as gym
from gymnasium import spaces
from typing import Optional, Tuple, Dict, Any

from .game_engine import GameEngine, ENEMY_KEYS, ENAME, _effect_multiplier, _danger_thresholds


class QinEnv(gym.Env):
    """
    《我是秦始皇》强化学习环境。

    动作空间: Discrete(5)
      0: 发展农耕
      1: 整顿吏治
      2: 招募兵士
      3: 纵横捭阖
      4: 发起讨伐（自动选最弱可讨伐国）

    弹窗自动处理：notice→dismiss, choice→选更优项（比较净收益），surrender→拒绝
    """

    metadata = {"render_modes": ["human", "ansi"]}

    # 状态向量维度
    OBS_DIM = 34

    def __init__(self, seed: Optional[int] = None, render_mode: Optional[str] = None):
        super().__init__()
        self.engine: Optional[GameEngine] = None
        self._seed = seed
        self.render_mode = render_mode

        # 动作: 0-4
        self.action_space = spaces.Discrete(5)

        # 观测: 固定长度向量
        self.observation_space = spaces.Box(
            low=-1.0, high=2.0, shape=(self.OBS_DIM,), dtype=np.float32
        )

        # 累计奖励追踪
        self._episode_reward = 0.0
        self._prev_combined_power = 0.0

    def reset(self, seed: Optional[int] = None, **kwargs) -> Tuple[np.ndarray, Dict]:
        if seed is not None:
            self._seed = seed
        self.engine = GameEngine(name="AlphaQin", seed=self._seed)
        self._episode_reward = 0.0
        self._prev_combined_power = self.engine.combined_power()

        obs = self._get_obs()
        info = self._get_info()
        return obs, info

    def step(self, action: int) -> Tuple[np.ndarray, float, bool, bool, Dict]:
        assert self.engine is not None
        assert 0 <= action < 5

        # 记录操作前国力
        prev_cp = self.engine.combined_power()
        prev_conquered = len(self.engine.state.conquered)

        # 检查是否需要先处理弹窗
        self._auto_handle_pending()

        if self.engine.is_terminal():
            # 游戏已结束，返回当前状态
            obs = self._get_obs()
            reward = 0.0
            return obs, reward, True, False, self._get_info()

        # 执行主操作
        if action == 4:
            # 发起讨伐 — 自动选最弱可讨伐国
            attackable = self.engine.attackable_enemies()
            if attackable:
                # 按国力升序选最弱
                target = min(attackable, key=lambda k: self.engine.state.enemies[k]["p"])
                self.engine.start_war(target)
                if self.engine.is_at_war():
                    # 讨伐开始后立即执行战斗
                    self._run_war_turn()
            else:
                # 无可讨伐国 — 视为无效动作，默认改为发展农耕
                self.engine.perform_action(0)
        else:
            self.engine.perform_action(action)

        # 自动处理后操作弹窗
        self._auto_handle_pending()

        # 如果在战争中且仍存活，继续自动战斗
        if self.engine.is_at_war() and not self.engine.is_terminal():
            self._run_war_turn()

        # 再次清理弹窗
        self._auto_handle_pending()

        # 计算奖励
        reward = self._compute_reward(prev_cp, prev_conquered)
        self._episode_reward += reward

        obs = self._get_obs()
        terminated = self.engine.is_terminal()
        truncated = False  # 无时间截断
        info = self._get_info()

        if self.render_mode == "human":
            self._render_human()
        elif self.render_mode == "ansi":
            print(self._render_ansi())

        return obs, reward, terminated, truncated, info

    def _run_war_turn(self):
        """在战争中执行一回合（执行招募兵士以继续战斗，或执行随机策略）"""
        if not self.engine.is_at_war() or self.engine.is_terminal():
            return
        # 战争中的操作——默认招募兵士（战争效果：兵力+20 但财政-12 稳定-8）
        # 这相当于 AI 在战争中只招募兵士
        self.engine.perform_action(2)  # 招募兵士（战时效果更好）
        self._auto_handle_pending()

    def _auto_handle_pending(self):
        """自动处理弹窗"""
        while self.engine.state.pendingEvent and not self.engine.is_terminal():
            pe = self.engine.state.pendingEvent
            if pe["type"] == "notice":
                self.engine.dismiss_notice()
            elif pe["type"] == "choice":
                # 选净收益更高的选项
                ch = pe["ev"]["ch"]
                best_i = 0
                best_net = -999
                for i, c in enumerate(ch):
                    net = sum(c["e"].values())
                    if net > best_net:
                        best_net = net
                        best_i = i
                self.engine.handle_choice(best_i)
                # 事件结果 notice
                if self.engine.state.pendingEvent and self.engine.state.pendingEvent["type"] == "notice":
                    self.engine.dismiss_notice()
            elif pe["type"] == "surrender":
                # 总是拒绝求和——要么灭国全收益，要么战死
                self.engine.handle_surrender(False)
            else:
                break

    def _compute_reward(self, prev_cp: float, prev_conquered: int) -> float:
        s = self.engine.state
        reward = 0.0
        conquered_now = len(s.conquered)

        # 1. 存活奖励（极低，不鼓励磨时间）
        reward += 0.02

        # 2. 回合效率惩罚（重度，鼓励速战速决）
        reward -= 0.05

        # 3. 国力变化
        curr_cp = self.engine.combined_power()
        reward += (curr_cp - prev_cp) * 0.15

        # 4. 灭国奖励 + 速度加成（加倍）
        if conquered_now > prev_conquered:
            bonus = 20.0 * (conquered_now - prev_conquered)
            speed_bonus = max(0, (100 - s.turn) * 0.3)
            reward += bonus + speed_bonus

        # 5. 讨伐引导：大幅激励进攻
        if s.atWar and not s.gameOver:
            reward += 0.5  # 讨伐中存活
            if s.warLog:
                last = s.warLog[-1]
                if last.get("win"):
                    reward += 1.2  # 小胜奖励
                    if last.get("ed", 0) > 0:
                        reward += last["ed"] * 0.12  # 伤害奖励
                else:
                    reward -= 0.3

        # 6. 胜利/失败 — 速通重奖
        if s.gameOver:
            if s.victory:
                base = 150.0
                if s.turn <= 90:
                    bonus = 400.0  # 极限速通
                elif s.turn <= 110:
                    bonus = 300.0
                elif s.turn <= 140:
                    bonus = 200.0
                else:
                    bonus = 100.0
                reward += base + bonus
            else:
                reward -= 15.0

        # 7. 安全 / 危险
        dt = _danger_thresholds(conquered_now)
        for attr, val, key in [("稳定", s.稳定, "稳定"), ("财政", s.财政, "财政"), ("威望", s.威望, "威望")]:
            if val < dt[key]:
                reward -= 1.5
            elif val > dt[key] * 1.3:
                reward += 0.03

        # 8. 属性上限惩罚
        for attr, val in [("稳定", s.稳定), ("财政", s.财政), ("威望", s.威望), ("兵力", s.兵力)]:
            if val > 85:
                reward -= 0.2

        # 9. 入侵惩罚
        if s.pendingEvent and s.pendingEvent["type"] == "notice":
            ev = s.pendingEvent.get("ev", {})
            if "来犯" in str(ev.get("t", "")):
                reward -= 5.0

        return reward

    def _get_obs(self) -> np.ndarray:
        """构建固定维度状态向量"""
        s = self.engine.state
        obs = np.zeros(self.OBS_DIM, dtype=np.float32)
        idx = 0

        # [0:4] 四项属性 / 100
        obs[0] = s.稳定 / 100.0
        obs[1] = s.财政 / 100.0
        obs[2] = s.威望 / 100.0
        obs[3] = s.兵力 / 100.0
        idx = 4

        # [4] 综合国力 / 150
        obs[idx] = self.engine.combined_power() / 150.0
        idx += 1

        # [5:11] 六国存活 (0/1)
        for k in ENEMY_KEYS:
            obs[idx] = 1.0 if s.alive[k] else 0.0
            idx += 1

        # [11:17] 六国国力 / 各自上限
        for k in ENEMY_KEYS:
            cap = s.enemies[k]["i"] if s.enemies[k]["i"] > 0 else 100.0
            obs[idx] = s.enemies[k]["p"] / cap
            idx += 1

        # [17] 年份编码 (247→0, 221→26)
        obs[idx] = (247 - s.year) / 26.0 if s.year <= 247 else 0.0
        idx += 1

        # [18] 月份 / 12
        obs[idx] = (s.month - 1) / 11.0
        idx += 1

        # [19] 已灭国数 / 6
        obs[idx] = len(s.conquered) / 6.0
        idx += 1

        # [20] 当前倍率
        obs[idx] = _effect_multiplier(len(s.conquered))
        idx += 1

        # [21:28] 战争状态 one-hot
        war_idx_map = {k: i for i, k in enumerate(ENEMY_KEYS)}
        if s.atWar and s.atWar in war_idx_map:
            obs[idx + war_idx_map[s.atWar]] = 1.0
        else:
            pass  # 全0 = 无战争
        idx += 6

        # [28:34] 可讨伐 one-hot
        attackable = self.engine.attackable_enemies()
        for i, k in enumerate(ENEMY_KEYS):
            if k in attackable:
                obs[idx + i] = 1.0
        idx += 6

        # [34] 入侵冷却比例
        turns_since_invasion = s.turn - s.lastInvasionTurn
        obs[idx] = min(turns_since_invasion / 12.0, 1.0)
        idx += 1

        assert idx == self.OBS_DIM, f"维度不匹配: {idx} != {self.OBS_DIM}"
        return obs

    def _get_info(self) -> Dict[str, Any]:
        s = self.engine.state
        return {
            "turn": s.turn,
            "year": s.year,
            "combined_power": self.engine.combined_power(),
            "conquered": len(s.conquered),
            "victory": s.victory,
            "episode_reward": self._episode_reward,
        }

    def action_masks(self) -> np.ndarray:
        """返回动作掩码: 有效=1, 无效=0"""
        mask = np.ones(5, dtype=np.float32)
        # 如果游戏结束，所有动作无效
        if self.engine.is_terminal():
            return np.zeros(5, dtype=np.float32)
        # 讨伐：需要至少一个可讨伐国且不在战争中
        if not self.engine.attackable_enemies() or self.engine.is_at_war():
            mask[4] = 0.0
        # 如果有弹窗，只能先处理弹窗（通过 auto_handle 实现）
        return mask

    def _render_human(self):
        s = self.engine.state
        print(f"══════ 回合 {s.turn} | 公元前{s.year}年 {s.month}月 ══════")
        print(f"  稳定:{s.稳定:.0f} 财政:{s.财政:.0f} 威望:{s.威望:.0f} 兵力:{s.兵力:.0f}")
        print(f"  综合国力:{self.engine.combined_power():.1f}  倍率:×{_effect_multiplier(len(s.conquered))}")
        print(f"  已灭:{[ENAME[k] for k in s.conquered]}")
        if s.atWar:
            en = s.enemies[s.atWar]
            print(f"  ⚔ 讨伐{ENAME[s.atWar]}中 —— 敌国国力:{en['p']:.0f}")
        if s.pendingEvent:
            pe = s.pendingEvent
            print(f"  📜 弹窗 [{pe['type']}]: {pe.get('ev', {}).get('t', '?')}")
        print()

    def _render_ansi(self) -> str:
        s = self.engine.state
        lines = []
        lines.append(f"T{s.turn} | {s.year}BC M{s.month} | 稳{s.稳定:.0f} 财{s.财政:.0f} 威{s.威望:.0f} 兵{s.兵力:.0f} | CP:{self.engine.combined_power():.1f}")
        if s.conquered:
            lines.append(f"  灭:{','.join(ENAME[k] for k in s.conquered)}")
        if s.atWar:
            lines.append(f"  伐{ENAME[s.atWar]} 敌:{s.enemies[s.atWar]['p']:.0f}")
        if s.gameOver:
            lines.append(f"  {'🏆胜利' if s.victory else '💀覆灭'}")
        return "\n".join(lines)

    def close(self):
        self.engine = None


# ============================================================
# 注册环境
# ============================================================

# Gymnasium 注册（可选）
try:
    gym.envs.registration.register(
        id="AlphaQin-v0",
        entry_point="alphaqin.env:QinEnv",
        nondeterministic=True,
    )
except Exception:
    pass  # 重复注册忽略


# ============================================================
# 快速测试
# ============================================================

if __name__ == "__main__":
    env = QinEnv(render_mode="human")

    print("=== 随机策略 10 回合测试 ===")
    obs, info = env.reset(seed=123)
    print(f"初始观测维度: {obs.shape}")

    total_reward = 0.0
    for step in range(10):
        # 随机动作（考虑 mask）
        action = env.action_space.sample()
        obs, reward, terminated, truncated, info = env.step(action)
        total_reward += reward
        if terminated:
            break

    print(f"\n10步后:")
    print(f"  累积奖励: {total_reward:.2f}")
    print(f"  回合数: {info['turn']}")
    print(f"  综合国力: {info['combined_power']:.1f}")
    print(f"  已灭国: {info['conquered']}")
    env.close()
