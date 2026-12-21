"""Headless repaint regression, no live engine or profile writes."""
import asyncio,json,time
import tower_ui as m

class Probe(m.Tower):
    def on_mount(self):
        self.main_screen=self.screen
        self.query_one('#cmd').cursor_blink=False;self.phase=''
        self.events=[]
    def _display(self,screen,renderable):
        if hasattr(self,'events') and renderable is not None:
            self.events.append(set(y for y,x,z in renderable.spans) if hasattr(renderable,'spans') else set(range(44)))
        super()._display(screen,renderable)
async def test():
    slots=[dict(group='card',name='Test',cmd=str(i+1),price=20,affordable=True) for i in range(5)]
    def request(args):
        time.sleep(.045)
        return '\n@view '+json.dumps(dict(kind='Shop',act_index=0,archives={},slots=['',''],cards='—',gear='—',shop=dict(slots=slots,leave='6')))
    app=Probe(request)
    async with app.run_test(size=(130,44)) as p:
        async def measure(label):
            await p.pause(.2)
            print(label,[len(x) for x in app.events],app.query_one('#msg').render())
            if label=='buy':
                assert app.events and max(len(rows-{0}) for rows in app.events)<=3
                assert not app.query_one('#ack').renderable
            if label=='tick':assert not app.events
            if label in ('best','slow'):assert max(map(len,app.events))<=6
            app.events.clear()
        await p.pause(.35)
        app.go('status')
        await measure('init')
        board=app.query_one(m.ShopBoard)
        region=board.region
        slots[1].update(name='',cmd='')
        app.go('2')
        assert app.query_one('#ack').renderable
        await measure('buy')
        assert board is app.query_one(m.ShopBoard) and region==board.region
        app.scoring=True
        for tile in board.tiles:tile.set_score('—',False)
        await measure('ratings')
        app.pulse()
        await measure('tick')
        app.apply_scores(dict(win='90%',scores={'1':('80%',True)}))
        assert board.tiles[0].rating==('80%',True)
        await measure('score')
        app.scoring=False
        app.loading('wait')
        app.since-=1
        app.pulse()
        await measure('slow')
        assert board.region==region and app.query_one('#progress').visible
        app.stop_progress()
        app.query_one('#msg').update('')
        f=dict(enemy='Test',hp=90,token='',best=None)
        await app.show_rows(app.live_rows(f))
        await measure('search')
        cancel=app.query_one('.solver_actions').children[-1]
        pos=cancel.region
        f.update(token='abc',best=dict(turn=2,hp=85,won=True,potions=0))
        await app.show_rows(app.live_rows(f))
        await measure('best')
        assert cancel is app.query_one('.solver_actions').children[-1] and pos==cancel.region
        button=app.query_one('.solver_actions').children[0]
        assert not button.disabled and button.cmd=='freeze'
        await app.show_rows(m.solver_panel('Test · CombatSolver 当前最佳 · 预计胜利 · 第2回合 · HP 90→85 · 未用药 · 未执行',True))
        assert button.is_mounted and button.cmd=='execute'
        await measure('frozen')
        app.route_loading=True;app.locked=True;app.fetch('solve')
        await p.pause(.015)
        assert button.is_mounted and not app.query_one('#progress').visible
        await measure('fast route')
        assert app.query_one(m.ShopBoard) and not app.locked
if __name__=='__main__':asyncio.run(test())
