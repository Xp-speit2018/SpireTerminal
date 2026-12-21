from pathlib import Path
import portable,sys,time
dst=Path('build',sys.argv[1]).resolve()
portable.ROOT=dst
portable.PACKAGED=True
sys.executable=str(dst/'SpireTerminal.exe')
def timed(label,fn):
 t=time.perf_counter()
 r=fn()
 print(label,round(1000*(time.perf_counter()-t)),flush=True)
 return r
worker=timed('spawn',lambda:portable.Advisor('IRONCLAD'))
try:
 def run(hero,key):
  raw=Path('build/'+hero+'-0.frame').read_bytes()
  r=timed(hero+' '+key,lambda:worker.infer(frame_bytes=raw,game=key,prev_action=-1,req_id=1))
  assert r['frame_character']==hero and r['actions']
  worker.reset_game(key)
 run('IRONCLAD','menu')
 run('IRONCLAD','new')
 if 'warm' in sys.argv:timed('selection',lambda:worker.call(preload='DEFECT'))
 run('DEFECT','switch')
 run('DEFECT','again')
 run('IRONCLAD','back')
finally:worker.close()
