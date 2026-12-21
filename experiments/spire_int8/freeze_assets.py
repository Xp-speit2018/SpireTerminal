"""Conversion-side step. Freeze generated assets for the offline release job."""
import hashlib,json,sys
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
root=Path('build/tokenizer/spire_cpu')
files={f'spire_cpu/{p.name}':p for p in root.glob('*.py')}
models={}
for arg in sys.argv[1:]:
    path=Path(arg)
    hero=path.stem.upper()
    if not hero.isalpha() or hero in models:raise ValueError(hero)
    folder=root/hero
    files[f'{hero}.g32']=path
    for name in ['config.json','vocab.json','curses.json']:
        files[f'spire_cpu/{hero}/{name}']=folder/name
    if json.loads((folder/'config.json').read_bytes())['removal_rule']:
        files[f'spire_cpu/{hero}/ratings.json']=folder/'ratings.json'
    models[hero]=hero+'.g32'
if not models:raise SystemExit('Supply HERO.g32 files')
with ZipFile('build/spire-assets.zip','w',ZIP_DEFLATED) as z:
    hashes={}
    for key,path in sorted(files.items()):
        data=path.read_bytes()
        hashes[key]=hashlib.sha256(data).hexdigest()
        z.writestr(key,data)
    z.writestr('manifest.json',json.dumps(dict(version=1,models=models,sha256=hashes)))
