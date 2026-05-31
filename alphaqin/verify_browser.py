"""
AlphaQin 浏览器验证 — Playwright 连接 localhost:7891 真实游戏
加载训练好的模型，在真实游戏环境中运行并评估
"""

import asyncio
import time
import sys
import numpy as np

# 添加项目路径
sys.path.insert(0, '.')

from alphaqin.env import QinEnv
from alphaqin.game_engine import ENEMY_KEYS, ENAME


async def evaluate_in_browser(model_path: str, num_episodes: int = 10):
    """
    在真实浏览器中运行 AlphaQin 模型。
    通过 page.evaluate 直接操作 Game 对象，比 DOM 操作更快。
    """
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        print("先安装: pip install playwright && playwright install chromium")
        return

    try:
        from stable_baselines3 import PPO
        model = PPO.load(model_path)
    except Exception as e:
        print(f"模型加载失败: {e}")
        return

    results = {"wins": 0, "total": 0, "turns": [], "conquered": []}

    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="chrome", headless=True)
        context = await browser.new_context()

        for ep in range(num_episodes):
            page = await context.new_page()
            try:
                await page.goto("http://localhost:7891", timeout=15000)
                await page.wait_for_selector("#name-input", timeout=5000)

                # 输入名字
                await page.fill("#name-input", f"AlphaQin_{ep}")
                # 点击"开辟新局"
                await page.click("button.btn.btn-primary")
                await page.wait_for_timeout(500)

                turn_count = 0
                game_over = False

                while not game_over and turn_count < 300:
                    # 读取游戏状态
                    state = await page.evaluate("""() => {
                        const s = Game.state;
                        return {
                            gameOver: s.gameOver,
                            victory: s.victory,
                            turn: s.turn,
                            稳定: s.稳定, 财政: s.财政, 威望: s.威望, 兵力: s.兵力,
                            atWar: s.atWar,
                            conquered: s.conquered,
                            enemies: Object.fromEntries(
                                ['han','zhao','wei','chu','yan','qi'].map(k =>
                                    [k, {alive: s.alive[k], power: s.enemies[k]?.p || 0}]
                                )
                            ),
                            pendingEvent: s.pendingEvent,
                            year: s.year,
                            month: s.month,
                        };
                    }""")

                    if state["gameOver"]:
                        game_over = True
                        if state["victory"]:
                            results["wins"] += 1
                        results["turns"].append(state["turn"])
                        results["conquered"].append(state["conquered"])
                        break

                    # 用 Python 环境构造观测（保持一致性）
                    # 同时处理弹窗
                    if state["pendingEvent"]:
                        await page.evaluate("""() => {
                            const pe = Game.state.pendingEvent;
                            if (pe.type === 'notice') Game.dismissNotice();
                            else if (pe.type === 'choice') Game.handleChoice(0);
                            else if (pe.type === 'surrender') Game.handleSurrender(false);
                        }""")
                        continue

                    # 构造观测向量用于模型推理
                    env = QinEnv()
                    # 填充模拟状态
                    s = env.engine.state if env.engine else None
                    obs = _construct_obs_from_browser(state)

                    # 模型推理
                    action, _ = model.predict(obs, deterministic=True)
                    action = int(action)

                    # 执行动作
                    action_names = ["发展农耕", "整顿吏治", "招募兵士", "纵横捭阖"]
                    if action < 4:
                        await page.evaluate(f"Game.performAction({action})")
                    elif action == 4:
                        # 讨伐 — 找最弱可讨伐国
                        await page.evaluate("""() => {
                            const att = Game.attackableEnemies();
                            if (att.length > 0) {
                                att.sort((a,b) => Game.state.enemies[a].p - Game.state.enemies[b].p);
                                Game.startWar(att[0]);
                            }
                        }""")

                    turn_count += 1
                    await page.wait_for_timeout(50)  # 小延迟

                results["total"] += 1

            except Exception as e:
                print(f"  Episode {ep} error: {e}")
            finally:
                await page.close()

        await browser.close()

    print(f"\n=== 浏览器验证结果 ===")
    print(f"  Wins: {results['wins']}/{results['total']}")
    if results["turns"]:
        print(f"  Avg turns: {np.mean(results['turns']):.0f}")
    if results["conquered"]:
        print(f"  Avg conquered: {np.mean([len(c) for c in results['conquered']]):.1f}/6")
    return results


def _construct_obs_from_browser(state: dict) -> np.ndarray:
    """从浏览器状态构造观测向量（简化版）"""
    obs = np.zeros(34, dtype=np.float32)
    idx = 0

    obs[0] = state["稳定"] / 100.0
    obs[1] = state["财政"] / 100.0
    obs[2] = state["威望"] / 100.0
    obs[3] = state["兵力"] / 100.0
    idx = 4

    # 综合国力近似
    cp = state["兵力"] * 1.0 + state["稳定"] * 0.2 + state["财政"] * 0.1 + state["威望"] * 0.3
    obs[idx] = cp / 150.0
    idx += 1

    for k in ENEMY_KEYS:
        obs[idx] = 1.0 if state["enemies"].get(k, {}).get("alive", False) else 0.0
        idx += 1

    for k in ENEMY_KEYS:
        pwr = state["enemies"].get(k, {}).get("power", 50)
        obs[idx] = pwr / 100.0
        idx += 1

    obs[idx] = (247 - state["year"]) / 26.0 if state["year"] <= 247 else 0.0
    idx += 1
    obs[idx] = (state["month"] - 1) / 11.0
    idx += 1
    obs[idx] = len(state["conquered"]) / 6.0
    idx += 1
    obs[idx] = 0.7 + len(state["conquered"]) * 0.1
    idx += 1

    # 战争 one-hot
    if state["atWar"]:
        war_idx = ENEMY_KEYS.index(state["atWar"]) if state["atWar"] in ENEMY_KEYS else -1
        if war_idx >= 0:
            obs[21 + war_idx] = 1.0
    idx += 6

    # 可讨伐 approximate
    idx += 6
    obs[idx] = 0.0  # 冷却
    idx += 1

    return obs


if __name__ == "__main__":
    model_path = "alphaqin/models/alphaqin_best"
    if len(sys.argv) > 1:
        model_path = sys.argv[1]

    print(f"AlphaQin 浏览器验证 — 模型: {model_path}")
    asyncio.run(evaluate_in_browser(model_path, num_episodes=5))
