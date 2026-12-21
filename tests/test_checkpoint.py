"""Strict restoration contracts. No installed game or player save required."""
from types import SimpleNamespace
from unittest.mock import Mock,patch
import threading
import mobile as m

def rejects(call):
    try:call()
    except ValueError:return
    raise AssertionError('invalid checkpoint accepted')

state=dict(seed='TEST',hero='DEFECT',moves=[[0,'bad']]*200)
with patch.object(m,'spawn') as spawn:
    rejects(lambda:m.restore_episode(state))
    rejects(lambda:m.restore_episode(dict(state,checkpoint={'version':1})))
    worker=SimpleNamespace(warm=Mock(),lock=threading.Lock(),closed=False,p=Mock())
    rejects(lambda:m.draft_frame(worker,SimpleNamespace(snapshot=None),state,{},[]))
    assert worker.p is None
    spawn.assert_not_called()

root=dict(kind='Map',actions=[],floor=7)
src=SimpleNamespace(snapshot='{}',room_step=199)
proc=SimpleNamespace(record_rooms=False)
with patch.object(m,'restore_checkpoint',return_value=root),patch.object(m,'read') as read:
    rejects(lambda:m.restore_at(proc,src,state['moves'],m.sig(root)))
    read.assert_not_called()
    moves=state['moves'][:-1]+[[1,m.sig(root)]]
    read.return_value=root
    assert m.restore_at(proc,src,moves,m.sig(root)) is root
    read.assert_called_once_with(proc,1)
print('strict checkpoint OK')
