"""Abandonment must consume exactly one matching engine."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock,patch
from concurrent.futures import Future
import mobile as m
import profiles as p

def check(mode):
    n=p.update_slot('create',name=mode)
    m.profile=n
    m.file=p.path(n)
    m.prefs['net']=False
    state=dict(profile=n,hero='IRONCLAD',level=0,seed='ABANDON',moves=[],mode='standard',legacy_travel=-1)
    proc=m.spawn(state,record=True)
    try:
        d=m.read(proc)
        g=Mock(s=state,d=d,p=proc)
        g.close.side_effect=proc.terminate
        m.Game.persist(g)
        _,stamp=p.inspect(n)
        if mode=='live':
            m.game=g
        else:
            ready=Future()
            ready.set_result((proc,d,None))
            m.resume_task=(stamp,ready)
        with patch.object(m,'restore_episode',side_effect=AssertionError('unexpected replay')):
            try:m.command(['abandon','stale'])
            except ValueError:pass
            else:raise AssertionError('accepted stale stamp')
            m.command(['abandon',stamp])
        saved,_=p.inspect(n)
        assert saved['ended'] and saved['progress_after']
        assert m.game is None and m.resume_task is None
        proc.wait(timeout=5)
    finally:proc.terminate()

if __name__=='__main__':
    with TemporaryDirectory() as tmp:
        p.BASE=p.ROOT=Path(tmp)
        p.reload_slots()
        for mode in ('live','warm'):check(mode)
