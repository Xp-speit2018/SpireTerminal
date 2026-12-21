import sys,ctypes,json,base64
from pathlib import Path
ref='ref' in sys.argv
if ref:
 dll=ctypes.WinDLL('C:/Windows/System32/msvcp140.dll')
 import infer,torch
 torch.set_num_threads(1)
 root=Path(infer.__file__).parent.parent
else:
 import portable
 portable.ROOT=Path('build/release-test').resolve()
 portable.PACKAGED=True
 sys.executable=str(portable.ROOT/'SpireTerminal.exe')
 worker=portable.Advisor('DEFECT')
last=None
try:
 with open('build/seq-'+('ref' if ref else 'cpu')+'.jsonl','w') as out:
  for line in open('build/sequence.jsonl'):
   h,s,i,k,b,prev=json.loads(line)
   if last!=h and ref:worker=infer.AdvisorEngine(next((root/'models').glob(h+'-*.pt')),device='cpu',vocab_dir=root/'vocab')
   last=h
   args=dict(req_id=i+1,game=s,prev_action=prev,frame_bytes=base64.b64decode(b))
   r=worker.infer(**args)
   if not ref and i==0:
    worker.reset_game(s)
    worker.infer(**dict(args,peek=True))
    assert r==worker.infer(**args)
   print(json.dumps([h,s,i,k,r.get('ux_guard_event'),[[x['row'],x['prob'],x.get('banned',False)] for x in r['actions']]]),file=out,flush=True)
finally:
 if not ref:worker.close()
