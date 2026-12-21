import ctypes,json,base64,sys,time
dll=ctypes.WinDLL(r'C:\Windows\System32\msvcp140.dll')
from encoder import Encoder
from pathlib import Path
import numpy as np
def compare(batch,ref):
    assert batch.keys()==ref.keys()
    for k,x in batch.items():
        y=np.asarray(ref[k])
        assert x.dtype==y.dtype and x.shape==y.shape and x.tobytes()==y.tobytes(),k

for hero in 'DEFECT FOOL IRONCLAD NECROBINDER REGENT SILENT'.split():
    e=Encoder(hero)
e=Encoder('DEFECT')
for i in range(3):
    x=e.encode(Path(f'build/frame{i}').read_bytes(),peek=True)
    with np.load(f'build/d{i}.npz') as d:compare(x,{k:d[k] for k in x})
assert 'torch' not in sys.modules
print('six configs and three golden frames OK')
if '--reference' in sys.argv:
    import torch,infer
    torch.set_num_threads(1)
    mod=Path(infer.__file__).parent.parent
    engine=infer.AdvisorEngine(next((mod/'models').glob('DEFECT-*.pt')),device='cpu',vocab_dir=mod/'vocab')
    m=engine.model
    ts=[]
    for line in open('build/history.jsonl'):
        seed,i,kind,s=json.loads(line)
        raw=base64.b64decode(s)
        frame=infer.parse_frame(raw)
        enc=m.tok.encode_batch([frame],sort=True)
        state=m.make_trackers()
        state.cycle.observe(frame,enc.samples()[0])
        ref=m.tok.collate_encoded(enc,0,1)
        t=time.perf_counter()
        out=e.encode(raw,peek=True)
        ts.append((time.perf_counter()-t)*1000)
        compare(out,ref)
    print(len(ts),np.percentile(ts,[50,95,100]))
if '--runtime' in sys.argv:
    from cpu_model import Model
    model=Model('build/defect.g32')
    frames=[Path(f'build/frame{i}').read_bytes() for i in range(3)]
    control=Encoder('DEFECT')
    first=e.encode(frames[0])
    compare(first,control.encode(frames[0]))
    e.encode(frames[1],peek=True)
    compare(e.encode(frames[0]),first)
    compare(e.encode(frames[1],0),control.encode(frames[1],0))
    e.reset()
    for i,raw in enumerate(frames):
        pred=model.predict(e.encode(raw,peek=True))
        print(i,pred['probabilities'].argmax())
    assert not {'torch','onnx','infer','spire'}&sys.modules.keys()
if '--heroes' in sys.argv:
    import torch,infer
    torch.set_num_threads(1)
    mod=Path(infer.__file__).parent.parent
    for hero in 'DEFECT IRONCLAD SILENT NECROBINDER REGENT FOOL'.split():
        raw=Path('build/'+hero+'.frame').read_bytes()
        m=infer.AdvisorEngine(next((mod/'models').glob(hero+'-*.pt')),device='cpu',vocab_dir=mod/'vocab').model
        frame=infer.parse_frame(raw)
        enc=m.tok.encode_batch([frame],sort=True)
        state=m.make_trackers()
        state.cycle.observe(frame,enc.samples()[0])
        ref=m.tok.collate_encoded(enc,0,1)
        compare(Encoder(hero).encode(raw),ref)
        print(hero,len(ref))
