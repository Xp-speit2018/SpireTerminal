import mobile as m,json,os,sys
from pathlib import Path
heroes='DEFECT IRONCLAD SILENT NECROBINDER REGENT FOOL'.split()
def emit(f,h,s,i,d,prev):
 if not m.combat(d) and len(d['actions'])>1:
  print(json.dumps([h,s,i,d['kind'],d['frame_b64'],prev]),file=f,flush=True)
if 'saved' in sys.argv:
 seen=set()
 with open('build/saved.jsonl','w') as f:
  for root in map(Path,sys.argv[2:]):
   for file in sorted(root.glob('phone115*.json'),key=lambda x:-x.stat().st_size):
    s=json.loads(file.read_bytes())
    if not s.get('moves') or s.get('imported'):continue
    h=s['hero']
    p=m.spawn(s,True,True)
    try:
     d=m.read(p)
     for i,(k,sig) in enumerate(s['moves']):
      if not m.matches(d,sig):print('diverged',h,i);break
      key=h,s['seed'],i,sig
      if key not in seen:emit(f,h,s['seed'],i,d,-1)
      seen.add(key)
      d=m.read(p,k)
     print(h,i,len(s['moves']),flush=True)
    finally:p.terminate()
else:
 p=m.prepare_run()
 try:
  with open('build/reconstructed.jsonl','w') as f:
   seen=set()
   for file in sorted(Path(os.environ['APPDATA'],'SlayTheSpire2/steam').glob('*/profile*/saves/history/*.run'),reverse=True):
    s=json.loads(file.read_bytes())
    h=s['players'][0]['character'].split('.')[-1]
    seed=s['seed']
    if h not in heroes or (h,seed) in seen or len(s['players'])!=1 or s.get('is_custom_game'):continue
    seen.add((h,seed))
    print('launch '+json.dumps(dict(hero=h,seed=seed,level=s.get('ascension',0),mode='standard',mods=[],origin='')),file=p.stdin,flush=True)
    d=m.read(p)
    if len(seen)==1:print(d.get('kind'),d.get('actions'),flush=True)
    stats=s['map_point_history'][0][0]['player_stats'][0] if s.get('map_point_history') and s['map_point_history'][0] else {}
    picked=next((x.get('TextKey') for x in stats.get('ancient_choice',[]) if x.get('was_chosen')),None)
    for i in range(8):
     if d.get('type')!='decision' or m.combat(d):break
     emit(f,h,seed,i,d,-1)
     k=next(j for j,a in enumerate(d['actions']) if a['verb'] not in ('UsePotion','DiscardPotion'))
     if i==0:k=next((j for j,a in enumerate(d['actions']) if a['source']==picked),k)
     d=m.read(p,k)
    if len(seen)%20==0:print(len(seen),h,flush=True)
    m.read_raw(p,-1)
 finally:p.terminate()

