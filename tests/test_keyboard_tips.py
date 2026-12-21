import asyncio
import tower_ui as t
from test_refresh import Probe
from itemtips import Compare,loc
async def test():
 app=Probe(lambda a:'')
 async with app.run_test(size=(125,42),tooltips=True) as p:
    name=loc['ZAP.title']
    a=t.Choice('1','A')
    a.forecast=a.tooltip=t.Text('forecast')
    b=t.Offer('2',name,'—',False)
    await app.show_rows([a,b])
    await p.pause()
    await p.press('down')
    await p.pause(.35)
    assert app.focused is b
    pop=app.key_popup
    assert pop.display and name in str(pop.renderable),pop
    await p.press('up')
    await p.pause(.35)
    assert pop.display and 'forecast' in str(pop.renderable)
    await p.press('slash')
    assert not pop.display
    await p.press('escape','down')
    calls=[]
    app.go=calls.append
    grid=app.query_one('#grid')
    grid.set_cards([name,loc['DUALCAST.title']])
    await app.query_one('#potions').mount(t.Slot(0,None,[]),t.Slot(1,name,[]))
    app.query_one('#relics').set_cards([name])
    await app.set_map(['02  👑  Boss','01  👾 '])
    m=app.query_one(t.MapView)
    m.past=[(1,3,'past')]
    m.dominions=[(0,3,7,t.Text('boss'))]
    await p.pause()
    await p.press('shift+right')
    assert app.zone=='potions' and app.focused.cmd=='potion 2',app.focused
    field=app.query_one('#cmd')
    assert app.query_one('#pot_title').has_class('zone-active')
    assert all(t.ui(x) in field.border_title for x in ('选项','药水','牌组')),field.border_title
    await p.press('tab','right')
    assert app.query_one('#deck_title').has_class('zone-active')
    assert not app.query_one('#pot_title').has_class('zone-active')
    assert t.ui('遗物') in field.border_title
    await p.pause(.35)
    assert app.zone=='grid' and grid.read_index==1 and app.key_popup.display
    app.navigate(restore=True)
    assert app.zone=='grid'
    await p.press('left','enter')
    assert isinstance(app.screen,Compare)
    await p.press('left','shift+down')
    assert app.zone=='relics'
    relic=app.query_one('#relics')
    relic.relic_tip=lambda i:t.Text('long tooltip'+('\nline'*12))
    app.queue_tip()
    await p.pause(.35)
    anchor=t.tip_anchor(relic,0)
    keyboard=app.key_popup.region
    assert keyboard.height>=15 and keyboard.bottom<=anchor.y,(keyboard,anchor)
    for x in (anchor.x+1,anchor.right-3):
        await app.on_event(t.events.MouseMove(None,x,anchor.y,0,0,0,False,False,False))
        await p.pause(.4)
        mouse=app.screen.query_one('Tooltip')
        assert mouse.display and mouse.region==keyboard,(mouse.display,mouse.region,keyboard,anchor)

    await p.press('tab','down','enter')
    await p.pause(.35)
    assert not calls and app.zone=='map' and 'past' in str(app.key_popup.renderable)
    await p.press('tab')
    assert app.focused is b and not app.zone,app.zone
    await p.press('shift+tab','shift+up')
    assert app.zone=='relics'
    await p.press('slash','tab')
    assert not field.border_title
    assert app.focused.value.startswith('/menu') and not app.zone
    await p.press('escape')
    assert app.focused is b
    await p.pause(.35)
    assert app.key_popup and app.key_popup.display
    await app.on_event(t.events.MouseMove(None,a.region.x,a.region.y,0,0,0,False,False,False))
    await p.pause()
    assert not app.key_popup
    data=dict(width=2,height=1,layout=[dict(pos=i,hidden=True,item='Gold',group=1,rarity='') for i in range(2)],clicks=[])
    await app.show_rows([t.Horizontal(t.SphereBoard(data),classes='sphere_wrap')])
    await p.pause()
    await p.press('shift+tab','right')
    await p.pause(.35)
    assert app.zone=='info' and app.read_pos==1 and app.key_popup.display
    await p.press('tab')
    app.allow_route=True
    app.return_room=False
    app.past={'0.0':'past'}
    await app.set_map(['01  +👾1   *👹2','00  🐳 '],True)
    await app.show_rows([t.Choice('1','1.1 A 1%'),t.Choice('2','1.2 B 99%',True)])
    await p.pause()
    await p.press('right','shift+left','enter')
    assert app.zone=='map' and not calls and app.reading_widget.cmd=='2'
    app.apply_scores(dict(scores={'1':['50%',False],'2':['50%',True]},win=app.win))
    await p.press('shift+right','enter')
    assert calls==['2'],calls
    print('OK')
asyncio.run(test())
