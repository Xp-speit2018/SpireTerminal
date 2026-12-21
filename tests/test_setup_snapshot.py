import mobile as m,json,sys,time
from pathlib import Path
from unittest.mock import patch

def check(save):
    state=json.loads(Path(save).read_bytes())
    state.update(moves=state['moves'][:2],auto=False)
    m.quick=True
    m.prefs.update(net=False,solver=dict(MaxCombatSolveSeconds=2,SearchMaxDegreeOfParallelism=2))
    p=m.spawn(state,record=True)
    try:
        d=m.read(p)
        for k,h in state['moves']:d=m.read(p,k)
        room=json.loads(p.snapshot)
        room['players'][0]['relics'].append(dict(id='RELIC.CHOICES_PARADOX',floor_added_to_deck=1))
        m.read_raw(p,-1)
        print('restore '+json.dumps(room),file=p.stdin,flush=True)
        d=m.read_raw(p)
        assert m.turn_setup(d)
        p.entry=d
        p.snapshot=json.dumps(room)
        state['checkpoint']=m.save_checkpoint(p,state,d,None)
    finally:p.terminate()
    with patch.object(m,'replay_tail',wraps=m.replay_tail) as tail:
        g=m.Game(json.loads(json.dumps(state)))
        try:
            deadline=time.monotonic()+45
            while not g.preview:
                g.solve(0,report=False)
                assert g.pending or g.preview
                assert time.monotonic()<deadline
                time.sleep(.03)
            assert g.preview['setupChoices']
            assert tail.call_count==2 and all(not c.args[2] for c in tail.call_args_list)
            assert m.turn_setup(g.d)
            print('turn setup snapshot OK')
        finally:g.close()
if __name__=='__main__':check(sys.argv[1])
