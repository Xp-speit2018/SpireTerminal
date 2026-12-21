"""Runs only inside the optional SpireAdvisor environment."""
import sys,json,base64
from pathlib import Path
out=sys.stdout
sys.stdout=sys.stderr
mod=Path(sys.argv[1])
sys.path.insert(0,str(mod/'server'))
from infer import AdvisorEngine
models=mod/'models'
ckpt=next(models.glob(sys.argv[2]+'-*.pt'),None) or next(models.glob('*.pt'))
engine=AdvisorEngine(ckpt,device='cuda',vocab_dir=mod/'vocab',models_dir=models,auto_switch_models=True)
for line in sys.stdin:
    data=json.loads(line)
    if 'reset' in data:result=engine.reset_game(data['reset'])
    else:
        data['frame_bytes']=base64.b64decode(data['frame_bytes'])
        result=engine.infer(**data)
        if result.get('character_mismatch'):
            result={'error':'SpireNet 未找到匹配的角色权重'}
    print(json.dumps(result),file=out,flush=True)
