"""
《我是秦始皇》游戏逻辑复刻 — 严格对标 index.html 中的 JS 原版
所有数值、公式、事件与 JS 版本保持一致
"""

import random
import math
from typing import Optional, List, Dict, Tuple, Any
from dataclasses import dataclass, field


# ============================================================
# 常量
# ============================================================

ENEMY_KEYS = ['han', 'zhao', 'wei', 'chu', 'yan', 'qi']
ENAME = {'han': '韩', 'zhao': '赵', 'wei': '魏', 'chu': '楚', 'yan': '燕', 'qi': '齐'}

# 四项操作 [和平效果, 战时效果]
ACTIONS = [
    {"id": 0, "n": "发展农耕", "d": "劝课农桑，充实府库",
     "稳定": 6, "财政": 9, "威望": -2, "兵力": -3,
     "w稳定": 4, "w财政": 6, "w威望": 0, "w兵力": -5},
    {"id": 1, "n": "整顿吏治", "d": "严明法度，整饬官场",
     "稳定": 9, "财政": -4, "威望": 4, "兵力": -3,
     "w稳定": 8, "w财政": -6, "w威望": 3, "w兵力": -2},
    {"id": 2, "n": "招募兵士", "d": "征召壮丁，扩充军备",
     "稳定": -5, "财政": -10, "威望": 1, "兵力": 14,
     "w稳定": -8, "w财政": -12, "w威望": 0, "w兵力": 20},
    {"id": 3, "n": "纵横捭阖", "d": "遣使列国，权衡外交",
     "稳定": 3, "财政": 2, "威望": 7, "兵力": -5,
     "w稳定": 2, "w财政": 0, "w威望": 4, "w兵力": -3},
]

# 敌国国力历史曲线
ENEMY_CURVES = {
    'han':  [[247, 55], [240, 50], [236, 45], [233, 40], [230, 0]],
    'zhao': [[247, 88], [240, 85], [236, 82], [233, 88], [232, 86], [230, 80], [229, 70], [228, 0]],
    'wei':  [[247, 70], [240, 65], [236, 62], [233, 60], [230, 55], [225, 0]],
    'chu':  [[247, 100], [240, 98], [236, 95], [233, 92], [230, 90], [227, 85], [225, 95], [224, 80], [223, 0]],
    'yan':  [[247, 62], [240, 60], [236, 58], [233, 55], [230, 55], [227, 50], [226, 40], [225, 35], [222, 0]],
    'qi':   [[247, 80], [240, 78], [236, 75], [233, 72], [230, 70], [227, 68], [225, 65], [222, 62], [221, 0]],
}

# 历史事件
EVENTS = [
    {"y": 246, "m": 2, "id": "zhengguo", "t": "郑国渠", "d": "韩人郑国献修渠之策，称可灌田万顷。然此乃疲秦之计。",
     "ch": [
         {"t": "将计就计，全力修渠", "e": {"稳定": 5, "财政": -10}, "r": "渠成，关中为沃野。秦益富强，然修渠数年耗资巨大。"},
         {"t": "识破奸计，驱逐郑国", "e": {"威望": 4, "财政": 3}, "r": "郑国被逐。秦失大兴水利之机，然国库未损。"},
     ]},
    {"y": 241, "m": 6, "id": "hezong", "t": "五国合纵", "d": "楚赵魏韩卫五国联军攻秦，兵临函谷关！",
     "ch": [
         {"t": "主动出击，迎头痛击", "e": {"兵力": -12, "威望": 10}, "r": "秦军大破联军。诸侯震恐，数年不敢西向。"},
         {"t": "固守函谷，以逸待劳", "e": {"兵力": -5, "稳定": -5, "财政": -8}, "r": "联军久攻不下，粮尽退兵。然秦亦损耗不轻。"},
     ]},
    {"y": 240, "m": 5, "id": "qin-zhao-240", "t": "秦攻赵", "d": "秦将桓齮伐赵，取平阳、武城。赵国力受损。", "ef": {"e": "zhao", "d": -12}},
    {"y": 239, "m": 8, "id": "chengjiao", "t": "成蟜叛变", "d": "王弟成蟜率军在前线叛变降赵！朝野震动。",
     "ch": [
         {"t": "派重兵围剿", "e": {"兵力": -10, "威望": 8, "稳定": 5}, "r": "成蟜被诛，叛军平定。王权威严得以巩固。"},
         {"t": "政治招抚", "e": {"兵力": -3, "威望": -8, "稳定": -5}, "r": "部分叛军归降，成蟜逃亡赵国，后患无穷。"},
     ]},
    {"y": 238, "m": 4, "id": "laolai", "t": "嫪毐之乱", "d": "长信侯嫪毐伪造太后玺印发兵作乱！",
     "ch": [
         {"t": "果断镇压，以正国法", "e": {"稳定": -3, "威望": 10, "兵力": -5}, "r": "车裂嫪毐，灭其宗族。朝野肃然。"},
         {"t": "暗中妥协，暂避锋芒", "e": {"稳定": -15, "威望": -10}, "r": "叛乱虽平，然国威扫地，人心浮动。"},
     ]},
    {"y": 237, "m": 1, "id": "lvbuwei", "t": "吕不韦免相", "d": "相国吕不韦坐嫪毐事免。嬴政亲政，大权独揽。", "ef": {"稳定": 6, "威望": 12}},
    {"y": 237, "m": 10, "id": "zhuke", "t": "谏逐客书", "d": "宗室议逐客卿。李斯上书《谏逐客书》。",
     "ch": [
         {"t": "采纳李斯，收回逐客令", "e": {"威望": 12, "稳定": 6, "财政": 5}, "r": "广纳天下贤才，秦日益强。"},
         {"t": "坚持逐客，以固宗室", "e": {"威望": -10, "稳定": -6, "财政": -10}, "r": "人才流失，六国坐收渔利。"},
     ]},
    {"y": 233, "m": 7, "id": "hanfei", "t": "韩非入秦", "d": "韩公子非入秦献策，李斯进谗。",
     "ch": [
         {"t": "任用韩非，以才治国", "e": {"稳定": 6, "威望": 6}, "r": "韩非献策，法度愈明。然李斯心生妒忌。"},
         {"t": "听信李斯，囚禁韩非", "e": {"威望": -4}, "r": "韩非死于狱中。天下才士寒心。"},
     ]},
    {"y": 232, "m": 3, "id": "limu-lose", "t": "李牧败秦", "d": "赵将李牧大破秦军于番吾。秦遭遇统一路上最强对手。", "ef": {"e": "zhao", "d": 5}},
    {"y": 230, "m": 3, "id": "hist-han", "t": "秦灭韩（史实）", "d": "内史腾攻韩，虏韩王安。", "ef": {"e": "han", "d": -28}},
    {"y": 229, "m": 1, "id": "wangjian", "t": "王翦论兵", "d": "王翦请兵六十万伐赵。朝中议论纷纷。",
     "ch": [
         {"t": "信任王翦，倾国之力", "e": {"兵力": 18, "财政": -14, "稳定": -4}, "r": "王翦率大军出关，势不可挡。"},
         {"t": "量力而行，分批进击", "e": {"兵力": 6, "财政": -4}, "r": "稳妥推进，但进度缓慢。"},
     ]},
    {"y": 228, "m": 10, "id": "hist-zhao", "t": "秦灭赵（史实）", "d": "王翦大破赵军，克邯郸，虏赵王迁。", "ef": {"e": "zhao", "d": -28}},
    {"y": 227, "m": 5, "id": "jingke", "t": "荆轲刺秦", "d": "燕太子丹遣荆轲入秦，图穷匕首见！",
     "ch": [
         {"t": "镇定自若，绕柱走脱", "e": {"威望": 12}, "r": "荆轲事败被杀。天下震怖秦王之威。"},
         {"t": "惊慌失措，幸得臣救", "e": {"威望": -6, "稳定": -4}, "r": "虽侥幸脱险，然狼狈之态传遍天下。"},
     ]},
    {"y": 226, "m": 4, "id": "yan-fall", "t": "燕都陷落", "d": "秦军攻破燕都蓟城，燕王逃亡辽东。", "ef": {"e": "yan", "d": -18}},
    {"y": 225, "m": 2, "id": "hist-wei", "t": "秦灭魏（史实）", "d": "王贲引水灌大梁，魏王假降。", "ef": {"e": "wei", "d": -28}},
    {"y": 224, "m": 4, "id": "wangjian-chu", "t": "王翦伐楚", "d": "王翦率六十万大军南征楚国。",
     "ch": [
         {"t": "全力支持王翦", "e": {"兵力": 14, "财政": -10}, "r": "坚壁不出，待楚军懈怠，一举破之。"},
         {"t": "保留兵力，小规模进击", "e": {"兵力": 4, "财政": 3}, "r": "试探性进攻，双方僵持。"},
     ]},
    {"y": 223, "m": 8, "id": "hist-chu", "t": "秦灭楚（史实）", "d": "王翦、蒙武大破楚军，虏楚王负刍。", "ef": {"e": "chu", "d": -28}},
    {"y": 222, "m": 6, "id": "hist-yan", "t": "秦灭燕（史实）", "d": "王贲攻辽东，虏燕王喜。", "ef": {"e": "yan", "d": -28}},
    {"y": 221, "m": 1, "id": "hist-qi", "t": "秦灭齐（史实）", "d": "王贲自燕南攻齐，齐王建降。", "ef": {"e": "qi", "d": -28}},
]
EVENTS.sort(key=lambda e: (e["y"], e["m"]))

# 入侵区段
INVASION_RANGES = [
    {"startY": 236, "endY": 234, "threshold": 55, "enemy": "zhao", "desc": "赵将庞煖趁秦国内不稳，率边骑南下攻秦"},
    {"startY": 233, "endY": 232, "threshold": 55, "enemy": "zhao", "desc": "赵将李牧率精锐边骑西进，欲挫秦锐气"},
    {"startY": 230, "endY": 228, "threshold": 60, "enemy": None, "desc": "秦军疲弱之态显露，列国蠢蠢欲动，欲趁势反扑"},
    {"startY": 227, "endY": 226, "threshold": 55, "enemy": "yan", "desc": "燕太子丹联合诸侯残部，趁秦尚未恢复，发兵报复"},
    {"startY": 225, "endY": 224, "threshold": 65, "enemy": "chu", "desc": "楚国地广兵多，闻秦力衰，倾国之力北上伐秦"},
]

# 覆灭故事
DEFEAT_STORIES = {
    "稳定": [
        "苛政猛于虎，黔首不堪其苦。关中遍地烽火，戍卒叫、函谷举，大秦基业崩于内乱。",
        "秦法严苛，民力已竭。泗上亭长出身的刘邦斩白蛇起义，六国旧贵族趁势复燃，大秦二世而亡。",
        "骊山陵、长城、驰道……万民疲于徭役。陈胜吴广揭竿而起，天下云集响应，嬴姓江山轰然倒塌。",
    ],
    "财政": [
        "府库如洗，百官俸禄无着。函谷关外列国虎视，关内饥民相食。无财不聚兵，无粮不养士，大秦在饥寒中分崩离析。",
        "国库枯竭，军士粮饷断绝。戍边将士闻讯溃散，长城防线形同虚设。列国趁虚而入，咸阳城破只在旦夕。",
        "连年征战耗空国力，赋税已征至十年之后。百姓鬻儿卖女，朝堂却无钱发俸。大厦将倾，无人愿守。",
    ],
    "威望": [
        "王权旁落，政令不出咸阳宫。吕不韦余党与宗室勾连，权臣逼宫，少年秦王沦为阶下之囚。嬴姓江山，名存实亡。",
        "诸侯视秦如无物，六国使节耻于入咸阳。朝中无人可托，军中无人可用。孤家寡人，终被天下所弃。",
        "天下共主之威荡然无存。列国合纵伐秦，朝中无人敢战、无人愿战。咸阳城门大开之日，便是秦祀断绝之时。",
    ],
}

# 讨伐覆灭故事
CONQUEST_DEFEAT_STORIES = {
    "han": [
        "秦军远征韩，粮道被断，全军覆没于异国他乡。咸阳门户大开，韩铁骑长驱直入。",
        "将帅贪功冒进，韩诱敌深入，秦军陷入重围。尸横遍野，无人生还。嬴姓江山，断送在一场鲁莽的讨伐之中。",
        "韩以逸待劳，秦军久攻不下，师老兵疲。一夜间营啸溃散，韩乘势反击，直取咸阳。",
    ],
    "zhao": [
        "秦军远征赵，粮道被断，全军覆没于异国他乡。咸阳门户大开，赵铁骑长驱直入。",
        "将帅贪功冒进，赵诱敌深入，秦军陷入重围。尸横遍野，无人生还。嬴姓江山，断送在一场鲁莽的讨伐之中。",
        "赵以逸待劳，秦军久攻不下，师老兵疲。一夜间营啸溃散，赵乘势反击，直取咸阳。",
    ],
    "wei": [
        "秦军远征魏，粮道被断，全军覆没于异国他乡。咸阳门户大开，魏铁骑长驱直入。",
        "将帅贪功冒进，魏诱敌深入，秦军陷入重围。尸横遍野，无人生还。嬴姓江山，断送在一场鲁莽的讨伐之中。",
        "魏以逸待劳，秦军久攻不下，师老兵疲。一夜间营啸溃散，魏乘势反击，直取咸阳。",
    ],
    "chu": [
        "秦军远征楚，粮道被断，全军覆没于异国他乡。咸阳门户大开，楚铁骑长驱直入。",
        "将帅贪功冒进，楚诱敌深入，秦军陷入重围。尸横遍野，无人生还。嬴姓江山，断送在一场鲁莽的讨伐之中。",
        "楚以逸待劳，秦军久攻不下，师老兵疲。一夜间营啸溃散，楚乘势反击，直取咸阳。",
    ],
    "yan": [
        "秦军远征燕，粮道被断，全军覆没于异国他乡。咸阳门户大开，燕铁骑长驱直入。",
        "将帅贪功冒进，燕诱敌深入，秦军陷入重围。尸横遍野，无人生还。嬴姓江山，断送在一场鲁莽的讨伐之中。",
        "燕以逸待劳，秦军久攻不下，师老兵疲。一夜间营啸溃散，燕乘势反击，直取咸阳。",
    ],
    "qi": [
        "秦军远征齐，粮道被断，全军覆没于异国他乡。咸阳门户大开，齐铁骑长驱直入。",
        "将帅贪功冒进，齐诱敌深入，秦军陷入重围。尸横遍野，无人生还。嬴姓江山，断送在一场鲁莽的讨伐之中。",
        "齐以逸待劳，秦军久攻不下，师老兵疲。一夜间营啸溃散，齐乘势反击，直取咸阳。",
    ],
}


# ============================================================
# 辅助函数 (对标 JS)
# ============================================================

def _rand(a: int, b: int) -> int:
    """对标 JS Math.floor(Math.random()*(b-a+1))+a"""
    return random.randint(a, b)


def _clamp(v: float, mn: float, mx: float) -> float:
    return max(mn, min(mx, v))


def _cp(stability, finance, prestige, military):
    """综合国力：对标 JS cp(st)"""
    return military * 1.0 + stability * 0.2 + finance * 0.1 + prestige * 0.3


def _effect_multiplier(conquered_count: int) -> float:
    """操作效果倍率：对标 JS effectMultiplier"""
    return 0.7 + conquered_count * 0.1


def _enemy_base_year_power(key: str, year: int) -> int:
    """敌国国力上限，对标 JS enemyBaseYearPower"""
    pts = ENEMY_CURVES.get(key)
    if not pts:
        return 60
    for i in range(len(pts)):
        y_val, p_val = pts[i]
        next_y = pts[i + 1][0] if i + 1 < len(pts) else -1
        if year <= y_val and year > next_y:
            return p_val
    return pts[0][1] if pts else 60


def _danger_thresholds(conquered_count: int) -> Dict[str, int]:
    """年度考核阈值，对标 JS dangerT"""
    return {
        "稳定": 20 + conquered_count * 5,
        "财政": 15 + conquered_count * 5,
        "威望": 15 + conquered_count * 5,
        "兵力": 15 + conquered_count * 5,  # 保留但不用于覆灭判定
    }


# ============================================================
# 游戏状态
# ============================================================

@dataclass
class GameState:
    """完整游戏状态 — 对标 JS Game.state"""
    id: str = ""
    name: str = "AlphaQin"
    age: int = 13
    year: int = 247
    month: int = 1
    turn: int = 0

    # 四项属性
    稳定: float = 45.0
    财政: float = 35.0
    威望: float = 20.0
    兵力: float = 30.0

    # 敌国 {key: {"p": current_power, "i": cap}}
    enemies: Dict[str, Dict[str, float]] = field(default_factory=dict)
    alive: Dict[str, bool] = field(default_factory=dict)

    # 战争状态
    atWar: Optional[str] = None  # None 或 enemy_key
    warLog: List[Dict] = field(default_factory=list)

    # 进度
    conquered: List[str] = field(default_factory=list)
    eventsTriggered: List[str] = field(default_factory=list)
    pendingEvent: Optional[Dict] = None

    # 入侵冷却
    lastInvasionTurn: int = -12

    # 结局
    gameOver: bool = False
    victory: bool = False
    defeatReason: Optional[str] = None
    defeatStory: Optional[str] = None


# ============================================================
# 游戏引擎
# ============================================================

class GameEngine:
    """完整游戏引擎 — 对标 JS Game 对象"""

    def __init__(self, name: str = "AlphaQin", seed: Optional[int] = None):
        if seed is not None:
            random.seed(seed)
        self.state: GameState = self._init_state(name)
        self._step_reward: float = 0.0  # 上一步的奖励
        self._pending_event: Optional[Dict] = None  # 当前待处理的弹窗

    def _init_state(self, name: str) -> GameState:
        s = GameState(name=name)
        for k in ENEMY_KEYS:
            p = _enemy_base_year_power(k, 247)
            s.enemies[k] = {"p": float(p), "i": float(p)}
            s.alive[k] = True
        return s

    # ---- 属性访问 ----
    def combined_power(self) -> float:
        return _cp(self.state.稳定, self.state.财政, self.state.威望, self.state.兵力)

    def is_at_war(self) -> bool:
        return self.state.atWar is not None

    def attackable_enemies(self) -> List[str]:
        cpv = self.combined_power()
        return [k for k in ENEMY_KEYS
                if self.state.alive[k] and cpv >= self.state.enemies[k]["p"] * 1.0]

    # ---- 核心操作 ----
    def perform_action(self, action_id: int):
        """对标 JS Game.performAction — notice不阻塞操作(JS中setTimeout异步)"""
        if self.state.gameOver:
            self._step_reward = 0.0
            return
        # JS中自动效果事件用setTimeout异步通知，不阻塞操作。choice/surrender才需要处理
        if self.state.pendingEvent:
            if self.state.pendingEvent["type"] == "notice":
                self.dismiss_notice()
            else:
                self._step_reward = 0.0
                return

        act = ACTIONS[action_id]
        at_war = self.is_at_war()
        keys = ["稳定", "财政", "威望", "兵力"]
        mult = _effect_multiplier(len(self.state.conquered))

        # 选择战时/和平效果
        base_eff = {}
        for k in keys:
            wk = f"w{k}" if at_war else k
            base_eff[k] = act[wk]

        # 应用效果 + ±2 随机
        eff = {}
        for k in keys:
            eff[k] = math.floor(base_eff[k] * mult) + _rand(-2, 2)

        # 修改属性
        for k in keys:
            setattr(self.state, k, _clamp(getattr(self.state, k) + eff[k], 0, 100))

        # 更新敌国国力（刷新上限 + 非战争国恢复）
        for k in ENEMY_KEYS:
            if not self.state.alive[k]:
                continue
            # 刷新上限
            self.state.enemies[k]["i"] = float(_enemy_base_year_power(k, self.state.year))
            # 非战争敌方恢复
            if self.state.atWar != k:
                self.state.enemies[k]["p"] = min(
                    self.state.enemies[k]["i"],
                    self.state.enemies[k]["p"] + _rand(0, 2)
                )

        # 战斗检定 / 入侵检查
        if at_war:
            self._combat_roll()
        else:
            self._check_invasion()

        # 检查灭国
        self._check_destruction()

        # 推进时间
        self.state.turn += 1
        self.state.month += 2
        if self.state.month > 12:
            self.state.month -= 12
            self.state.year -= 1
            self.state.age += 1

        # 年度考核
        if self.state.turn > 0 and self.state.turn % 6 == 0:
            self._yearly_check()
            if self.state.gameOver:
                return

        # 历史事件
        self._check_events()

        # 胜利条件
        if not self.state.gameOver and len(self.state.conquered) == 6:
            self.state.gameOver = True
            self.state.victory = True

    # ---- 发起讨伐 ----
    def start_war(self, enemy_key: str) -> bool:
        """对标 JS Game.startWar"""
        if enemy_key not in self.attackable_enemies():
            return False
        if self.is_at_war():
            return False
        self.state.atWar = enemy_key
        self.state.warLog = []
        return True

    # ---- 战斗检定 ----
    def _combat_roll(self):
        """对标 JS Game.combatRoll"""
        ek = self.state.atWar
        if ek is None:
            return
        en = self.state.enemies[ek]
        cpv = self.combined_power()
        epv = round(en["p"])
        thresh = _clamp(math.floor(40 + (cpv - epv) * 0.3), 5, 85)
        roll = _rand(1, 100)
        win = roll <= thresh

        if win:
            ed = 6 + _rand(2, 10)
            pd = 3 + _rand(1, 5)
            en["p"] = max(0, round(en["p"]) - ed)
            self.state.兵力 = max(0, self.state.兵力 - pd)
        else:
            pd = 10 + _rand(2, 15)
            ed = 1 + _rand(0, 2)
            self.state.兵力 = max(0, self.state.兵力 - pd)
            en["p"] = max(0, round(en["p"]) - ed)

        self.state.warLog.append({
            "turn": self.state.turn, "roll": roll, "thresh": thresh,
            "win": win, "ed": ed, "pd": pd,
        })

        # 求和弹窗
        if en["p"] > 0 and en["p"] < en["i"] * 0.15:
            self.state.pendingEvent = {"type": "surrender", "ek": ek, "enName": ENAME[ek]}

        # 讨伐覆灭
        if not self.state.gameOver and self.state.兵力 <= 0 and en["p"] > 0:
            self.state.gameOver = True
            self.state.victory = False
            self.state.defeatReason = f"讨伐{ENAME[ek]}兵败，全军覆没"
            stories = CONQUEST_DEFEAT_STORIES.get(ek, CONQUEST_DEFEAT_STORIES["han"])
            self.state.defeatStory = random.choice(stories)

    # ---- 敌国入侵 ----
    def _check_invasion(self):
        """对标 JS Game.checkInvasion"""
        if self.state.pendingEvent or self.state.gameOver:
            return
        if self.state.turn - self.state.lastInvasionTurn < 6:
            return
        cpv = self.combined_power()

        for rng in INVASION_RANGES:
            if self.state.year > rng["startY"] or self.state.year < rng["endY"]:
                continue
            if cpv >= rng["threshold"]:
                continue

            ek = rng["enemy"]
            if ek is None:
                candidates = [k for k in ENEMY_KEYS if self.state.alive[k]]
                if not candidates:
                    return
                ek = random.choice(candidates)

            if not self.state.alive.get(ek, False):
                continue

            dmg_m = _rand(6, 15)
            dmg_s = _rand(3, 8)
            dmg_p = _rand(1, 4)
            self.state.兵力 = max(0, self.state.兵力 - dmg_m)
            self.state.稳定 = max(0, self.state.稳定 - dmg_s)
            self.state.威望 = max(0, self.state.威望 - dmg_p)
            self.state.lastInvasionTurn = self.state.turn
            self.state.pendingEvent = {
                "type": "notice",
                "ev": {"t": f"{ENAME[ek]}来犯！", "d": f"{rng['desc']}。损兵{dmg_m}，民心动摇{dmg_s}，威望受损{dmg_p}。",
                       "id": f"invasion_{rng['startY']}"},
            }
            break

    # ---- 灭国检查 ----
    def _check_destruction(self):
        """对标 JS Game.checkDestruction"""
        for k in ENEMY_KEYS:
            if self.state.alive[k] and self.state.enemies[k]["p"] <= 0:
                self.state.alive[k] = False
                self.state.enemies[k]["p"] = 0
                if k not in self.state.conquered:
                    self.state.conquered.append(k)
                if self.state.atWar == k:
                    self.state.atWar = None
                    self.state.warLog = []
                    self.state.稳定 = _clamp(self.state.稳定 + 8, 0, 100)
                    self.state.财政 = _clamp(self.state.财政 + 6, 0, 100)
                    self.state.威望 = _clamp(self.state.威望 + 18, 0, 100)
                    self.state.兵力 = _clamp(self.state.兵力 + 4, 0, 100)

    # ---- 年度考核 ----
    def _yearly_check(self):
        """对标 JS Game.yearlyCheck"""
        dt = _danger_thresholds(len(self.state.conquered))
        reasons = []
        fail_keys = []

        if self.state.稳定 < dt["稳定"]:
            reasons.append(f"稳定度仅{math.floor(self.state.稳定)}")
            fail_keys.append("稳定")
        if self.state.财政 < dt["财政"]:
            reasons.append(f"府库空虚(财政{math.floor(self.state.财政)})")
            fail_keys.append("财政")
        if self.state.威望 < dt["威望"]:
            reasons.append(f"威望扫地(仅{math.floor(self.state.威望)})")
            fail_keys.append("威望")
        # 兵力不再导致覆灭

        if reasons:
            self.state.gameOver = True
            self.state.victory = False
            self.state.defeatReason = "；".join(reasons)
            pk = random.choice(fail_keys)
            stories = DEFEAT_STORIES.get(pk, DEFEAT_STORIES["稳定"])
            self.state.defeatStory = random.choice(stories)

    # ---- 事件处理 ----
    def _check_events(self):
        """对标 JS Game.checkEvents"""
        if self.state.pendingEvent:
            return
        for ev in EVENTS:
            if ev["id"] in self.state.eventsTriggered:
                continue
            if self.state.year < ev["y"] or (self.state.year == ev["y"] and self.state.month >= ev["m"]):
                self.state.eventsTriggered.append(ev["id"])

                if "ef" in ev:
                    ef = ev["ef"]
                    if "e" in ef and self.state.alive.get(ef["e"], False):
                        bonus = -12 if self.state.atWar == ef["e"] else 0
                        self.state.enemies[ef["e"]]["p"] = max(
                            0, self.state.enemies[ef["e"]]["p"] + ef.get("d", 0) + bonus
                        )
                        self._check_destruction()
                    elif "稳定" in ef or "财政" in ef or "威望" in ef or "兵力" in ef:
                        if ef.get("稳定", 0):
                            self.state.稳定 = _clamp(self.state.稳定 + ef["稳定"], 0, 100)
                        if ef.get("财政", 0):
                            self.state.财政 = _clamp(self.state.财政 + ef["财政"], 0, 100)
                        if ef.get("威望", 0):
                            self.state.威望 = _clamp(self.state.威望 + ef["威望"], 0, 100)
                        if ef.get("兵力", 0):
                            self.state.兵力 = _clamp(self.state.兵力 + ef["兵力"], 0, 100)
                    # notice
                    self.state.pendingEvent = {"type": "notice", "ev": ev}

                elif "ch" in ev:
                    self.state.pendingEvent = {"type": "choice", "ev": ev}
                    break  # 一次只处理一个选择事件
                # 如果还有 notice 待处理，break 等 dismiss
                if self.state.pendingEvent:
                    break

    # ---- 弹窗处理 ----
    def handle_choice(self, choice_index: int):
        """对标 JS Game.handleChoice — 含checkDestruction+checkEvents+结果notice"""
        pe = self.state.pendingEvent
        if not pe or pe["type"] != "choice":
            return
        ch = pe["ev"]["ch"][choice_index]
        if not ch:
            return
        e = ch["e"]
        if e.get("稳定", 0):
            self.state.稳定 = _clamp(self.state.稳定 + e["稳定"], 0, 100)
        if e.get("财政", 0):
            self.state.财政 = _clamp(self.state.财政 + e["财政"], 0, 100)
        if e.get("威望", 0):
            self.state.威望 = _clamp(self.state.威望 + e["威望"], 0, 100)
        if e.get("兵力", 0):
            self.state.兵力 = _clamp(self.state.兵力 + e["兵力"], 0, 100)
        # JS: this.state.pendingEvent=null;this.checkDestruction();this.checkEvents();
        self.state.pendingEvent = None
        self._check_destruction()
        self._check_events()
        # JS: setTimeout(()=>this.showNotice(rn),200) — 结果通知
        rn = {"type": "notice", "ev": {**pe["ev"], "d": ch["r"], "isResult": True}}
        self.state.pendingEvent = rn

    def handle_surrender(self, accept: bool):
        """对标 JS Game.handleSurrender — 含checkEvents"""
        pe = self.state.pendingEvent
        if not pe or pe["type"] != "surrender":
            return
        if accept:
            self.state.稳定 = _clamp(self.state.稳定 + 4, 0, 100)
            self.state.财政 = _clamp(self.state.财政 + 3, 0, 100)
            self.state.威望 = _clamp(self.state.威望 + 8, 0, 100)
            self.state.兵力 = _clamp(self.state.兵力 + 1, 0, 100)
            self.state.atWar = None
            self.state.warLog = []
        self.state.pendingEvent = None
        self._check_events()  # JS: this.checkEvents() after surrender

    def dismiss_notice(self):
        """对标 JS Game.dismissNotice"""
        self.state.pendingEvent = None

    def sue_for_peace(self):
        """对标 JS Game.sueForPeace"""
        if not self.is_at_war() or self.state.gameOver:
            return
        ek = self.state.atWar
        en = self.state.enemies[ek]
        cpv = self.combined_power()
        epv = round(en["p"])
        thresh = _clamp(math.floor(30 + (cpv - epv) * 0.3), 5, 70)
        roll = _rand(1, 100)
        success = roll <= thresh

        if success:
            self.state.稳定 = _clamp(self.state.稳定 + 2, 0, 100)
            self.state.财政 = _clamp(self.state.财政 + 1, 0, 100)
            self.state.威望 = _clamp(self.state.威望 - 4, 0, 100)
            self.state.atWar = None
            self.state.warLog = []
            self.state.pendingEvent = {
                "type": "notice",
                "ev": {"t": "求和成功", "d": f"{ENAME[ek]}国接受求和。秦割地赔款，虽保社稷，然国威大损。",
                       "id": f"peace_{ek}"},
            }
        else:
            self.state.威望 = _clamp(self.state.威望 - 6, 0, 100)
            self.state.兵力 = _clamp(self.state.兵力 - 3, 0, 100)
            self.state.warLog.append({
                "turn": self.state.turn, "roll": roll, "thresh": thresh,
                "win": False, "ed": 0, "pd": 0, "isPeace": True,
            })
            self.state.pendingEvent = {
                "type": "notice",
                "ev": {"t": "求和被拒", "d": f"{ENAME[ek]}国断然拒绝，嘲笑秦人无胆。使节被逐，军心受挫。",
                       "id": f"peace_fail_{ek}"},
            }

    # ---- 序列化 (用于 RL 环境) ----
    def get_observation(self) -> Dict:
        """返回结构化观测，用于 RL 状态编码"""
        s = self.state
        return {
            "stats": {
                "稳定": s.稳定, "财政": s.财政, "威望": s.威望, "兵力": s.兵力,
                "combined_power": self.combined_power(),
            },
            "enemies": {k: {"alive": s.alive[k], "power": s.enemies[k]["p"], "cap": s.enemies[k]["i"]}
                        for k in ENEMY_KEYS},
            "meta": {
                "year": s.year, "month": s.month, "turn": s.turn,
                "age": s.age, "conquered_count": len(s.conquered),
                "multiplier": _effect_multiplier(len(s.conquered)),
                "at_war": s.atWar,
                "attackable": self.attackable_enemies(),
            },
            "flags": {
                "gameOver": s.gameOver,
                "victory": s.victory,
                "defeatReason": s.defeatReason,
                "pendingEvent": s.pendingEvent["type"] if s.pendingEvent else None,
            },
        }

    def is_terminal(self) -> bool:
        return self.state.gameOver


# ============================================================
# 快速测试
# ============================================================

if __name__ == "__main__":
    engine = GameEngine(seed=42)
    print(f"初始综合国力: {engine.combined_power():.1f}")
    print(f"可讨伐国: {engine.attackable_enemies()}")

    # 执行几回合
    for i in range(10):
        engine.perform_action(0)  # 发展农耕
        # 处理弹窗
        while engine.state.pendingEvent:
            pe = engine.state.pendingEvent
            if pe["type"] == "notice":
                engine.dismiss_notice()
            elif pe["type"] == "choice":
                engine.handle_choice(0)
            elif pe["type"] == "surrender":
                engine.handle_surrender(True)

    print(f"\n10回合后:")
    print(f"  综合国力: {engine.combined_power():.1f}")
    print(f"  稳定:{engine.state.稳定:.0f} 财政:{engine.state.财政:.0f} 威望:{engine.state.威望:.0f} 兵力:{engine.state.兵力:.0f}")
    print(f"  年份: 公元前{engine.state.year}年 {engine.state.month}月")
    print(f"  倍率: ×{_effect_multiplier(len(engine.state.conquered))}")
