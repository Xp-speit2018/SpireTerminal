from route_lines import connectors
from terminal import tr,boss_name
def chart(d,r=None,*,output=None,numbers=None):
 from functools import partial
 import builtins
 print=partial(builtins.print,file=output)
 nodes={};links={};travel={}
 for line in d['map']:
  loc,t,_,dest=line.split(' ',3)
  row,c=map(int,loc.split('.'))
  nodes[row,c]=dict(Monster='👾',Elite='👹',Unknown='❓',Shop='🏪',Treasure='🎁',RestSite='🔥',Boss='👑',Ancient='🐳').get(t,'🔹')
  links[row,c]=[int(v) for v in dest.split(',') if v]
 cur=d['current'].split()[0] if d['current'] else ''
 probs={a['row']:a['prob'] for a in r['actions']} if r else {}
 for i,a in enumerate(d['actions']):
  if a['verb']=='Travel':travel[a['source'].split()[0]]=i
 if numbers is None:numbers={i:str(i+1) for i in travel.values()}
 best=max(travel,key=lambda k:probs.get(travel[k],-1)) if travel and any(i in probs for i in travel.values()) else None
 bosses=[boss_name(d,x) for x in (d['boss'],d['boss2']) if x]
 labels=dict(zip(sorted(y for (y,c),icon in nodes.items() if icon=='👑'),bosses))
 print('@当前 +可走 *路线首选')
 print('   '+''.join(f' {c}  ' for c in range(max(c for row,c in nodes)+1)))
 for row in sorted(set(x for x,c in nodes),reverse=True):
  a=[' ']*36;b=a.copy()
  for (y,c),t in nodes.items():
   if row!=y:continue
   key=f'{y}.{c}';idx=4*c+1
   a[idx]=t;a[idx+1]=""
   a[idx-1]='@' if key==cur else '*' if key==best else '+' if key in travel else ' '
   if key in travel and len(numbers[travel[key]])==1:a[idx+2]=numbers[travel[key]]
  print(f'{row:02} '+''.join(a).rstrip()+('  '+labels[row] if row in labels else ''))
  if row>min(y for y,c in nodes):
   lower=[(c,j) for (y,c),ds in links.items() if y==row-1 for j in ds]
   for line in connectors(lower,row in (min(y for y,c in nodes)+1,max(y for y,c in nodes))):
    print(line)
 for key,i in travel.items():
  print('*' if best==key else '+',numbers[i],tr(d['actions'][i]['source']),f'{probs[i]:.1%}' if i in probs else '—')
