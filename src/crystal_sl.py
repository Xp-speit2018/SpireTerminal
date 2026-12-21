# SL only. Keep distinct objectives alive through the last click.
def routes(d):
 cells=d['crystal']
 masks={};types={};actions=[]
 for i,(a,c) in enumerate(zip(d['actions'],cells)):
  j=a['source_index'];g=c['group']
  if g>=0:
   masks[g]=masks.get(g,0)|(1<<j)
   types[g]=c['item'][13:]
  actions.append((1<<j,sum(1<<v for v in set(c['cells'])),i))
 groups=[(m,m.bit_count(),types[g]) for g,m in masks.items()]
 def score(mask):
  out=[0,0,0,0];progress=0
  for m,n,t in groups:
   bits=(mask&m).bit_count()
   if bits==n:
    if t=='Curse':return (-10000,)*4
    out[['Relic','Gold','CardReward','Potion'].index(t)]+=1
   elif t!='Curse':progress+=bits*(9 if t=='Relic' else 1)
  r,g,c,p=out
  total=100*r+20*g+23*c+15*p+progress
  return total+500*r,total+100*g,total+100*c,total+100*p
 beam={0:()}
 for _ in range(cells[0]['left']):
  nxt={}
  for mask,path in beam.items():
   for bit,area,i in actions:
    if not mask&bit:nxt.setdefault(mask|area,path+(i,))
  scores={m:score(m) for m in nxt}
  beam={}
  for j in range(4):
   for m in sorted(nxt,key=lambda m:-scores[m][j])[:36]:beam[m]=nxt[m]
 seen=set()
 for j in range(4):
  m=max(beam,key=lambda m:scores[m][j])
  key=tuple(i for i,(b,n,t) in enumerate(groups) if m&b==b)
  if key in seen or scores[m][j]<0:continue
  seen.add(key)
  yield [(d['actions'][i]['source_index'],cells[i]['cells']) for i in beam[m]]
