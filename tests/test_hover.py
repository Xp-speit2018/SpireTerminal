import itemtips as t
from tower_ui import Choice
from rich.text import Text
name=t.tables['cards']['TURBO.title']+'+'
echo=t.tables['cards']['ECHO_FORM.title']
void=t.tables['cards']['VOID.title']
assert any(x['kind']=='card' and x['id']=='VOID' for x in t.native_tips[name])
assert t.tip(name).plain.count(void)>=2
assert len(t.native_tips[echo])>=2
for entry in t.native_tips[echo]:
    assert t.engine_text(entry['text']) in t.tip(echo).plain
assert list(t.item_spans(t.tip(echo)))==[(0,len(echo),echo)]
assert t.tip(name,{'_hover':{name:[]}}).plain.count(void)==1
assert not list(t.item_spans(t.append_hover_tips(Text(),[dict(kind='mechanic',title=void,text='abc')])))
boss=t.tables['monsters']['SOUL_FYSH.name']
w=Choice('1',f'A  {boss} 50%',links=False,formatted=dict(title='A',description=f'[gold]{boss}[/gold]'))
assert not list(t.item_spans(w.source)) and '#ffcf80' in str(w.source.spans)
print(t.LANG,'OK')
bane=t.tables['cards']['ASCENDERS_BANE.title']
assert t.tip(bane).plain.splitlines()[1]==t.ui(t.types['Curse'])
for title,row in t.cards.items():
    for key,field in ((title,'info'),(title+'+','upgraded')):
        if key not in t.tips or not row.get(field):continue
        tags=t.tips[key][0].split(' · ')
        assert len(tags)<=3 and not set(tags).intersection(t.ui(t.types[k]) for k in t.keywords),key
assert t.engine_text(t.cards[bane]['info']['text']) in t.tip(bane).plain
print(t.tip(bane).plain.splitlines()[:5])
for key,values in [('ZAP',(3,8)),('COLD_SNAP',(2,5))]:
    card=t.loc[key+'.title']
    for extra in (None,t.native_tips[card]):
        lines=t.tip(card,extra=extra).plain.splitlines()
        assert all(str(n) in line for n,line in zip(values,lines[-2:])),lines
assert len(t.orb_tips)==5
from tower_ui import combat_tip
for name,amount in [('BASH',2),('BASH+',3)]:
    key=t.loc['BASH.title']+('+' if name.endswith('+') else '')
    ref=next(x for x in t.native_tips[key] if x['id']=='POWER.VULNERABLE_POWER')
    assert f'[blue]{amount}[/blue]' in ref['text'] and '50%' in ref['text']
for name in ('HYPERBEAM','FRIENDSHIP'):
    refs=t.native_tips[t.loc[name+'.title']]
    assert all('[blue]' not in x['text'] for x in refs if x['id'] in ('POWER.FOCUS_POWER','POWER.STRENGTH_POWER'))
power=dict(id='POWER.A',amount=4,more=[dict(id='POWER.B',text='wrong'),dict(id='POWER.A',title='live',text='actual')])
assert combat_tip([('A',[power]),('B',[power])]).plain=='A\nlive 4  actual\n\nB\nlive 4  actual'
assert combat_tip([]) is None

# Energy and stars are independent costs, including X and upgrades.
for index,variants in t.catalog['card'].items():
    key=t.vocab['card']['entries'][int(index)]
    for face in variants:
        cost='X' if face['star_x'] else face['star_cost']
        if cost==-1:continue
        title=t.loc[key+'.title']+('+' if face['level'] else '')
        line=t.tip(title).split()[1]
        assert line.plain.startswith(t.ui(f"{face['energy_cost']} 费")+f'  {cost}★'),title
        assert any(span.style==t.STAR_STYLE for span in line.spans)
assert '★' not in t.tip(echo).plain.splitlines()[1]
assert t.marked_body('获得★。','','').spans[-1].style==t.STAR_STYLE
