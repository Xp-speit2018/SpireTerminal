"""Check nested release archives without the game installed."""
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import json,sys

def inspect(archive):
    with ZipFile(archive) as z:
        for name in z.namelist():
            path=Path(name)
            if (path.suffix.lower() in {'.pck','.g32','.pt','.onnx','.save','.jsonl','.safetensors','.ckpt','.pdb','.log'}
                or path.name.lower() in {'game.json','fair-localization-eng.json','release_info.json','sts2.dll','godotsharp.dll','steam_api64.dll'}
                or name.startswith(('_internal/host/game/','SpireNet/','terminal-saves/'))
                or 'phone115' in name):
                raise ValueError('Unexpected release resource: '+name)
            if path.suffix in ('.zip','.pyz'):inspect(BytesIO(z.read(name)))
            if path.name=='catalog.json' and b'"text"' in z.read(name):raise ValueError(name)
            if path.name=='epochs-115.json':
                if any(set(row)-{'id','era','pos','kind','items'} for row in json.loads(z.read(name))):raise ValueError(name)
            if path.name=='mode_rules.json' and set(json.loads(z.read(name)))-{'ids','conflicts'}:raise ValueError(name)

if __name__=='__main__':
    inspect(sys.argv[1])
    print('Release resource checks passed')
