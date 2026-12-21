import json,collections,hashlib
from pathlib import Path
def read(name):
 return [json.loads(l) for l in Path('build/'+name+'.jsonl').open() if l.endswith(chr(10))]
def load(name):
 return {r[0]:r for r in read('batch-'+name)}
ref,cpu=load('ref'),load('cpu')
print('processed',len(ref),len(cpu))
groups=collections.defaultdict(list)
errors=collections.Counter()
seen=set()
for source in ['saved','reconstructed']:
 for h,s,i,k,b,_ in read(source):
  key=hashlib.sha256(b.encode()).hexdigest()
  if key in seen:continue
  seen.add(key)
  if key not in ref or key not in cpu:continue
  w,a=ref[key][-2:]
  v,c=cpu[key][-2:]
  if w is None or v is None:
   errors[h,k,str(a if w is None else c)[:90]]+=1
   continue
  if set(dict(a))!=set(dict(c)):
   errors['row differences']+=1
  if set(x for x,p in a if p>0)!=set(x for x,p in c if p>0):
   errors[h,k,'legal']+=1
  if sum(p>0 for _,p in a)<2:
   errors[h,k,'single']+=1
   continue
  x,p=a[0]
  for label in [source+' '+h,source,source+' kind '+k,'total','hero '+h,'high' if p>=.9 else 'other']:
   groups[label].append((s,x==c[0][0],x in dict(c[:2]),abs(w-v),p-dict(a).get(c[0][0],0),p))
print('unique',len(seen),'errors',errors.most_common(8))
for label,rows in sorted(groups.items()):
 s,a,b,d,g,p=zip(*rows)
 n=len(a)
 print(label,len(set(s)),sum(a),n,round(100*sum(a)/n,2),sum(b),round(100*sum(d)/n,3),round(100*max(g),2),round(100*max((x for x,y in zip(p,a) if not y),default=0),2))

