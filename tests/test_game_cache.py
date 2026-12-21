"""Synthetic pack and cache tests. No Steam install, assets or network."""
import hashlib,struct,tempfile
from pathlib import Path
import game_cache as g
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    pack=root/'example.pck'
    data=b'{"key":"sample"}'
    index=g.HEADER.size+len(data)
    header=g.HEADER.pack(b'GDPC',3,4,5,1,2,g.HEADER.size,index)
    records=[]
    for lang in g.LANGS:
        for group in ('cards','epochs'):
            name=f'localization/{lang}/{group}.json'.encode()
            records.append(struct.pack('<I',len(name))+name+g.ENTRY.pack(0,len(data),hashlib.md5(data).digest(),0))
    pack.write_bytes(header+data+struct.pack('<I',len(records))+b''.join(records))
    assert g.extract(pack)['eng']['cards']=={'key':'sample'}
    with pack.open('r+b') as f:
        f.seek(g.HEADER.size)
        f.write(b'!')
    try:g.extract(pack)
    except ValueError:pass
    else:raise AssertionError('corrupt content accepted')
    calls=[]
    def make():
        calls.append(1)
        return {'sample':data}
    for _ in range(2):g.cached(root,['sample'],make)
    assert len(calls)==1
    (root/'sample').write_bytes(b'corrupt')
    g.cached(root,['sample'],make)
    assert len(calls)==2 and (root/'sample').read_bytes()==data
print('Local resource cache OK')
