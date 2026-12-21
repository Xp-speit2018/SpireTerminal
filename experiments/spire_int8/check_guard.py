import ctypes,json,hashlib,base64
from pathlib import Path
dll=ctypes.WinDLL('C:/Windows/System32/msvcp140.dll')
import infer,torch
torch.set_num_threads(1)
root=Path(infer.__file__).parent.parent
def load(n):
 return {r[0]:r for r in map(json.loads,open('build/batch-'+n+'.jsonl'))}
ref,cpu=load('ref'),load('cpu')
frames={}
for source in ['saved','reconstructed']:
 for h,s,i,k,b,_ in map(json.loads,open('build/'+source+'.jsonl')):
  frames[hashlib.sha256(b.encode()).hexdigest()]=b
last=None
with open('build/guard.jsonl','w') as log:
 for key,(key,h,src,s,i,k,w,a) in sorted(ref.items(),key=lambda pair:pair[1][1]):
  if key not in cpu or w is None or cpu[key][-2] is None:continue
  c=cpu[key][-1]
  if a[0][0]==c[0][0] and {x for x,p in a if p>0}=={x for x,p in c if p>0}:continue
  if last!=h:
   engine=infer.AdvisorEngine(next((root/'models').glob(h+'-*.pt')),device='cpu',vocab_dir=root/'vocab')
   last=h
  def run(enabled):
   engine.set_ux_guard_enabled(enabled)
   return engine.infer(req_id=i+1,game=s,prev_action=-1,frame_bytes=base64.b64decode(frames[key]),peek=True)
  r=run(True)
  raw=run(False)['actions'][0]
  print(json.dumps([key,h,src,k,a[0],c[0],r['ux_guard_event'],r['ux_guard_reason'],raw['row'],raw['prob'],sum(p>0 for _,p in a)]),file=log,flush=True)
