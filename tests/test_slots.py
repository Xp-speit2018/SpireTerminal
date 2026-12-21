import asyncio,tempfile,os
from pathlib import Path
import profiles as p,spire_client as c
async def test():
    c.request_at=lambda *a:'OK'
    app=c.Tower(c.request,c.History(),landing=True)
    async with app.run_test(size=(125,40)) as pilot:
        await pilot.pause()
        m=app.screen
        async def pick(k):
            m.choices.highlighted=m.fields.index(k)
            await pilot.press('enter')
            await pilot.pause()
        await pick('slots')
        await pick('create')
        await pilot.press('a','b','enter')
        assert m.page=='home' and p.LABELS[m.n]=='ab',(m.page,p.LABELS)
        n=m.n
        assert p.last()==n and p.streaks({},n)=={}
        p.path(n).write_text('{"ended":true,"dread_counts":{"DEFECT":3}}')
        await pick('slots')
        await pick('slot'+n)
        await pick('rename')
        m.query_one('#slotname').value='测试'
        await pilot.click('#save_name')
        await pilot.pause()
        assert p.LABELS[n]=='测试'
        await pick('slot'+n)
        await pick('delete')
        assert m.choices.highlighted==0
        await pick('remove')
        assert m.n=='0' and n in p.DELETED
        await pick('trash')
        await pick('recover_'+n)
        await pick('slot'+n)
        await pick('use')
        assert p.last()==n and m.state['dread_counts']['DEFECT']==3
        for name in ('  ','测试','[hi]'):
            try:p.update_slot('create',name=name)
            except ValueError:continue
            raise AssertionError(name)
        p.update_slot('delete','0')
        p.reload_slots()
        assert list(p.LABELS)==[n]
        print('CRUD OK')
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:
        p.BASE=p.ROOT=Path(d)
        p.reload_slots()
        asyncio.run(test())
