from pathlib import Path
import mobile as m,sys,json
seen=set()
with open('build/sequence.jsonl','w') as out:
 for file in sorted(Path(sys.argv[1]).glob('phone115*.json'),key=lambda x:-x.stat().st_size):
  s=json.loads(file.read_bytes())
  if not s.get('moves') or s['seed'] in seen:continue
  seen.add(s['seed'])
  p=m.spawn(s,True,True)
  try:
   d=m.read(p)
   prev=-1
   for i,(k,sig) in enumerate(s['moves']):
    assert m.matches(d,sig),(i,d.get('kind'))
    if not m.combat(d):
     print(json.dumps([s['hero'],s['seed'],i,d['kind'],d['frame_b64'],prev]),file=out,flush=True)
    d=m.read(p,k)
    prev=m.action_index(k)
   print(s['hero'],i,flush=True)
  finally:p.terminate()
