"""Compare independent noncombat previews on identical raw observations."""
import sys,json,base64,ctypes,time
from pathlib import Path
from collections import defaultdict
ref='ref' in sys.argv
if ref:
 dll=ctypes.WinDLL(r'C:/Windows/System32/msvcp140.dll')
 import infer,torch
 torch.set_num_threads(1)
 root=Path(infer.__file__).parent.parent
else:
 import portable
 portable.ROOT=Path('build/release-test').resolve()
 portable.PACKAGED=True
 sys.executable=str(portable.ROOT/'SpireTerminal.exe')
 worker=portable.Advisor('DEFECT')
out=Path('build/batch-'+('ref' if ref else 'cpu')+'.jsonl')
import hashlib
done={json.loads(l)[0] for l in out.open()} if out.exists() else set()
try:
 with out.open('a') as f:
  while True:
   groups=defaultdict(dict)
   for source in ['saved','reconstructed']:
    for l in open('build/'+source+'.jsonl'):
     if not l.endswith(chr(10)):continue
     h,s,i,k,b,_=json.loads(l)
     key=hashlib.sha256(b.encode()).hexdigest()
     if key not in done:groups[h].setdefault(key,(source,s,i,k,b))
   if not groups:break
   for h,frames in groups.items():
    if ref:worker=infer.AdvisorEngine(next((root/'models').glob(h+'-*.pt')),device='cpu',vocab_dir=root/'vocab')
    print(h,len(frames),flush=True)
    for key,(source,s,i,k,b) in frames.items():
     try:
      r=worker.infer(req_id=i+1,game=s,prev_action=-1,frame_bytes=base64.b64decode(b),peek=True)
      assert r.get('frame_character',h)==h
      data=[r['pwin'],[[a['row'],a['prob']] for a in r['actions']]]
     except Exception as e:data=[None,str(e)[:200]]
     print(json.dumps([key,h,source,s,i,k,*data]),file=f,flush=True)
     done.add(key)
finally:
 if not ref:worker.close()

