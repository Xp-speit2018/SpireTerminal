"""Offline Windows plugin build. Only stdlib, frozen assets and CP311 runtime dependencies."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import argparse,hashlib,json,sys
root=Path(__file__).resolve().parents[1]
heroes=set('DEFECT SILENT IRONCLAD NECROBINDER REGENT FOOL'.split())

def build(assets,deps,partial):
    with ZipFile(assets) as src:
        meta=json.loads(src.read('manifest.json'))
        available=set(meta['models'])
        if meta['version']!=1 or not available or not available<=heroes:raise ValueError('Invalid asset manifest')
        if not partial and heroes-available:raise ValueError('Missing models: '+str(sorted(heroes-available)))
        for hero in available:
            if meta['models'][hero]!=hero+'.g32':raise ValueError(hero)
            for name in ['spire_cpu/ux_guard.py',f'spire_cpu/{hero}/curses.json',hero+'.g32',f'spire_cpu/{hero}/config.json',f'spire_cpu/{hero}/vocab.json']:
                if name not in meta['sha256']:raise ValueError(name)
        for name,digest in meta['sha256'].items():
            if '..' in name or ':' in name or '\\' in name or not (name.startswith('spire_cpu/') or name in meta['models'].values()):raise ValueError(name)
            if hashlib.sha256(src.read(name)).hexdigest()!=digest:raise ValueError('Corrupt asset '+name)
        out=root/'dist'/('SpireNet-'+'-'.join(sorted(available))+'.zip' if available!=heroes else 'SpireNet-win-x64.zip')
        out.parent.mkdir(exist_ok=True)
        tmp=out.with_suffix('.tmp')
        with ZipFile(tmp,'w',ZIP_DEFLATED,compresslevel=4) as z:
            def add(key,data):
                meta['sha256'][key]=hashlib.sha256(data).hexdigest()
                z.writestr('SpireNet/'+key,data)
            for name in meta['sha256']:
                z.writestr('SpireNet/'+name,src.read(name))
            for name in ('encoder.py','cpu_model.py','g32.py'):
                add(name,(root/'experiments/spire_int8'/name).read_bytes())
            for part in ('numpy','numpy.libs','numpy-1.26.4.dist-info','onnxruntime','onnxruntime-1.22.1.dist-info','packaging'):
                folder=deps/part
                if not folder.is_dir():raise FileNotFoundError(folder)
                for f in sorted(folder.rglob('*')):
                    if not f.is_file():continue
                    rel=f.relative_to(folder)
                    if {'__pycache__','tests'}.intersection(rel.parts):continue
                    if part=='onnxruntime' and len(rel.parts)>1 and rel.parts[0]!='capi':continue
                    add(f.relative_to(deps).as_posix(),f.read_bytes())
            for f in (root/'notices').iterdir():
                if f.is_file():z.write(f,'SpireNet/notices/'+f.name)
            meta['release']=(root/'VERSION').read_text().strip()
            z.writestr('SpireNet/manifest.json',json.dumps(meta))
        tmp.replace(out)
        print(out,out.stat().st_size)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('assets',type=Path)
    p.add_argument('deps',type=Path)
    p.add_argument('--partial',action='store_true')
    a=p.parse_args()
    build(a.assets,a.deps,a.partial)
