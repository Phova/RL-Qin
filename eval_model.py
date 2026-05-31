"""AlphaQin 评估 — 胜败分统，追求理论最优"""
import numpy as np
from alphaqin.env import QinEnv
from stable_baselines3 import PPO
from collections import defaultdict

MODEL = "alphaqin/models/alphaqin_best"  # Eval最佳
model = PPO.load(MODEL)

win_turns = []
lose_turns = []
actions = defaultdict(int)

N = 50
for ep in range(N):
    env = QinEnv(); obs, _ = env.reset(seed=1000 + ep)
    for _ in range(300):
        a, _ = model.predict(obs, deterministic=True)
        actions[int(a)] += 1
        obs, r, term, trunc, _ = env.step(int(a))
        if term or trunc: break
    s = env.engine.state
    (win_turns if s.victory else lose_turns).append(s.turn)
    env.close()

anames = {0:"农耕",1:"吏治",2:"征兵",3:"纵横",4:"讨伐"}
print(f"=== {MODEL.rsplit('/',1)[-1]} — {N}局 ===")
print(f"胜: {len(win_turns)}局  avg={np.mean(win_turns):.0f}  min={min(win_turns)}  max={max(win_turns)}" if win_turns else "胜: 0")
print(f"败: {len(lose_turns)}局  avg={np.mean(lose_turns):.0f}  min={min(lose_turns)}  max={max(lose_turns)}" if lose_turns else "败: 0")
print(f"理论最优: {min(win_turns) if win_turns else 'N/A'} 回合")
print(f"动作: {' '.join(f'{anames[k]}{actions[k]}' for k in sorted(actions))}")
