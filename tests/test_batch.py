"""Segmented replay transport checks, no live save or running host required."""
import io
import json
from types import SimpleNamespace
from unittest.mock import patch
import mobile as m

def rejects(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("expected validation failure")

def check():
    host = SimpleNamespace(stdin=io.StringIO(), stdout=iter(['{"error":"missing card"}']))
    try:
        m.apply_choices(host,dict(selection=dict(picked=0)),dict(choices=[dict(SourceId='HOLOGRAM')]),[])
    except m.PlanSelectionError as exc:
        assert 'HOLOGRAM' in str(exc) and 'missing card' in str(exc)
    else:
        raise AssertionError("rejected selection must stop the plan")
    end = dict(kind='EndTurn', round=1)
    card = dict(kind='PlayCard', round=2, card='STRIKE', occ=0, up=1,
                target=0, id=12, stateKey='unique', stateOcc=0)
    potion = dict(kind='UsePotion', round=2,slot=0,potion='TEST',id=None,target=-1)
    batch = m.ReplayBatch([card, card, potion, end])
    batch.engine_round = 1
    batch.offset = 1
    p = SimpleNamespace(stdin=io.StringIO(), replay_batch=batch, stdout=iter([
        '{"type":"decision","queued":0,"resolved":2}\n',
        '{"type":"decision","queued":null,"resolved":null}\n',
        '{"type":"decision","queued":null,"resolved":null}\n',
    ]))
    assert m.read(p, 3) == {'type':'decision'}
    sent = json.loads(p.stdin.getvalue())
    assert sent['replay'] and sent['batch'] == [dict(m.batch_action(card),round=1)]
    batch.offset = 2
    rejects(lambda: batch.resolve(dict(m.card_request(card),CardOccurrence=1)))
    rejects(lambda: m.read(p, 0))  # missing card resolution
    assert batch.resolve(m.card_request(card)) == 2
    rejects(lambda: m.read(p, 1))  # mismatched index, even for queued index 0
    m.read(p, 0)
    assert len(p.stdin.getvalue().splitlines()) == 1
    m.read(p, dict(action=4, instance=1))
    assert json.loads(p.stdin.getvalue().splitlines()[1]) == dict(
        action=4,instance=1,replay=True,batch=[])
    game = object.__new__(m.Game)
    p.native_resolver = True
    plan = dict(solver=True,won=True,actions=[end])
    with patch.object(game,'_apply_plan',side_effect=ValueError('invalid')):
        rejects(lambda: game.apply_plan(p,{},plan))
        assert p.replay_batch is None
    game.p = p
    with patch.object(game,'_apply_plan') as run:
        game.apply_plan(p,{},plan)
        assert isinstance(run.call_args.args[-1],m.ReplayBatch)
        assert p.replay_batch is None
    p.native_resolver=False
    def turns(rounds,second=2):
        def state(n):
            return dict(kind='Combat',round=n,actions=[dict(verb='EndTurn')])
        reward=dict(type='decision',kind='Reward')
        with patch.object(m,'sig',return_value='test'), patch.object(m,'read',side_effect=[state(rounds),reward]):
            return game.apply_plan(p,state(1),dict(plan,actions=[end,dict(end,round=second)]))
    for n in (1,2):
        assert len(turns(n)[0])==2
    rejects(lambda: turns(3))
    rejects(lambda: turns(1,3))
    # Native resolution returns raw indices, even for identical ordinal labels.
    def prompt(picked,used=()):
        return dict(selection=dict(picked=picked,options=[
            dict(index=i,ordinal=0,used=i in used) for i in range(3)]),
            actions=[dict(verb='SelectCard',source_index=0)])
    first,second=dict(SourceId='nested'),dict(SourceId='primary')
    path=[]
    reward=dict(type='decision',kind='Reward')
    with patch.object(m,'native_resolution',side_effect=[[2,0],[1]]) as resolve, patch.object(
            m,'read',side_effect=[prompt(1,(2,)),prompt(0),reward]):
        assert m.apply_choices(p,prompt(0),dict(choices=[first,second]),path)==reward
        assert [c.args[1] for c in resolve.call_args_list]==[first,second]
        assert [k['instance'] for k,_ in path]==[2,0,1]
    rejects(lambda: m.select_instance(prompt(1,(2,)),2))
    # A whole route includes the following turn's setup, even if the
    # client's current-turn deployment would stop before this prompt.
    start=dict(Timing=3,SourceId='SEEKER_STRIKE')
    setup=dict(prompt(0),kind='CardSelect',round=5,enemies=[{}])
    setup['selection']['turn_setup']=True
    live=dict(kind='Combat',round=4,actions=[dict(verb='EndTurn')])
    with patch.object(m,'native_resolution',return_value=[1]) as resolve, patch.object(
            m,'read',side_effect=[setup,reward]):
        path,result=game.apply_plan(p,live,dict(plan,actions=[dict(end,round=4,start=[start])]))
        assert result==reward and len(path)==2
        resolve.assert_called_once_with(p,start,'indices')
    # An action may be its own turn boundary, including before another
    # player turn in the same engine round. Never queue past that action.
    forced=dict(card,round=4,endsTurn=True,start=[start])
    for engine_round in (4,5):
        next_state=dict(live,round=engine_round)
        with patch.object(m,'native_resolution',side_effect=[0,[1]]), patch.object(
                m,'read',side_effect=[dict(setup,round=engine_round),next_state,reward]):
            path,result=game.apply_plan(p,dict(live,actions=[dict(verb='PlayCard')]),
                dict(plan,actions=[forced,dict(end,round=5)]))
            assert len(path)==3 and result==reward
    for previous in (forced,dict(forced,endsTurn=False)):
        queue=m.ReplayBatch([previous,dict(card,round=5)])
        queue.offset=1
        with patch.object(m,'read_raw',return_value={}) as send:
            queue.advance(p,0)
            assert send.call_args.args[1]['batch']==[]
    # An auto-pass can enter an extra turn without changing RoundNumber.
    # The explicit boundary in the plan must not pass a second time.
    for n in (4,5):
        after=dict(live,round=n,turn_started=True)
        with patch.object(m,'native_resolution',return_value=0), patch.object(
                m,'read',side_effect=[after,reward]) as send:
            path,result=game.apply_plan(p,dict(live,actions=[dict(verb='PlayCard')]),
                dict(plan,actions=[dict(card,round=4),dict(end,round=4),dict(end,round=5)]))
            assert send.call_count==2 and len(path)==2 and result==reward
    # End-turn lethal can tick the engine history forward once. Damage
    # and the action that ended the fight still have to agree.
    game.p=None
    initial=dict(live,history=dict(potions_used=[],damage_taken=0))
    def lethal(turns,damage):
        done=dict(reward,hp=80,history=dict(potions_used=[],damage_taken=damage,rooms=[dict(turns=turns)]))
        with patch.object(m,'read',return_value=done):
            return game.apply_plan(p,initial,dict(plan,turn=4,loss=7,actions=[dict(end,round=4)]))
    assert lethal(5,7)[2:4]==(5,7)
    rejects(lambda: lethal(6,7))
    rejects(lambda: lethal(5,8))
    print('segmented replay OK')

if __name__=='__main__':
    check()
