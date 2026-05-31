---
name: alphaqin-battle
description: AlphaQin RL模型浏览器实战验证。连接7891端口真实游戏，Playwright驱动AI操作，统计胜败回合。当用户要求"实战"、"浏览器验证"、"7891"、"跑模型"时使用。
---

# AlphaQin 浏览器实战

## 环境

- 游戏: `localhost:7891`
- Python: `venv`（已装 `playwright`, `stable-baselines3`, `numpy`）
- Chrome: `channel="chrome"`, headless
- 模型: `alphaqin/models/alphaqin_v8`

## 单局流程

### 1. 开局
```python
pg.goto("http://localhost:7891", timeout=15000, wait_until="networkidle")
pg.evaluate("()=>{document.getElementById('name-input').value='AlphaQin';Game.startNew()}")
try: pg.wait_for_selector("#game-screen", state="visible", timeout=10000)
except: pass
pg.wait_for_timeout(1000)
```

### 2. 取状态（一次 evaluate 全搞定）
调用下面的 JS，返回 `null`=未就绪，`{g:1,...}`=终局，`{ok:1,...}`=正常。弹窗在 JS 内自动处理完毕。

```javascript
var s=Game.state; if(!s) return null;
if(s.gameOver) return {g:1,v:s.victory,t:s.turn};
var pe=s.pendingEvent;
while(pe){
    if(pe.type==='notice') Game.dismissNotice();
    else if(pe.type==='choice'){var b=0,bn=-1e9,ch=pe.ev.ch;
        for(var i=0;i<ch.length;i++){var c=ch[i],n=(c.e['稳定']||0)+(c.e['财政']||0)+(c.e['威望']||0)+(c.e['兵力']||0);if(n>bn){bn=n;b=i}}
        Game.handleChoice(b);}
    else if(pe.type==='surrender') Game.handleSurrender(false);
    pe=s.pendingEvent}
var atk=Game.attackableEnemies(),al={},ks=['han','zhao','wei','chu','yan','qi'];
for(var i=0;i<ks.length;i++){var k=ks[i];
    al[k]={alive:s.alive?(s.alive[k]||false):false,
        power:s.enemies&&s.enemies[k]?(s.enemies[k].p||0):0,
        cap:s.enemies&&s.enemies[k]?(s.enemies[k].i||50):50};}
return {ok:1,S:s['稳定']||0,F:s['财政']||0,P:s['威望']||0,M:s['兵力']||0,
    atWar:s.atWar||null,year:s.year||247,month:s.month||1,conquered:s.conquered||[],
    attackable:atk,alive:al};
```

### 3. 拼观测 → 推理 → 执行

```python
# 观测 34维
obs = np.zeros(34, dtype=np.float32); cp = s["M"]*1 + s["S"]*.2 + s["F"]*.1 + s["P"]*.3
obs[0]=s["S"]/100; obs[1]=s["F"]/100; obs[2]=s["P"]/100; obs[3]=s["M"]/100; obs[4]=cp/150
idx=5; ks=['han','zhao','wei','chu','yan','qi']
for k in ks: obs[idx]=1.0 if s["alive"][k]["alive"] else 0.0; idx+=1
for k in ks: obs[idx]=s["alive"][k]["power"]/max(s["alive"][k]["cap"],1); idx+=1
obs[17]=max(0,(247-s["year"]))/26.0; obs[18]=(s["month"]-1)/11.0
obs[19]=len(s["conquered"])/6.0; obs[20]=0.7+len(s["conquered"])*0.1
if s["atWar"] and s["atWar"] in ks: obs[21+ks.index(s["atWar"])]=1.0
idx=27
for i,k in enumerate(ks):
    if k in s["attackable"]: obs[idx+i]=1.0
idx+=6; obs[idx]=0.0

# 推理
a, _ = model.predict(obs, deterministic=True); a = int(a)

# 执行
if a==4 and s["attackable"] and not s["atWar"]:
    pg.evaluate("()=>{var a=Game.attackableEnemies();a.sort(function(x,y){return Game.state.enemies[x].p-Game.state.enemies[y].p});Game.startWar(a[0])}")
elif a==4:
    pg.evaluate("Game.performAction(2)" if s["atWar"] else "Game.performAction(0)")
else:
    pg.evaluate("Game.performAction("+str(a)+")")
pg.wait_for_timeout(30)

# 战争额外征兵
sw = pg.evaluate("()=>Game.state.atWar?1:0")
if sw: pg.evaluate("Game.performAction(2)"); pg.wait_for_timeout(30)
```

### 4. 护 loop
```python
null_count = 0
for _ in range(500):
    s = pg.evaluate(上面的JS)
    if not s: null_count += 1
    if null_count > 50: break
    if not s: pg.wait_for_timeout(200); continue
    null_count = 0
    # ... 步骤3 ...
```

## 多进程并发

直接用 `run_eval.py`，改顶部参数即可：

```python
MODEL_PATH = "alphaqin/models/alphaqin_v8"
N_WORKERS = 8     # 进程数（8稳定，≥12可能卡）
GAMES = 13        # 每 worker 局数
TOTAL_TARGET = 100
```

运行：`python run_eval.py`

worker 内：每个进程独立 `PPO.load` + `chromium.launch`，不要共享全局对象。结果写入 `browser_verify_result.txt`。

## 避坑

| 坑 | 对策 |
|---|---|
| `Game.startNew()` 比 DOM 点击可靠 | 始终用 JS 调用 |
| `s.alive` 可能不存在（旧版） | `s.alive?(s.alive[k]\|\|false):false` |
| 敌方归一化分母 | 用 `cap`（初始兵力 `i`）而非硬编码 100 |
| `attackableEnemies()` 不含当前战争目标 | `startWar` 前检查 `!atWar` |
| headless 下 setTimeout 被节流 | 用 `wait_for_timeout` 不依赖 JS timer |
| 连续 null>50 | 退出，防止死循环 |
| JS 语法 | `var` 不用 `let/const`，`'` 不用 `"`，不用 `?.` `??` |

## 动作映射

| a | 含义 | 浏览器调用 |
|---|---|---|
| 0 | 发展农耕 | `Game.performAction(0)` |
| 1 | 整顿吏治 | `Game.performAction(1)` |
| 2 | 招募兵士 | `Game.performAction(2)` |
| 3 | 纵横捭阖 | `Game.performAction(3)` |
| 4 | 发起讨伐 | `startWar(最弱可讨伐国)`；无可讨伐时 fallback 到 0；战争中 fallback 到 2 |
