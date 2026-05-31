"""8进程批量实战 — pool.map返回值方案"""
import json, numpy as np, multiprocessing as mp, os, sys, time

MODEL_PATH = os.path.join(os.path.dirname(__file__) or '.', 'alphaqin', 'models', 'alphaqin_v8')
N_WORKERS = 8
GAMES = 13          # 每worker每批
TOTAL_TARGET = 5000
BATCHES = (TOTAL_TARGET + N_WORKERS*GAMES - 1) // (N_WORKERS*GAMES)

def worker(args):
    worker_id, games = args
    from stable_baselines3 import PPO
    from playwright.sync_api import sync_playwright
    
    model = PPO.load(MODEL_PATH)
    wins = 0; total = 0; win_t = []; lose_t = []; errors = 0
    KEYS_JS = "['han','zhao','wei','chu','yan','qi']"
    
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        for ep in range(games):
            pg = b.new_page()
            try:
                pg.goto("http://localhost:7891", timeout=15000, wait_until="networkidle")
                pg.evaluate("() => {document.getElementById('name-input').value='AlphaQin';Game.startNew()}")
                try: pg.wait_for_selector("#game-screen", state="visible", timeout=10000)
                except: pass
                pg.wait_for_timeout(1000)
                null_count = 0
                for _ in range(500):
                    s = pg.evaluate("""() => {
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
                        var atk=Game.attackableEnemies(),al={},ks="""+KEYS_JS+""";
                        for(var i=0;i<ks.length;i++){var k=ks[i];
                            al[k]={alive:s.alive?(s.alive[k]||false):false,
                                power:s.enemies&&s.enemies[k]?(s.enemies[k].p||0):0,
                                cap:s.enemies&&s.enemies[k]?(s.enemies[k].i||50):50};}
                        return {ok:1,S:s['稳定']||0,F:s['财政']||0,P:s['威望']||0,M:s['兵力']||0,
                            atWar:s.atWar||null,year:s.year||247,month:s.month||1,conquered:s.conquered||[],
                            attackable:atk,alive:al};}""")
                    if not s: null_count+=1
                    if null_count>50: break
                    if not s: pg.wait_for_timeout(200); continue
                    null_count=0
                    if s.get("g"):
                        total+=1; t=s["t"]
                        (win_t if s["v"] else lose_t).append(t)
                        if s["v"]: wins+=1
                        break
                    if s.get("ok"):
                        obs=np.zeros(34,dtype=np.float32); cp=s["M"]*1+s["S"]*.2+s["F"]*.1+s["P"]*.3
                        obs[0]=s["S"]/100;obs[1]=s["F"]/100;obs[2]=s["P"]/100;obs[3]=s["M"]/100;obs[4]=cp/150
                        idx=5; ks=['han','zhao','wei','chu','yan','qi']
                        for k in ks: obs[idx]=1.0 if s["alive"][k]["alive"] else 0.0; idx+=1
                        for k in ks: obs[idx]=s["alive"][k]["power"]/max(s["alive"][k]["cap"],1); idx+=1
                        obs[17]=max(0,(247-s["year"]))/26.0;obs[18]=(s["month"]-1)/11.0
                        obs[19]=len(s["conquered"])/6.0;obs[20]=0.7+len(s["conquered"])*0.1
                        if s["atWar"] and s["atWar"] in ks: obs[21+ks.index(s["atWar"])]=1.0
                        idx=27
                        for i,k in enumerate(ks):
                            if k in s["attackable"]: obs[idx+i]=1.0
                        idx+=6;obs[idx]=0.0
                        a,_=model.predict(obs,deterministic=True);a=int(a)
                        if a==4 and s["attackable"] and not s["atWar"]:
                            pg.evaluate("()=>{var a=Game.attackableEnemies();a.sort(function(x,y){return Game.state.enemies[x].p-Game.state.enemies[y].p});Game.startWar(a[0])}")
                        elif a==4:
                            pg.evaluate("Game.performAction(2)" if s["atWar"] else "Game.performAction(0)")
                        else:
                            pg.evaluate("Game.performAction("+str(a)+")")
                        pg.wait_for_timeout(30)
                        sw=pg.evaluate("()=>Game.state.atWar?1:0")
                        if sw: pg.evaluate("Game.performAction(2)");pg.wait_for_timeout(30)
                    else: pg.wait_for_timeout(100)
            except Exception as e: errors+=1
            finally:
                try: pg.close()
                except: pass
        b.close()
    return {"wins":wins,"total":total,"win_t":win_t,"lose_t":lose_t,"errors":errors}

if __name__ == "__main__":
    all_wins = 0; all_total = 0; all_wt = []; all_lt = []; all_err = 0
    t0 = time.time()
    
    for b in range(BATCHES):
        print(f"Batch {b+1}/{BATCHES}...")
        with mp.Pool(N_WORKERS) as pool:
            results = pool.map(worker, [(i, GAMES) for i in range(N_WORKERS)])
        for r in results:
            all_wins += r["wins"]; all_total += r["total"]
            all_wt.extend(r["win_t"]); all_lt.extend(r["lose_t"])
            all_err += r["errors"]
        print(f"  running: {all_total} games, {all_wins} wins")
    
    out = {"model":"V8","eps":all_total,"wins":all_wins}
    if all_wt: out["win_avg"]=f"{np.mean(all_wt):.0f}"; out["win_min"]=min(all_wt)
    if all_lt: out["lose_avg"]=f"{np.mean(all_lt):.0f}"
    out["elapsed"]=f"{time.time()-t0:.0f}s"
    with open("browser_verify_result_v8.txt","w",encoding="utf-8") as f: json.dump(out,f,ensure_ascii=False,indent=2)
    print(json.dumps(out,ensure_ascii=False,indent=2))