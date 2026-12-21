import sys,os,zipfile,json,base64,subprocess,time
from pathlib import Path
import portable
dst=Path('build/release-test').resolve()
for name in ['SpireTerminal','SpireNet']:
    with zipfile.ZipFile('dist/'+name+'-win-x64.zip') as z:z.extractall(dst)
exe=dst/'SpireTerminal.exe'
portable.ROOT=dst
portable.PACKAGED=True
sys.executable=str(exe)
os.environ['SPIRENET_DIR']=str(dst/'missing')
assert portable.plugin() is None
del os.environ['SPIRENET_DIR']
assert portable.plugin()==(None,dst/'SpireNet')
refs=json.loads(Path('build/refs.json').read_text())
assert set(refs)=={f'{h}-{i}' for h in 'DEFECT IRONCLAD SILENT NECROBINDER REGENT FOOL'.split() for i in range(4)}
worker=portable.Advisor('DEFECT')
try:
    for key,(win,rows) in refs.items():
        hero=key.split('-')[0]
        args=dict(req_id=1,game=hero,prev_action=-1,frame_bytes=Path('build/'+key+'.frame').read_bytes(),peek=True)
        t=time.perf_counter()
        r=worker.infer(**args)
        elapsed=time.perf_counter()-t
        acts=r['actions']
        actual=[x['row'] for x in acts]
        assert r['frame_character']==hero
        assert abs(sum(x['prob'] for x in acts)-1)<1e-5
        print(key,rows[0],actual[0],round(100*abs(win-r['pwin']),3),round(elapsed*1000),set(rows)==set(actual),flush=True)
        assert set(rows)==set(actual), key
        live=worker.infer(**dict(args,peek=False,prev_action=-1 if key.endswith('-0') else 0))
        assert live['frame_character']==hero
        assert live==worker.infer(**dict(args,peek=False))
        if key.endswith('-3'):
            worker.reset_game(hero)
            opening=Path('build/'+hero+'-0.frame').read_bytes()
            initial=worker.infer(**dict(args,frame_bytes=opening,peek=False))
            worker.infer(**args)
            assert initial==worker.infer(**dict(args,frame_bytes=opening,peek=False))
            worker.reset_game(hero)
    assert worker.infer(**dict(args,game='again',frame_bytes=Path('build/DEFECT-0.frame').read_bytes()))['frame_character']=='DEFECT'
finally:worker.close()
