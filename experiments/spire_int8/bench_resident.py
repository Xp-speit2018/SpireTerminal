from pathlib import Path
import sys,time,mobile as m,portable
dst=Path('build/release-test').resolve()
portable.ROOT=dst
portable.PACKAGED=True
sys.executable=str(dst/'SpireTerminal.exe')
m.prefs['net']=True
def wait():
 m.inference.submit(lambda:None).result(timeout=40)
def bench(hero):
 net=m.resident_net.result()
 t=time.perf_counter()
 r=m.inference.submit(net.infer,game='test',frame_bytes=Path('build/'+hero+'-0.frame').read_bytes()).result()
 assert r['frame_character']==hero
 print(hero,net.p.pid,round(1000*(time.perf_counter()-t)),flush=True)
 net.reset_game('test')
try:
 t=time.perf_counter()
 m.warm_recommendations({})
 wait()
 print('menu',round(1000*(time.perf_counter()-t)),flush=True)
 bench('IRONCLAD')
 t=time.perf_counter()
 m.preload_hero('DEFECT')
 wait()
 print('preload',round(1000*(time.perf_counter()-t)),flush=True)
 bench('DEFECT')
 bench('IRONCLAD')
 bench('DEFECT')
finally:m.shutdown_recommendations()
