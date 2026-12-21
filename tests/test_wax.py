import mobile as m,language as l
from tower_ui import RelicGrid,history_tip
from itemtips import tip,rarities,item_text
d=dict(relics=['ANCHOR']*4,wax=[None,'wax','melted','wax'],counters=[None,3,4,3],relic_text=['base','active','lost','active'])
v=m.inventory(d)
names=v['gear'].split('  ')
print(names)
a,b,c,_=names
assert b==l.wax_name(a)+'〔3〕' and l.MELTED in c and '4' not in c
assert 'base' in tip(a,v['details']).plain and 'active' in tip(b,v['details']).plain
assert 'lost' in tip(c,v['details']).plain
assert rarities[a]==rarities[l.wax_name(a)]
assert 'strike' in str(item_text(c).spans)
import asyncio
from textual.app import App
async def check():
    app=App()
    async with app.run_test():
        g=RelicGrid(id='relics')
        await app.mount(g)
        g.set_cards(names)
        assert len(g.cells)==4
asyncio.run(check())
print(tip(c,v['details']).plain,history_tip('第2层  ·  test\n融化  '+l.wax_name(a)).plain)
