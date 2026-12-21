"""Settings shared by the terminal and the combat worker."""

PASSIVE={'DEPRECATED_POTION','FAIRY_IN_A_BOTTLE','MOCK_DISCARD_AND_ADD_SHIVS_POTION'}
ROOMS={'LiveNormalMaxCombatSolveSeconds':'普通战','LiveEliteMaxCombatSolveSeconds':'精英战','LiveBossMaxCombatSolveSeconds':'Boss 战'}
GROWTH=dict(zip('HandOfGreed TheHunt Feed Royalties Alchemize GeneticAlgorithm TheScythe Goopy ForbiddenGrimoire MadScience ShowOff'.split(),
                '贪婪之手 狩猎 狂宴 王国资产 炼制药水 遗传算法 巨镰 Goopy 禁忌魔典 疯狂科学 炫技'.split()))
RELICS=dict(zip('HappyFlower FakeHappyFlower Pendulum PollinousCore PenNib Nunchaku TuningFork JossPaper IronClub GalacticDust MeatOnTheBone'.split(),
                zip('开心小花 开心小花？？？ 摆动球 花粉核心 钢笔尖 双截棍 音叉 金纸 铁棒 星系尘埃 带骨肉'.split(),(3,5,3,4,10,10,10,5,4,10,2))))
MODES={'Smart':'智能','Disabled':'保护','Force':'强制'}
BOSS={'ProgressionFirst':'通关优先','MinimizeHpLoss':'最低战损'}
THEFT={'Auto':'跟随求解器','PreserveResources':'保牌保钱','LetEscape':'放走'}
DEFAULTS=dict(MaxCombatSolveSeconds=300,SearchMaxDegreeOfParallelism=0,
    PredictPotionReward=True,RelicStrategyEnabled=True,IgnoreLongTermRewards=False,
    BrightestFlameMaxHpLossLimit=-1,ActTransitionBossHpStrategy='ProgressionFirst',
    FinalBossHpStrategy='ProgressionFirst',StopAtAcceptableBattleHpLoss=True,
    AcceptableBattleHpLoss=0,TheftPolicy='Auto')
LIMITS=dict(MaxCombatSolveSeconds=(1,600),SearchMaxDegreeOfParallelism=(0,16),
            BrightestFlameMaxHpLossLimit=(-1,99),AcceptableBattleHpLoss=(0,99))
CHOICES=dict(ActTransitionBossHpStrategy=BOSS,FinalBossHpStrategy=BOSS,TheftPolicy=THEFT)
for key in ROOMS:
    DEFAULTS[key]=0
    LIMITS[key]=(0,600)
for key in GROWTH:
    DEFAULTS[key]=0
    LIMITS[key]=(0,99)
for key,(_,period) in RELICS.items():
    DEFAULTS.update({key:False,key+'Min':period-1,key+'Max':period-1,key+'Cost':0})
    LIMITS.update({key+'Min':(0,period-1),key+'Max':(0,period-1),key+'Cost':(0,99)})

def potion(i,name):
    return f'slot:{i}:{name}'

def validate(values,slots):
    for key,value in values.items():
        if key in CHOICES:
            valid=value in CHOICES[key]
        elif key in LIMITS:
            lo,hi=LIMITS[key]
            valid=type(value) is int and lo<=value<=hi
        elif key in DEFAULTS or key=='auto':
            valid=type(value) is bool
        elif key=='interval':
            valid=value in (3,5,10,20,30)
        elif key.startswith('hp:') and key[3:] and all(c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_' for c in key[3:]):
            valid=type(value) is int and -1<=value<=99
        else:
            valid=key in [potion(i,p) for i,p in enumerate(slots) if p] and value in MODES
        if not valid:raise ValueError('设置无效或药水已改变 '+key)
    for key,(name,_) in RELICS.items():
        if values.get(key+'Min',DEFAULTS[key+'Min'])>values.get(key+'Max',DEFAULTS[key+'Max']):
            raise ValueError(name+' 的最小值不能超过最大值')

def policy(values,slots):
    v={**DEFAULTS,**values}
    out={k:v[k] for k in DEFAULTS if k not in GROWTH and not any(k.startswith(r) for r in RELICS)}
    for key in ROOMS:
        if not out[key]:del out[key]
    if not out['SearchMaxDegreeOfParallelism']:del out['SearchMaxDegreeOfParallelism']
    if out['BrightestFlameMaxHpLossLimit']<0:del out['BrightestFlameMaxHpLossLimit']
    if out['TheftPolicy']=='Auto':del out['TheftPolicy']
    out['GrowthBudgets']={k:v[k] for k in GROWTH}
    out['RelicCounterRules']=[dict(Id=k,Enabled=True,Minimum=v[k+'Min'],Maximum=v[k+'Max'],HpAllowance=v[k+'Cost'],Priority=1)
                              for k in RELICS if v[k]]
    out['PotionDirectives']=[dict(Slot=i,PotionId=p,Directive=v[potion(i,p)]) for i,p in enumerate(slots)
                             if p and p not in PASSIVE and v.get(potion(i,p),'Smart')!='Smart']
    out['PotionHpThresholdOverrides']={k[3:]:n for k,n in v.items() if k.startswith('hp:') and n>=0}
    return out

UI_KEYS=("net","foresee","step","loot")
