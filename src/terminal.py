import sys,json,subprocess,secrets,re,os
from pathlib import Path
from portable import ROOT as root,RESOURCES
os.chdir(root)
host=RESOURCES/'host'
save=root/'terminal115-save.json'
from language import tables,boss_name
names={}
for t in ['ancients','cards','monsters','relics','potions']:
 for k,v in tables[t].items():
  if k.endswith(('.title','.name')):names[k.rsplit('.',1)[0]]=v
# Keep the driver's Verb vocabulary separate from item IDs. The wire renderer
# consumes these source labels before the terminal localizes the final text.
ACTION_LABELS=dict(Invalid='无效操作',EndTurn='结束回合',UndoEndTurn='撤销结束回合',
 PlayCard='打出',UsePotion='使用药水',DiscardPotion='丢弃药水',Travel='前往',
 SelectCard='选择卡牌',ConfirmSelection='确认选择',Cancel='取消',Skip='跳过',
 ChooseOption='选择',PickOfferCard='抓',Proceed='继续',OpenChest='打开宝箱',CrystalClick='点击水晶球')
names.update(ACTION_LABELS)
names.update(dict(LIGHTNING_ORB="闪电",FROST_ORB="冰",DARK_ORB="黑暗",PLASMA_ORB="等离子",Monster='普通战',Elite='精英',Unknown='未知',RestSite='火堆',Shop='商店',Treasure='宝箱',Boss='首领',Attack='攻击',Defend='防御',Buff='强化',Debuff='减益',ME='自己'))
def monster_name(d,key):
 return (d.get('monster_titles') or {}).get(key) or tr(key)
def tr(x):return re.sub('[A-Za-z_]+',lambda m:names.get(m[0],m[0]),str(x or ''))
def join(xs):return '  '.join(map(tr,xs or [])) or '—'
