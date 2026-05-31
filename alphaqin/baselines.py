"""
AlphaQin 基线策略 + 评估 + PPO训练
"""

import numpy as np
import os
import time
from typing import Optional
from collections import defaultdict

from .env import QinEnv
from .strategies import RandomPolicy, SmartHeuristic


# ============================================================
# 评估
# ============================================================

def evaluate_policy(env_fn, policy, episodes=100, max_steps=500, verbose=True):
    results = {
        "wins": 0, "losses": 0, "turns": [], "conquered": [],
        "rewards": [], "final_cp": [], "loss_reasons": [],
    }
    for ep in range(episodes):
        env = env_fn()
        obs, _ = env.reset(seed=1000 + ep)
        total_r = 0.0
        for _ in range(max_steps):
            mask = env.action_masks()
            action = policy.predict(obs, mask)
            obs, r, term, trunc, _ = env.step(int(action))
            total_r += r
            if term or trunc:
                break
        s = env.engine.state
        results["turns"].append(s.turn)
        results["conquered"].append(len(s.conquered))
        results["rewards"].append(total_r)
        results["final_cp"].append(env.engine.combined_power())
        if s.victory:
            results["wins"] += 1
        else:
            results["losses"] += 1
            results["loss_reasons"].append(s.defeatReason or "?")
        env.close()

    r = results
    r["win_rate"] = r["wins"] / episodes
    r["avg_turns"] = np.mean(r["turns"])
    r["avg_conquered"] = np.mean(r["conquered"])
    r["avg_reward"] = np.mean(r["rewards"])
    r["avg_final_cp"] = np.mean(r["final_cp"])

    if verbose:
        print(f"  Win: {r['win_rate']:.1%} ({r['wins']}/{episodes})")
        print(f"  Avg turns: {r['avg_turns']:.0f}  Avg conquered: {r['avg_conquered']:.1f}/6")
        print(f"  Avg reward: {r['avg_reward']:.1f}  Avg final CP: {r['avg_final_cp']:.0f}")
        if r["loss_reasons"]:
            rc = defaultdict(int)
            for reason in r["loss_reasons"]:
                rc[reason[:40]] += 1
            print(f"  Top losses: {dict(sorted(rc.items(), key=lambda x:-x[1])[:3])}")
    return r


# ============================================================
# PPO 训练
# ============================================================

def train_ppo(total_timesteps=1_000_000, save_path=None, log_dir=None, n_envs=4):
    try:
        from stable_baselines3 import PPO
        from stable_baselines3.common.vec_env import DummyVecEnv
        from stable_baselines3.common.callbacks import EvalCallback, CheckpointCallback
        from stable_baselines3.common.monitor import Monitor
    except ImportError:
        print("pip install stable-baselines3 first")
        return None

    base = os.path.dirname(__file__)
    if save_path is None:
        save_path = os.path.join(base, "models", "alphaqin_ppo")
    if log_dir is None:
        log_dir = os.path.join(base, "logs")

    os.makedirs(os.path.dirname(save_path), exist_ok=True)
    os.makedirs(log_dir, exist_ok=True)

    env = DummyVecEnv([lambda i=i: Monitor(QinEnv(seed=1000+i)) for i in range(n_envs)])
    eval_env = Monitor(QinEnv(seed=9999))

    model = PPO(
        "MlpPolicy", env, verbose=1, tensorboard_log=log_dir,
        learning_rate=2e-4, n_steps=1024, batch_size=128, n_epochs=10,
        gamma=0.95, gae_lambda=0.95, clip_range=0.2, ent_coef=0.03,
        vf_coef=0.5, max_grad_norm=0.5,
        policy_kwargs={"net_arch": [256, 256, 128]},
    )

    print(f"\nPPO: {total_timesteps:,} steps, {n_envs} envs, net [256,256,128], gamma=0.97, ent=0.02")

    eval_cb = EvalCallback(eval_env, best_model_save_path=os.path.dirname(save_path),
                           log_path=log_dir, eval_freq=max(total_timesteps//(n_envs*20), 5000),
                           n_eval_episodes=10, deterministic=True)
    ckpt_cb = CheckpointCallback(save_freq=max(total_timesteps//(n_envs*5), 10000),
                                 save_path=os.path.dirname(save_path), name_prefix="alphaqin")

    t0 = time.time()
    model.learn(total_timesteps=total_timesteps, callback=[eval_cb, ckpt_cb])
    model.save(save_path)
    print(f"Done in {time.time()-t0:.0f}s. Saved to {save_path}")

    env.close()
    eval_env.close()
    return model


def analyze_model(model_path, episodes=50):
    try:
        from stable_baselines3 import PPO
    except ImportError:
        print("pip install stable-baselines3 first")
        return
    model = PPO.load(model_path)

    class MP:
        def predict(self, obs, mask=None):
            a, _ = model.predict(obs, deterministic=True)
            return int(a)

    return evaluate_policy(QinEnv, MP(), episodes=episodes)


# ============================================================
# CLI
# ============================================================

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval", action="store_true")
    ap.add_argument("--train", action="store_true")
    ap.add_argument("--analyze", type=str)
    ap.add_argument("--steps", type=int, default=1_000_000)
    ap.add_argument("--episodes", type=int, default=100)
    ap.add_argument("--envs", type=int, default=4)
    args = ap.parse_args()

    if args.eval:
        print("=== Random ===")
        evaluate_policy(QinEnv, RandomPolicy(), episodes=min(args.episodes, 30))
        print("\n=== SmartHeuristic ===")
        evaluate_policy(QinEnv, SmartHeuristic(), episodes=args.episodes)
    elif args.train:
        train_ppo(total_timesteps=args.steps, n_envs=args.envs)
    elif args.analyze:
        analyze_model(args.analyze, episodes=args.episodes)
    else:
        print("=== Quick Eval (20 eps each) ===")
        print("\n--- Random ---")
        evaluate_policy(QinEnv, RandomPolicy(), episodes=20)
        print("\n--- SmartHeuristic ---")
        evaluate_policy(QinEnv, SmartHeuristic(), episodes=20)
