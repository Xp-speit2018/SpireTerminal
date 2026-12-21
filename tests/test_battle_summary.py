import json
import mobile
from journal import Journal
import tower_ui as ui

start=dict(kind='Combat',act_index=1,floor=24,current='6.3 Elite',hp=70,max_hp=81,gold=100,
           relics=['HAPPY_FLOWER'],relic_state=[2],history={'damage_taken':2,'hp_healed':1})
j=Journal()
j.observe(start,None)
j.observe(dict(start,hp=56,healing=[dict(source='CHOSEN_CHEESE',amount=1)],timeline=[['使用','SWIFT_POTION']]),None)
j=Journal.load(json.loads(json.dumps(j.dump())),j.d)
end=dict(start,kind='Reward',hp=63,max_hp=82,gold=102,healing=[dict(source='BURNING_BLOOD',amount=6)],relic_state=[0],
         history={'damage_taken':16,'hp_healed':8},timeline=[['升级','BASH+'],['融化','ANCHOR']])
j.observe(end,None)
b=j.battle
assert (b['loss'],b['heal'],b['gold'])==(14,7,2)
assert [x[0] for x in b['items']]==['使用','升级','融化','遗物计数']
text=ui.battle_summary(b).source.plain
assert '70/81 → 63/82' in text and '−14' in text and '+7' in text
j.observe(dict(end,gold=127,timeline=[['金币','127']]),None)
assert j.battle==b and j.battle['gold']==2
j.observe(dict(end,kind='Map',timeline=[]),None)
assert j.battle is None
assert b['healing']==[('CHOSEN_CHEESE',1),('BURNING_BLOOD',6)]
from journal import battle_result
partial=battle_result(start,end,[],end['healing'])
assert partial['healing'][-1]==(None,1)
assert not battle_result(start,end,[],end['healing']*2)['healing']
print(text)
