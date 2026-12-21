import asyncio
import tower_ui as t
from test_refresh import Probe
async def test():
    app=Probe(lambda a:'')
    actions=[]

    async with app.run_test(size=(125,42)) as p:
        await p.pause(.15)
        dispatch=app.go
        app.go=actions.append
        await app.show_rows([t.Choice('1','Strike 45%'),t.Choice('2','Defend 55%')])
        await p.pause()
        menu=app.query_one('#commands')
        field=app.query_one('#cmd')
        assert '[1]' in app.query_one('#left Choice').source.plain
        before=field.region
        await p.press('slash')
        assert menu.display and field.region==before and menu.region.bottom<=before.y
        await p.press('down','tab')
        assert field.value=='/settings'
        await p.press('escape')
        assert not menu.display and not actions
        await p.press('slash','2','enter')
        assert menu.display and not menu.matches and not actions
        await p.press('escape')
        await p.click('#cmd')
        assert not menu.display and field.value==''
        await p.press('slash')
        assert menu.display
        await p.click('#commands',offset=(4,1))
        assert actions==['menu'],actions
        await p.press('2','enter')
        assert actions==['menu','2']
        sl=app.query_one('#sl')
        sl.disabled=True
        await p.press('slash','s','l','enter')
        assert not menu.matches and actions==['menu','2']
        await p.press('escape')
        sl.disabled=False
        for cmd in ('sl','reload'):
            await p.press('slash',*cmd,'enter')
        assert actions[-2:]==['sl','sl']
        slot=t.Slot(1,'Potion',[])
        await app.query_one('#potions').mount(slot)
        assert slot.label=='Potion'
        await p.press('slash',*'potion','space','2','enter')
        assert actions[-1]=='potion 2',actions
        await app.show_rows(t.offers('R3',['1.Strike 50%','跳过 50%']))
        await p.pause()
        assert [w.display_cmd for w in app.query(t.Offer)]==['3.1','3.2']
        assert all('['+w.display_cmd+']' in w.source.plain for w in app.query(t.Offer))
        assert all('R3' not in w.source.plain for w in app.query(t.Offer))
        app.go=dispatch
        app.fetch=actions.append
        for num,expected in [('3.1','R3.1'),('3.2','R3.SKIP'),('3','R3.SKIP'),('r3.2','R3.SKIP')]:
            await p.press(*num,'enter')
            assert actions[-1]==expected,actions
            app.locked=False
        await app.show_rows([t.Choice('R2','Potion'),*t.offers('R3',['1.A —','2.B —','3.C —','跳过 —']),*t.offers('R4',['1.D —','跳过 —'])])
        for num,expected in [('2','R2'),('3.3','R3.3'),('3.4','R3.SKIP'),('4.1','R4.1')]:
            app.go(num)
            assert actions[-1]==expected,actions
            app.locked=False
        app.go=actions.append
        await p.press('slash')
        await p.resize_terminal(52,24)
        await p.pause(.25)
        assert menu.region.right<=52 and menu.region.bottom<=field.region.y
        await p.press('escape')
        await app.show_rows([t.note('Shop'),t.ShopBoard(dict(slots=[
            dict(group='card',cmd='7',name='Strike',price=50,affordable=True),
            dict(group='card',cmd='',name='Bash',price=150,affordable=False)
        ],leave='9'),[])])
        await p.pause()
        entries=dict(app.command_items())
        assert not any(k[0].isdigit() or k=='deck' for k in entries)
        await p.resize_terminal(125,42)
        frame=dict(enemy='Test',hp=90,token='',best=None)
        await app.show_rows(app.live_rows(frame))
        assert 'freeze' not in dict(app.command_items())
        frame.update(token='test',best=dict(turn=2,hp=85,won=True,potions=0))
        await app.show_rows(app.live_rows(frame))
        assert 'freeze' in dict(app.command_items())
        assert '[f]' in app.query_one('.solver_actions').buttons[0].source.plain
        assert 'execute' not in dict(app.command_items())
        await app.show_rows(t.solver_panel('Test · CombatSolver 当前最佳 · 预计胜利 · 第2回合 · HP 90→85 · 未用药 · 未执行',True))
        await p.pause()
        assert app.query_one('.solver_actions').children[1].visible
        assert 'freeze' not in dict(app.command_items())
        assert [w.source.plain.split()[0] for w in app.query_one('.solver_actions').buttons]==['[e]','[solve]','[c]']
        for cmd in ('execute','solve','cancel'):
            await p.press('slash',*cmd,'enter')
            assert actions[-1]==cmd,actions
        for cmd in ('e','/c','exe','/can'):
            await p.press(*['slash' if c=='/' else c for c in cmd],'enter')
            assert actions[-1]==('execute' if cmd.startswith('e') else 'cancel')
        await app.show_rows([t.Choice('leave','Leave'),t.Choice('ok','Confirm')])
        assert {'leave','ok'}<=dict(app.command_items()).keys()
        await p.press('slash',*'solve','enter')
        assert not menu.matches and actions[-1]=='cancel'
        await p.press('escape')
        for key in ('n','l','lea'):
            await p.press(*key,'enter')
            assert actions[-1]=='leave'
        await app.show_rows([t.Choice('back','Back'),t.Choice('yes','Yes')])
        await p.press('b','enter','y','enter')
        assert actions[-2:]==['back','yes']
        count=len(actions)
        await p.press('s','enter')
        assert len(actions)==count and menu.display and field.value=='s'
        await p.press('tab')
        assert not field.value.startswith('/')
        await p.press('escape')
        name=t.ui('双截棍')+'〔8〕'
        app.query_one('#relics').set_cards([name])
        entries=dict(app.command_items())
        assert 'solver relic' in entries and 'solver relic Nunchaku' not in entries
        await p.press('slash',*'solver')
        assert 'solver relic' in dict(menu.matches) and 'solver relic Nunchaku' not in dict(menu.matches)
        await p.press('space','r')
        entries=dict(menu.matches)
        assert entries['solver relic Nunchaku']=={'eng':'Nunchaku counter strategy','zhs':'双截棍计数策略','zht':'雙截棍計數策略'}[t.LANG]
        assert 'solver Nunchaku' not in entries
        await p.press('enter')
        assert field.value=='/solver relic '
        await p.press(*'nun','enter')
        assert actions[-1]=='solver relic Nunchaku'
        app.push_screen(t.PotionMenu('Potion',[dict(discard=True,target='',prob='—',best=False)]))
        await p.pause()
        await p.press('1')
        assert actions[-1]=='slot_action 0'
        print('ok')
import mobile as m
d=dict(actions=[dict(verb='DiscardPotion'),dict(verb='ChooseOption',source_index=0),
                dict(verb='UsePotion'),dict(verb='ChooseOption',source_index=1)],
       rest_options=[dict(title='Rest'),dict(title='Smith')])
assert m.ui_order(d)==[1,3] and m.ui_numbers(d)=={1:'1',3:'2'}
assert [x['cmd'] for x in m.camp_options(d)]==['1','2']
import io
from chart115 import chart
routes=dict(kind='Map',actions=[dict(verb='DiscardPotion'),dict(verb='UsePotion'),
    dict(verb='Travel',source='1.2 Monster'),dict(verb='Travel',source='1.4 Elite')],
    map=['0.3 Ancient -> 2,4','1.2 Monster -> ','1.4 Elite -> '],
    current='0.3 Ancient',boss=None,boss2=None)
assert m.ui_order(routes)==[2,3]
buf=io.StringIO()
chart(routes,dict(actions=[dict(row=3,prob=.9),dict(row=2,prob=.1)]),output=buf,numbers=m.ui_numbers(routes))
raw=buf.getvalue()
assert '+👾1' in raw and '*👹2' in raw and '* 2 1.4' in raw,raw
rows,_,lines,*_=t.render(raw)
assert [r.cmd for r in rows if isinstance(r,t.Choice)]==['1','2']
assert [x[-1] for x in t.route_map(lines).targets]==['1','2']
from types import SimpleNamespace
chest=m.label(dict(verb='OpenChest',source='',target=''))
button=t.Choice('1',chest+' 100.0%')
assert {'zhs':'打开宝箱','zht':'打開寶箱','eng':'Open Chest'}[t.LANG] in button.source.plain
moves=[]
m.quick=True
m.game=SimpleNamespace(d=dict(routes,type='decision'),pending=None,s={'auto':False,'moves':[]},
    move=moves.append,display=lambda **kw:None)
m.command(['1'])
m.command(['2'])
assert moves==[2,3]
m.game.d=dict(type='decision',kind='Shop',actions=[dict(verb='Proceed')])
m.game.return_room=lambda:moves.append('back')
m.command(['leave','0'])
m.command(['back','0'])
assert moves==[2,3,0,'back']
m.game=None
m.quick=False
asyncio.run(test())
