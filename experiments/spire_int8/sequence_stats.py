"""Compare ordered noncombat responses, including guard metadata and masks."""
import collections,json
from pathlib import Path

def read(name):
    return [json.loads(line) for line in Path('build',name+'.jsonl').open()]

frames=read('sequence')
ref=read('seq-ref')
cpu=read('seq-cpu')
print('counts',len(frames),len(ref),len(cpu))
stats=collections.defaultdict(collections.Counter)
issues=[]
for frame,a,b in zip(frames,ref,cpu):
    assert frame[:4]==a[:4]==b[:4]
    h,s,i,k,event,actions=a
    got=b[-1]
    assert len(actions)==len(got) and {x[0] for x in actions}=={x[0] for x in got}
    assert abs(sum(p for _,p,_ in got)-1)<1e-5
    assert all(p==0 for _,p,ban in got if ban)
    if event!=b[4] or {r for r,_,ban in actions if ban}!={r for r,_,ban in got if ban}:
        issues.append((h,i,k,event,b[4]))
    if event:print('guard',h,i,event,actions[0],got[0])
    if sum(not ban for _,_,ban in actions)<2:continue
    for label in (h,'total'):
        stats[label].update(n=1,match=int(actions[0][0]==got[0][0]),top2=int(actions[0][0] in [x[0] for x in got[:2]]))
print(dict(stats),'issues',len(issues),issues[:8])
assert len(frames)==len(ref)==len(cpu)>0
assert not issues
