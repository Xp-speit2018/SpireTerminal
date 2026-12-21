import asyncio
import tower_ui as t
from test_refresh import Probe
async def run():
 app=Probe(lambda a:'')
 calls=[]
 async with app.run_test(size=(125,42)) as p:
    app.go=calls.append
    field=app.query_one('#cmd')
    async def show(rows):
        await app.show_rows(rows)
        await p.pause()
    await show([t.Choice('1','A 1%'),t.Choice('2','B 99%',True)])
    assert app.focused.cmd=='1',app.focused
    await p.press('down','slash','escape','escape')
    assert app.focused.cmd=='2' and not calls,(app.focused,calls)
    await p.press('1','backspace')
    assert app.focused.cmd=='2'
    await p.press('enter')
    assert calls==['2'],calls
    await show([t.ShopBoard(dict(slots=[dict(group='card',cmd=k,name='X',price=1,affordable=bool(k)) for k in ('1','','2')],leave='3'),[])])
    await p.press('right')
    assert app.focused.cmd=='3',app.focused
    await p.press('down')
    assert app.focused.cmd=='4',app.focused
    data=dict(width=3,height=2,layout=[dict(pos=i,hidden=True,item=None,group=-1) for i in range(6)],clicks=[(i,a) for i in range(6) for a in ([i],[0,1,2])])
    b=t.SphereBoard(data)
    await show([t.Horizontal(b,classes='sphere_wrap')])
    await p.press('down','right','right','enter','space')
    assert calls[-2:]==['12','11'],calls
    await p.press('2','3','2','enter')
    assert calls[-1]=='12',calls
    await p.press('1','space','2','space','1','enter')
    assert calls[-1]=='3',calls
    await p.press('9','9','2','enter')
    assert field.value=='992' and calls[-1]=='3'
    await p.press('escape')
    assert b.has_focus
    await p.click(b,offset=(2,1))
    assert calls[-1]=='2',calls
    app.chart=['01  +👾1   *👹2']
    app.allow_route=True
    app.past={};app.return_room=False;await app.set_map(app.chart,True)
    await show([t.Choice('1','1.1 A 1%'),t.Choice('2','1.2 B 99%',True)])
    assert app.focused.cmd=='1'
    app.apply_scores(dict(scores={'1':['1%',False],'2':['99%',True]},win=app.win))
    assert app.focused.cmd=='1'
    await p.press('right','slash','escape','escape')
    assert app.focused.cmd=='2'
    app.allow_route=False
    await show([t.Choice('1','A 1%'),t.Choice('2','B 99%',True)])
    app.push_screen(t.PotionMenu('X',[]))
    await p.pause()
    await p.press('escape')
    assert isinstance(app.screen,t.PotionMenu)
    await p.press('left')
    assert app.screen is app.main_screen
    from itemtips import Compare
    app.push_screen(Compare([('test','X','test','test')]))
    await p.pause()
    await p.press('escape')
    assert isinstance(app.screen,Compare)
    await p.press('left')
    assert app.screen is app.main_screen
    app.push_screen(t.MainMenu())
    await p.pause()
    await p.press('right','escape')
    assert isinstance(app.screen,t.MainMenu)
    await p.press('enter')
    assert app.screen is app.main_screen
    app.search_enabled=False
    settings=t.SolverSettings('settings')
    app.push_screen(settings)
    await p.pause()
    settings.listing.highlighted=next(i for i,r in enumerate(settings.rows) if r[0]=='auto')
    await p.press('right')
    assert not settings.v['auto']
    await p.press('enter')
    assert settings.v['auto']
    settings.listing.highlighted=next(i for i,r in enumerate(settings.rows) if r[0]=='>main')
    await p.press('right')
    assert settings.page=='settings'
    await p.press('enter')
    assert settings.page=='main'
    await p.press('left')
    assert settings.page=='settings'
    settings.dismiss()
    await p.pause()
    class Setup(t.StartMenu):
        async def on_mount(self,event):
            event.prevent_default()
            self.choices=self.query_one(t.OptionList)
            self.seed=self.query_one('#seed')
            self.state=None
            self.hero='IRONCLAD'
            self.levels={self.hero:10}
            self.fields=['level','seed']
            self.choices.add_options([t.Option(k,id=k) for k in self.fields])
            self.choices.highlighted=0
            self.choices.focus()
    setup=Setup('test')
    app.push_screen(setup)
    await p.pause()
    await p.press('right')
    assert not setup.editing
    await p.press('enter','up','enter')
    assert setup.level==1 and not setup.editing
    await p.press('enter','up','left')
    assert setup.level==1 and not setup.editing
    await p.press('down','enter','a','b','left','c','enter')
    assert setup.seed.value=='acb' and not setup.editing
    from unittest.mock import patch
    setup.finish_field()
    setup.page='abandon'
    setup.stamp='old'
    opts=setup.choices
    opts.clear_options().add_options([t.Option('confirm',id='confirm')])
    old=t.OptionList.OptionSelected(opts,opts.get_option_at_index(0),0)
    async def home(page):
        setup.page=page
        opts.clear_options().add_options([t.Option('new',id='new')])
    with patch('spire_client.request_at',return_value='已放弃') as request,patch.object(setup,'show_page',home):
        await setup.on_option_list_option_selected(old)
        await setup.on_option_list_option_selected(old)
        setup.page='abandon'
        opts.clear_options().add_options([t.Option('confirm',id='confirm')])
        await setup.on_option_list_option_selected(old)
        request.assert_called_once_with('test',['abandon','old'])
        assert not opts.disabled and not setup.busy
    print('OK')
asyncio.run(run())
