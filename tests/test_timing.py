"""Deterministic clock and headless terminal regressions for combat timing."""
import asyncio,json,time
from concurrent.futures import Future
from unittest.mock import Mock,patch
import mobile as m
import tower_ui as ui
from test_refresh import Probe

def check():
    t=m.BattleTiming()
    assert t.snapshot()['phase']=='preparing'
    g=object.__new__(m.Game)
    g.timing=t
    g.d=dict(kind='Combat',enemies=[],hp=50,actions=[])
    g.interim=dict(won=True,actions=[dict(kind='EndTurn')],turn=4,loss=3)
    g.candidates={}
    g.pending=Future()
    g.fast=False
    with patch.object(m.time,'monotonic') as now:
        now.return_value=10
        def solve(*args):
            now.return_value=10.25
            return g.live_frame()
        with patch.object(m,'read_solution',solve):
            frame=t.search(Mock(),None)
        assert frame['token'] and frame['best']['hp']==47
        now.return_value=11
        t.ready()
        assert t.snapshot()==dict(phase='ready',search_ms=250,freeze_ms=None)
        t=m.BattleTiming()
        g.timing=t
        def freeze(*args):
            now.return_value=11.4
            t.freeze()
            now.return_value=11.5
            return g.live_frame()
        with patch.object(m,'read_solution',freeze):
            locked=t.search(Mock(),None)
        assert locked['timing']['phase']=='frozen' and locked['timing']['freeze_ms']==100
        t.ready()
        now.return_value=16
        assert t.snapshot()['freeze_ms']==100 and t.snapshot()['search_ms']==400
    g.d['hp']=70
    g.interim.update(hp=56,loss=14,postHeal=6,healSource='BURNING_BLOOD')
    best=g.live_frame()['best']
    assert (best['hp'],best['loss'],best['heal'])==(62,14,6)
    line='Test · CombatSolver 当前最佳 · 预计胜利 · 第4回合 · HP 70→62 · 未用药 · 未执行'
    rows=ui.solver_panel(line,True,health=best)
    assert best['source']+' +6' in rows[1].source.plain
    assert [v.source.plain.splitlines()[-1] for v in rows[2].values[:3]]==['70 → 62','−14','+6']
    assert m.solver_health(g.d,dict(g.interim,hp=60))['heal']==10
    assert m.solver_health(g.d,dict(g.interim,won=False))['post']==0
    lines=['    0   1   2   3   4   5   6  ','01 +👾1','00 @🐳']
    for history in ({'_floor_base':18},{'0.0':'第18层  ·  Test'}):
        chart=ui.route_map(lines,history)
        assert chart.base_text.plain.startswith('\n19 ') and '\n18 ' in chart.base_text.plain
        assert chart.targets[0][0]==1 and chart.targets[0][-1]=='1'
    return [frame]

async def screen(frames):
    app=Probe(lambda args:'')
    async with app.run_test(size=(110,38)) as pilot:
        for i,frame in enumerate(frames):
            frame.update(enemy='Test')
            rows=app.live_rows(frame)
            if i==0:await app.show_rows(rows)
            else:assert app.patch_solver(rows)
            await pilot.pause()
            title=app.query_one('#left .solver_title')
            assert title.region.height>=2
            assert ('250 ms' if i<2 else '100 ms') in title.source.plain
            assert bool(app.live_token)==(i==0)
            assert all((r.source.plain.find('仍在搜索')<0) for r in rows[:2])

        app.freeze_started=time.monotonic()-.2
        meta=dict(plan_state='已冻结',timing=dict(search_ms=400,freeze_ms=1))
        output='Test · CombatSolver 当前最佳 · 预计胜利 · 第4回合 · HP 50→47 · 未用药 · 未执行'
        await app.present('status',['status'],output+'\n@view '+json.dumps(meta),app.query_one('#msg'))
        await pilot.pause()
        title=app.query_one('#left .solver_title')
        assert app.freeze_wait_ms>=200 and '400 ms' in title.source.plain
        assert '复演' not in title.source.plain and str(app.freeze_wait_ms)+' ms' in title.source.plain

if __name__=='__main__':
    asyncio.run(screen(check()))
    print('combat timing OK')
