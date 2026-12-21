import asyncio
import mobile as m
from tower_ui import RelicGrid,route_map
from textual.app import App
from itemtips import tip
from journal import Journal
async def run():
 app=App()
 async with app.run_test(size=(130,44)) as pilot:
    g=RelicGrid(id='relics')
    await app.mount(g)
    d=dict(relics=['ANCHOR']*4,relic_views=[dict(status='Active',body='A',more=[dict(title='Title',text='Detail')]),dict(status='Disabled',body='B'),dict(used=True,body='C'),dict(status='Normal',stack=3,body='D')])
    data=m.inventory(d)
    names=data['gear'].split('  ')
    g.set_cards(names,data['gear_views'])
    assert len(g.cells)==4 and '×3' in names[3]
    assert 'Detail' in g.relic_tip(0).plain and 'Detail' not in g.relic_tip(1).plain
    assert '#51432b' in str(g.cell_label(0,names[0]).spans)
    assert '#788494' in str(g.cell_label(1,names[1]).spans)
    assert '#ff998b' in str(g.relic_tip(2).spans)
    d['relic_views'][0]['status']='Normal'
    g.set_cards(names,m.inventory(d)['gear_views'])
    assert '#51432b' not in str(g.cell_label(0,names[0]).spans)
    lines=['02  👾  +👹1']
    w=route_map(lines,{'_quests':{'2.1':[dict(title='Quest',text='Marked')]},'2.1':'history'})
    plain=route_map(lines,{'2.1':'history'})
    assert w.targets==plain.targets and w.base_text.plain==plain.base_text.plain
    assert 'Marked' in w.dominions[0][-1].plain and w.past==plain.past
    await pilot.pause()
    print('OK',m.language.LANG)
if __name__=='__main__':asyncio.run(run())
