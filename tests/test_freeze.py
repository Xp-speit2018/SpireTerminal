from concurrent.futures import Future
from unittest.mock import Mock,patch
import mobile as m

g=object.__new__(m.Game)
g.p=Mock()
g.d=dict(kind='Combat',hp=12,enemies=[],actions=[])
g.s=dict(auto=False,moves=[])
g.pending=Future()
g.work=[]
g.candidates={}
g.timing=m.BattleTiming()
g.preview=None
g.apply_plan=Mock()
plan=dict(won=True,hp=10,turn=2,actions=[dict(kind='EndTurn')])
g.interim=plan
first=g.live_frame()['token']
g.interim=dict(plan,hp=11)
assert g.live_frame()['token']!=first
g.freeze(first)
assert g.preview is plan and g.frozen and g.pending is None
g.apply_plan.assert_not_called()
g.cancel()
assert g.preview is None
g.apply_plan.assert_not_called()
g.set_plan(plan)
g.apply_plan.side_effect=ValueError('interrupted')
old=g.p
replacement=Mock()
with patch.object(m,'restore_episode',return_value=(replacement,g.d,None)),patch.object(m.traceback,'print_exc'):
    g.execute()
g.apply_plan.assert_called_once_with(old,g.d,plan)
assert g.p is replacement and not g.s['moves'] and not g.preview
print('direct freeze OK')
