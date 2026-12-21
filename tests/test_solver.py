"""Integration test with a disposable local save copy. No profile writes."""
import json,os,sys,time,tempfile
from unittest.mock import patch
from pathlib import Path
import mobile as m

def wait_for_preview(g):
    deadline=time.monotonic()+40
    while not g.preview:
        g.solve(0,report=False)
        if not g.pending and not g.preview:raise AssertionError('expected a winning plan')
        if time.monotonic()>deadline:raise TimeoutError('preview')
        time.sleep(.03)

def check(save,mask):
    m.pin_cpu(mask)
    os.environ['SPIRE_SOLVER_MASK']=hex(mask)
    m.quick=True
    m.prefs.update(net=False,solver=dict(MaxCombatSolveSeconds=2,SearchMaxDegreeOfParallelism=4))
    state=json.loads(Path(save).read_text(encoding='utf8'))
    state.update(auto=True,moves=state['moves'][:2])
    # Exercise the same recording flags used by mobile.py serve.
    spawn=m.spawn
    def recorded(s,w=False,*args,**kwargs):
        kwargs.setdefault('record',not w)
        return spawn(s,w,*args,**kwargs)
    m.spawn=recorded
    # Create a real checkpoint from just the two fixture actions.
    host=m.spawn(state)
    d=m.read(host)
    for k,h in state['moves']:
        assert m.matches(d,h)
        d=m.read(host,k)
    state['checkpoint']=m.save_checkpoint(host,state,d,None)
    host.terminate()
    game=m.Game(json.loads(json.dumps(state)))
    try:
        assert game.p.snapshot and game.d['kind']=='Combat'
        game.display=lambda *a:None
        old=m.sig(game.d)
        # A resume inside combat starts cold. Reuse must not read the opening twice.
        wait_for_preview(game)
        cold=game.resident
        assert cold and cold.solver_ready
        game.cancel()
        wait_for_preview(game)
        assert game.resident is cold
        game.cancel()
        cold.terminate()
        cold.wait()
        game.prime()
        searcher=game.resident
        assert searcher.primed.result(timeout=20)
        wait_for_preview(game)
        assert game.resident is searcher and not game.work
        assert searcher.restore_mode=='snapshot'
        assert m.sig(game.d)==old
        game.cancel()
        # Deliberately corrupt the checkpoint expectation, never the real save.
        bad=m.checkpoint_of(game.p)
        bad.entry=dict(bad.entry,hp=-1)
        try:m.restore_at(searcher,bad,state['moves'],old)
        except ValueError as e:assert 'signature' in str(e)
        else:raise AssertionError('accepted damaged checkpoint')
        assert m.sig(game.d)==old
        wait_for_preview(game)
        original=game.p
        with tempfile.TemporaryDirectory() as tmp, patch.object(m,'file',Path(tmp)/'trial.json'), patch.object(m,'apply_progress'):
            game.execute()
            saved=json.loads(m.file.read_text(encoding='utf8'))
            cp=m.checkpoint_of(original)
            cp.snapshot=(m.room_dir()/'room.save').read_bytes().decode('utf8')
            cp.saved_journal=original.saved_journal
            assert cp.snapshot==original.snapshot
            assert saved['moves']==json.loads(json.dumps(game.s['moves']))
            spare=game.sl_spare
            spare.ready_sl.result(timeout=20)
            restored=m.restore_at(spare,cp,saved['moves'],m.sig(game.d))
            assert original.action_count==spare.action_count==len(saved['moves'])
            assert restored['history']==game.d['history']
            assert spare.journal.render()==original.journal.render()
            assert original.replay_batch is None
            cold,decision,_=m.restore_episode(saved)
            try:
                assert m.sig(decision)==m.sig(game.d)
                assert cold.journal.render()==original.journal.render()
            finally:cold.terminate()
        assert game.p is original
        assert original.poll() is None
        assert game.p.record_rooms and not m.combat(game.d) and len(game.s['moves'])>2
        print('resident reuse, strict checkpoint, direct, execute OK')
    finally:
        game.close()
        m.spawn=spawn
    assert searcher.wait(timeout=5) is not None

if __name__=='__main__':check(sys.argv[1],int(sys.argv[2],0))
