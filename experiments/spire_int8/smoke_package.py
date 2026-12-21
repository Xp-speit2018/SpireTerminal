import sys,tempfile,zipfile,json
from pathlib import Path
tmp=Path(tempfile.mkdtemp(dir='build'))
with zipfile.ZipFile(sys.argv[1]) as z:z.extractall(tmp)
plugin=(tmp/'SpireNet').resolve()
sys.path[:]=[str(plugin),*[p for p in sys.path if Path(p).parent==Path(sys.executable).parent or Path(p)==Path(sys.executable).parent]]
from encoder import Encoder
from cpu_model import Model
for hero,file in json.loads((plugin/'manifest.json').read_bytes())['models'].items():
    enc=Encoder(hero)
    m=Model(plugin/file)
    if hero=='DEFECT':
        for i,expected in enumerate([0,1,4]):
            out=m.predict(enc.encode(Path(f'build/frame{i}').read_bytes(),peek=True))
            assert out['probabilities'].argmax()==expected
    print(hero,'OK')
assert not {'torch','onnx','infer','spire'}&sys.modules.keys()
