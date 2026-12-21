import json,collections,statistics
data=[json.loads(x) for x in open('build/results.jsonl')]
def show(k,group):
 if not group:return
 print(k,len(group),*[sum(r[0][0]==r[j][0] for r in group) for j in (1,2,3)],*[round(statistics.mean(r[j][2] for r in group)*100,2) for j in (1,2,3)])
rows=[r for s,i,k,r in data]
show('all',rows)
show('>=90%', [r for r in rows if r[0][1]>=.9])
show('>=70%', [r for r in rows if r[0][1]>=.7])
for c in sorted({k for s,i,k,r in data} | {s for s,i,k,r in data}):show(c,[r for s,i,k,r in data if c in (s,k)])
show('without Reward',[r for s,i,k,r in data if k!='Reward'])
show('cards',[r for s,i,k,r in data if k in ('CardReward','CardSelect')])
for j in (1,2,3):
 diffs=[r[0][1] for r in rows if r[0][0]!=r[j][0]]
 print('flips',j,len(diffs),round(max(diffs,default=0),4))
