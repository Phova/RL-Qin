"""
AlphaQin 改进版 SmartHeuristic — 对标 README 推荐策略
"""

import numpy as np
from typing import Optional
from .game_engine import _danger_thresholds


class RandomPolicy:
    def predict(self, obs: np.ndarray, mask: Optional[np.ndarray] = None) -> int:
        if mask is not None and np.any(mask > 0):
            valid = np.where(mask > 0)[0]
            return int(np.random.choice(valid))
        return int(np.random.randint(0, 5))


class SmartHeuristic:
    """
    README 推荐策略:
      - 开局先发展农耕 3-4 次稳住财政
      - 然后招募兵士至 55+
      - 国力足够后讨伐最弱国
      - 交替整顿吏治/纵横捭阖补四维
    """
    def __init__(self):
        self._farm_count = 0

    def predict(self, obs: np.ndarray, mask: Optional[np.ndarray] = None) -> int:
        stable = obs[0] * 100
        finance = obs[1] * 100
        prestige = obs[2] * 100
        military = obs[3] * 100
        cp = obs[4] * 150
        conquered = max(0, min(6, int(obs[19] * 6 + 0.5)))
        has_war = np.any(obs[21:27] > 0.5)
        can_attack = (mask is None or mask[4] > 0)

        # 战争 → 自动招兵（环境会处理）
        if has_war:
            return 2

        dt = _danger_thresholds(conquered)

        # === 阶段0：紧急救援 ===
        # 财政极低时无论如何先补
        if finance < dt["财政"] + 5:
            return 0  # 发展农耕
        if stable < dt["稳定"] + 5:
            return 1  # 整顿吏治
        if prestige < dt["威望"] + 5:
            return 3  # 纵横捭阖

        # === 阶段1：开局积累 (0 灭国) ===
        if conquered == 0:
            # 先发展农耕 3-4 次积累财政基础
            if self._farm_count < 3:
                self._farm_count += 1
                return 0  # 发展农耕
            # 穿插整顿吏治
            if stable < 50:
                return 1
            # 财政稳固后征兵到55+
            if military < 55:
                if finance > 30:
                    return 2  # 招募兵士
                else:
                    return 0  # 继续补财政
            # 兵力够了 → 讨伐
            if can_attack:
                return 4
            # 提升威望
            if prestige < 30:
                return 3
            return 2  # 继续征兵

        # === 阶段2：滚雪球 (1+ 灭国) ===
        # 优先拉升威望到安全线
        if prestige < dt["威望"] + 8:
            return 3
        # 兵力维护
        if military < 40:
            return 2 if finance > 25 else 0
        # 讨伐
        if can_attack and military >= 40:
            return 4
        # 平衡
        if finance < dt["财政"] + 8:
            return 0
        if stable < dt["稳定"] + 8:
            return 1
        if military < 50:
            return 2 if finance > 25 else 0

        # 默认征兵
        return 2 if finance > 20 else 0
