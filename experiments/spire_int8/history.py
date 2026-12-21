import mobile as m,os,json,pathlib,collections
r=pathlib.Path(os.environ['OLD'])
out=open('build/history.jsonl','w')
for f in sorted(r.glob('phone115-179*.json')):
 s=json.loads(f.read_bytes())
 if s['hero']!='DEFECT':continue
 p=m.spawn(s,True,True)
 counts=collections.Counter()
 try:
  d=m.read(p)
  for i,(k,h) in enumerate(s['moves']):
   if not m.matches(d,h):print('mismatch',i,d.get('kind'));break
   if not m.combat(d) and len(d['actions'])>1:
    print(json.dumps([s['seed'],i,d['kind'],d['frame_b64']]),file=out)
    counts[d['kind']]+=1
   d=m.read(p,k)
  print(f.name,i,counts,flush=True)
 finally:p.terminate()
