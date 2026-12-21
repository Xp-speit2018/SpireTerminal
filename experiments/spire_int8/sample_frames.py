import mobile as m,base64,pathlib
for hero in 'DEFECT IRONCLAD SILENT NECROBINDER REGENT FOOL'.split():
 p=m.spawn(dict(hero=hero,level=0,seed='ENCODETEST'),True,True)
 try:
  d=m.read(p)
  for i in range(15):
   print(hero,i,d.get('kind'),flush=True)
   pathlib.Path(f'build/{hero}-{i}.frame').write_bytes(base64.b64decode(d['frame_b64']))
   if m.combat(d):break
   k=next(j for j,a in enumerate(d['actions']) if a['verb'] not in ('UsePotion','DiscardPotion'))
   d=m.read(p,k)
 finally:p.terminate()
