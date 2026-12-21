import sys,os,asyncio
if '--plugin' not in sys.argv:os.environ['SPIRENET_DIR']='missing-plugin'
import mobile as m,spire_client as c,portable
async def menu():
    app=c.Tower(c.request,c.History(),landing=True)
    async with app.run_test(size=(125,40)) as pilot:
        await pilot.pause()
        print(type(app.screen).__name__)
        assert type(app.screen).__name__=='StartMenu'
if '--menu' in sys.argv:
    try:asyncio.run(menu())
    finally:c.request(['stop'])
    sys.exit()
p=m.spawn(dict(hero='DEFECT',level=0,seed='PORTTEST'))
try:
    d=m.read_raw(p)
    print('event',d['kind'])
    if '--plugin' in sys.argv:
        import base64
        result=portable.Advisor('DEFECT').infer(req_id=1,game='smoke',frame_bytes=base64.b64decode(d['frame_b64']),prev_action=-1)
        print('prediction',result['pwin'])
    else:assert not m.prefs['net']
    for k in (0,0):
        d=m.read_raw(p,k)
        print(d['kind'])
    assert d['kind']=='Combat'
    print('solve {"MaxCombatSolveSeconds":3}',file=p.stdin,flush=True)
    r=m.read_raw(p)
    while r.get('progress'):r=m.read_raw(p)
    print('solver',r.get('won'),r.get('error'))
    assert r.get('won')
finally:p.terminate()
