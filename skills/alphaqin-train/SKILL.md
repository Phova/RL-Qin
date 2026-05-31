---
name: alphaqin-train
description: AlphaQin PPO模型训练。SubprocVecEnv多进程CPU训练或CUDA GPU训练。当用户要求"训练"、"PPO"、"强化学习"时使用。
---

# AlphaQin 训练

## 环境

- Python 3.13+（GPU需CUDA torch）
- venv 中有 `stable-baselines3`, `gymnasium`, `numpy`, `tensorboard`
- 训练引擎：`alphaqin/env.py`（QinEnv，gymnasium接口）

## 训练策略

`alphaqin/baselines.py` 提供 CLI 入口，`run_eval.py` 可直接写训练脚本。

### 推荐参数（速通导向）

```python
from stable_baselines3 import PPO
from stable_baselines3.common.vec_env import SubprocVecEnv
from stable_baselines3.common.monitor import Monitor

model = PPO(
    "MlpPolicy", env, verbose=1, tensorboard_log="logs/PPO_v8",
    learning_rate=2e-4, n_steps=1024, batch_size=512, n_epochs=10,
    gamma=0.95, gae_lambda=0.95, clip_range=0.2, ent_coef=0.03,
    vf_coef=0.5, max_grad_norm=0.5,
    policy_kwargs={"net_arch": [256, 256, 128]},
    device="cpu",  # 小型MLP网络CPU更优
)
```

### 极速参数（48进程，大batch）

```
n_steps=256, batch_size=4096, n_epochs=3, N_ENVS=48
→ FPS ~17,000（24核Ultra 9），3000万步约29分钟
```

### GPU训练

```bash
# 安装CUDA torch（GTX 1080 Ti用cu118）
pip install torch --index-url https://download.pytorch.org/whl/cu118
# 验证
python -c "import torch; print(torch.cuda.is_available())"
```

GPU对于网络[256,256,128]收益有限（数据搬运开销>计算加速），**24核纯CPU更快**。

## 多进程训练脚本模板

```python
import os
from stable_baselines3 import PPO
from stable_baselines3.common.vec_env import SubprocVecEnv
from stable_baselines3.common.monitor import Monitor

TOTAL = 10_000_000  # 训练步数
N_ENVS = 24         # 并行环境数（≤ CPU核数）

def make_env(i):
    def _init():
        from alphaqin.env import QinEnv
        return Monitor(QinEnv(seed=1000 + i))
    return _init

if __name__ == "__main__":
    env = SubprocVecEnv([make_env(i) for i in range(N_ENVS)])

    model = PPO(
        "MlpPolicy", env, verbose=1, tensorboard_log="alphaqin/logs/PPO_vN",
        learning_rate=2e-4, n_steps=1024, batch_size=512, n_epochs=10,
        gamma=0.95, gae_lambda=0.95, clip_range=0.2, ent_coef=0.03,
        vf_coef=0.5, max_grad_norm=0.5,
        policy_kwargs={"net_arch": [256, 256, 128]},
        device="cpu",
    )

    model.learn(total_timesteps=TOTAL)
    model.save("alphaqin/models/alphaqin_vN")
    env.close()
```

> `__name__ == "__main__"` 必须——SubprocVecEnv在Windows上需要spawn方法。

## Reward设计关键

`alphaqin/env.py` 的 `_compute_reward` 使用速通导向：

| 项 | 值 | 目的 |
|------|:--:|------|
| 存活奖励 | 0.02/步 | 极低，不鼓励磨时间 |
| 效率惩罚 | -0.05/步 | 重度，鼓励速战速决 |
| 速通大奖 | ≤90回合 +400 | 极限速通重赏 |
| 灭国奖励 | 20/国 + 速度加成 | 快速灭国高回报 |
| 战争奖励 | 胜+1.2, 败-0.3 | 积极进攻 |

## 评估

```bash
# 模拟环境50局
python -c "from eval_model import *" 2>&1

# 浏览器实战100局（加载alphaqin-battle skill）
python run_eval.py
```

## 已归档模型

| 模型 | 步数 | 进程 | FPS | 模拟最优 |
|------|:--:|:--:|:--:|:--:|
| V5 speed | 500w | 2 | 2316 | 125 |
| V7 8proc | 1000w | 8 | 4360 | 126 |
| V8 48proc | 3000w | 48 | 17445 | 124 |
