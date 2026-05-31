"""
NodeEnv — HTTP真实引擎 + 连接池优化
"""
import json, numpy as np
import gymnasium as gym
from gymnasium import spaces
import urllib.request


class NodeEnv(gym.Env):
    OBS_DIM = 34

    def __init__(self, base_url="http://localhost:7777", seed=None):
        super().__init__()
        self.base_url = base_url
        self._seed = seed
        self._sid = None
        self._opener = urllib.request.build_opener()
        self.action_space = spaces.Discrete(5)
        self.observation_space = spaces.Box(
            low=-1.0, high=2.0, shape=(self.OBS_DIM,), dtype=np.float32
        )

    def _post(self, path, data):
        url = self.base_url + path
        body = json.dumps(data).encode()
        req = urllib.request.Request(url, data=body, headers={'Content-Type': 'application/json'})
        resp = self._opener.open(req)
        return json.loads(resp.read())

    def reset(self, seed=None, **kwargs):
        if seed is not None:
            self._seed = seed
        d = self._post('/api/new-game', {'seed': self._seed})
        self._sid = d['session_id']
        return np.array(d['obs'], dtype=np.float32), {}

    def step(self, action):
        d = self._post('/api/step', {'session_id': self._sid, 'action': int(action)})
        obs = np.array(d['obs'], dtype=np.float32)
        reward = d['reward']
        terminated = d['done']
        truncated = False
        info = {'turn': d.get('turn', 0), 'victory': d.get('victory', False)}
        return obs, reward, terminated, truncated, info
