"""Run once per SPIRE_LANG. Exercise the display boundary, not translated save keys."""
import re
from types import SimpleNamespace
from rich.text import Text
import mobile
import tower_ui as t
from itemtips import color_items, item_spans, item_text
from language import LANG, tables, ui

# SpireHost.Driver.Verb, including the sentinel.
verbs='Invalid EndTurn UndoEndTurn PlayCard UsePotion DiscardPotion Travel SelectCard ConfirmSelection Cancel Skip ChooseOption PickOfferCard Proceed OpenChest CrystalClick'.split()
assert set(verbs)==set(mobile.ACTION_LABELS)
def check(text):
    assert text.strip()
    if LANG=='eng':assert not re.search('[一-鿿]',text),text
for verb in verbs:
    action=dict(verb=verb,source='',target='',source_index=0,target_index=-1)
    label=t.Choice('1',mobile.label(action)).source.plain
    check(label)
    assert label.endswith(ui(mobile.ACTION_LABELS[verb])),label
    if LANG!='eng':assert verb not in label,label
    if verb in ('UsePotion','DiscardPotion'):
        check(ui(mobile.label(dict(action,source='Player'))))
for key,value in tables['rest_site_ui'].items():
    if key.startswith('OPTION_') and key.endswith('.name'):
        assert mobile.tr(key[7:-5].title().replace('_','')+'RestSiteOption')==value
for msg in ('冻结失败，主局未变','已处理 3','自动领取金币 +15','第25层  ·  商店','1幕12层 · HP 74/75 · 金币 200',
            '过期编号，未执行','卡包已变化，请重新选择','已取消，主局未推进','当前房间已结束','局面已变化，设置未保存',
            '药水操作已过期，请重新选择','无法返回，已保留当前进度','恢复最近的自动保存点','时间线进度不一致',
            '未确认胜线，已暂停。','选择路线','历史路线','请输入 {lo} 到 {hi} 的整数'):
    check(ui(msg))
if LANG=='zht':
    assert ui('战斗求解器')=='戰鬥求解器'
    assert ui('自动领取金币 +15')=='自動領取金幣 +15'
if LANG=='eng':assert ui('第25层  ·  商店')=='Floor 25  ·  Shop'

def links(text):
    return [name for _,_,name in item_spans(text)]
boss=tables['encounters']['SOUL_FYSH_BOSS.title']
soul=tables['cards']['SOUL.title']
mixed=color_items(Text(boss+'  '+soul))
assert mixed.plain==boss+'  '+soul and links(mixed)==[soul],mixed
assert links(color_items(item_text(soul)))==[soul]
assert not links(t.history_tip('第25层  ·  '+boss+'\n金币  15 → 18'))
assert not links(t.render(boss+' · 已执行 · 胜利 · 剩余 HP 50')[0][0].source)
count=0
for group in ('monsters','encounters','events','ancients','acts','powers','cards','potions','relics'):
    for key,name in tables[group].items():
        if not name or not key.endswith(('.name','.title')):continue
        if group=='events' and key.count('.')!=1:continue
        text=color_items(Text(name))
        assert text.plain==name and all(x==name for x in links(text)),(group,key,name,links(text))
        count+=1
        if group=='encounters':
            rows=t.Tower.settlement(SimpleNamespace(act_names=['Act']),dict(hero='DEFECT',level=10,outcome='Win',fights=[(0,'Boss',name)]))
            assert rows[-2].source.plain.endswith(name) and not links(rows[-2].source)
if LANG=='zhs':
    for msg,items in [('将1张涅奥之怒加入你的牌组。',['涅奥之怒']),('用五轮书换开心小花。',['五轮书','开心小花']),('获得1张灵魂。',['灵魂'])]:
        assert links(color_items(Text(msg)))==items,msg
print(LANG,len(verbs),'verbs',count,'titles')
