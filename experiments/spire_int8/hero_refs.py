import ctypes
dll=ctypes.WinDLL(r'C:\Windows\System32\msvcp140.dll')
from pathlib import Path
import infer,torch,json
torch.set_num_threads(1)
root=Path(infer.__file__).parent.parent
refs={}
for hero in 'DEFECT IRONCLAD SILENT NECROBINDER REGENT FOOL'.split():
    engine=infer.AdvisorEngine(next((root/'models').glob(hero+'-*.pt')),device='cpu',vocab_dir=root/'vocab')
    for i in range(4):
        key=f'{hero}-{i}'
        r=engine.infer(req_id=i+1,game=hero,prev_action=-1,frame_bytes=Path('build/'+key+'.frame').read_bytes(),peek=True)
        refs[key]=[r['pwin'],[x['row'] for x in r['actions']]]
    print(hero,flush=True)
Path('build/refs.json').write_text(json.dumps(refs))
