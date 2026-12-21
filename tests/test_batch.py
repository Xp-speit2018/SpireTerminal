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
    end = dict(kind='EndTurn', round=1)
    card = dict(kind='PlayCard', round=2, card='STRIKE', occ=0, up=1,
                target=0, id=12, stateKey='unique', stateOcc=0)
    potion = dict(kind='UsePotion', round=2)
    batch = m.ReplayBatch([end, card, potion, end])
    batch.offset = 1
    p = SimpleNamespace(stdin=io.StringIO(), replay_batch=batch, stdout=iter([
        '{"type":"decision","queued":0,"resolved":2}\n',
        '{"type":"decision","queued":null,"resolved":null}\n',
        '{"type":"decision","queued":null,"resolved":null}\n',
    ]))
    assert m.read(p, 3) == {'type':'decision'}
    sent = json.loads(p.stdin.getvalue())
    assert sent['replay'] and sent['batch'] == [m.batch_action(card)]
    batch.offset = 2
    rejects(lambda: m.resolve_card(p, dict(m.card_request(card),CardOccurrence=1)))
    rejects(lambda: m.read(p, 0))  # missing card resolution
    assert m.resolve_card(p, m.card_request(card)) == 2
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
    print('segmented replay OK')

if __name__=='__main__':
    check()
