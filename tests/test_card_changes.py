import asyncio
import mobile as m
import tower_ui as t
from journal import Journal,card_events,room_lines
from test_refresh import Probe
from itemtips import item_spans

def sample():
    d=dict(floor=2,current='2.3 Treasure',act_index=0,hp=55,max_hp=70,gold=20,
           deck=['DEFEND_DEFECT+','ZAP+','DEFEND_DEFECT'],
           timeline=[['遗物+','WAR_PAINT'],['升级','DEFEND_DEFECT+'],['升级','ZAP+']],
           card_changes=[dict(row=i+1,index=i,source='WAR_PAINT') for i in range(2)])
    j=Journal()
    j.observe(d,None,5)
    assert len(j.notices)==2 and j.notices[0][0]==5
    assert m.tr('WAR_PAINT') in room_lines(j.entry)[-1]
    other=j.fork()
    other.observe(dict(d,timeline=[['成长','DEFEND_DEFECT']],card_changes=[dict(row=0,index=2)]),None,6)
    assert len(other.notices)==3 and len(j.notices)==2
    x=dict(d,timeline=[['卡牌−','ZAP'],['卡牌+','ZAP+']],transforms=[['ZAP','ZAP']],
           card_changes=[dict(row=0,index=-1),dict(row=1,index=1)])
    assert card_events(x,d)[1][0]=='变化'
    assert card_events(dict(x,transforms=[]),d)[1][0]=='卡牌+'
    return m.deck_labels(d),[n[1:] for n in other.notices]

async def test():
    cards,events=sample()
    app=Probe(lambda a:'')
    async with app.run_test(size=(125,42)) as p:
        await p.pause()
        app.fill_grid(cards)
        await p.pause()
        grid=app.query_one('#grid')
        title=app.query_one('#deck_title')
        before=grid.region
        app.deck_feedback(events)
        await p.pause()
        assert grid.region==before and set(grid.highlights)==set(cards[:2])
        assert m.tr('WAR_PAINT') in title.source.plain
        assert cards[0] in [name for _,_,name in item_spans(title.source)]
        assert len(app.change_queue)==2
        await p.pause(3.1)
        assert set(grid.highlights)=={cards[2]}
        area=app.query_one('#deck_area')
        area.add_class('choosing')
        title.update('Select')
        app.deck_feedback([])
        assert title.source.plain=='Select' and not grid.highlights
        area.remove_class('choosing')
        app.deck_feedback([])
        assert grid.highlights
        app.deck_feedback([],True)
        assert not grid.highlights and not app.change_queue
        print('OK',t.LANG)
asyncio.run(test())
