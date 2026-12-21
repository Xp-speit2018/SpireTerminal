"""Materialize only local game resources. No network or bundled game text."""
import hashlib,json,os,re,struct,subprocess,tempfile,time
from functools import lru_cache
from pathlib import Path
import portable

LANGS=('eng','zhs','zht')
HEADER=struct.Struct('<4s5I2Q')
ENTRY=struct.Struct('<QQ16sI')
BUNDLE='fair-localization-eng.json'

def encode(obj):
    return json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()

def extract(path):
    tables={lang:{} for lang in LANGS}
    size=path.stat().st_size
    with path.open('rb') as f:
        if size<HEADER.size:raise ValueError('Invalid pack')
        magic,fmt,_,_,_,flags,base,index=HEADER.unpack(f.read(HEADER.size))
        if (magic,fmt,flags)!=(b'GDPC',3,2) or index>=size:
            raise ValueError('Unsupported game pack')
        f.seek(index)
        def read(n):
            data=f.read(n)
            if len(data)!=n:raise ValueError('Truncated pack')
            return data
        def number():return struct.unpack('<I',read(4))[0]
        count=number()
        if count>1000000:raise ValueError('Invalid pack index')
        entries=[]
        for _ in range(count):
            length=number()
            if length>4096:raise ValueError('Invalid pack path')
            name=read(length).rstrip(b'\0')
            offset,n,digest,flags=ENTRY.unpack(read(ENTRY.size))
            match=re.fullmatch(rb'localization/(eng|zhs|zht)/([a-z0-9_]+)\.json',name)
            if not match:continue
            if flags or n>16777216 or base+offset+n>size:raise ValueError('Invalid localization entry')
            entries.append((base+offset,n,digest,*[s.decode() for s in match.groups()]))
        for pos,n,digest,lang,key in entries:
            f.seek(pos)
            data=f.read(n)
            if hashlib.md5(data,usedforsecurity=False).digest()!=digest:raise ValueError('Corrupt localization: '+key)
            table=json.loads(data)
            if key in tables[lang] or not isinstance(table,dict):raise ValueError(key)
            tables[lang][key]=table
    if not all('cards' in t and 'epochs' in t for t in tables.values()):raise ValueError('Missing localization tables')
    return tables

def cached(folder,names,generate):
    import msvcrt
    folder.mkdir(parents=True,exist_ok=True)
    manifest=folder/(names[0]+'.sha256')
    def ready():
        try:
            hashes=json.loads(manifest.read_bytes())
            return all(hashlib.sha256((folder/n).read_bytes()).hexdigest()==hashes[n] for n in names)
        except (OSError,ValueError,KeyError,TypeError):return False
    if ready():return
    with manifest.with_suffix('.lock').open('a+b') as lock:
        limit=time.monotonic()+180
        while True:
            try:
                msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
                break
            except OSError:
                if time.monotonic()>limit:raise
                time.sleep(.1)
        if ready():return
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            data=generate()
            for name in names:
                file=Path(tmp)/name
                file.write_bytes(data[name])
                file.replace(folder/name)
            check=Path(tmp)/'checks'
            check.write_bytes(encode({n:hashlib.sha256(data[n]).hexdigest() for n in names}))
            check.replace(manifest)

@lru_cache
def resources():
    install=portable.runtime().parent
    pck=install/'SlayTheSpire2.pck'
    release=(install/'release_info.json').read_bytes()
    info=json.loads(release)
    stat=pck.stat()
    token=hashlib.sha256(release+str((str(pck),stat.st_size,stat.st_mtime_ns,'v1')).encode()).hexdigest()[:20]
    root=Path(os.environ['LOCALAPPDATA'])/'SpireTerminal'/'resources'/token
    def generate():
        tables=extract(pck)
        bundle=encode(dict(commit=info['commit'],language='eng',tables=tables['eng']))
        if hashlib.sha256(bundle).hexdigest()!='06200e3a94994feae0fcf635876dd9eefe3e27168b183b176626769147d685a8':
            raise ValueError('Unsupported localization version. Expected Slay the Spire 2 v0.115.0')
        return {BUNDLE:bundle,'release_info.json':release,**{k+'.json':encode(t) for k,t in tables.items()}}
    cached(root,[BUNDLE,'release_info.json',*[k+'.json' for k in LANGS]],generate)
    return root

@lru_cache
def descriptions(lang):
    if lang not in LANGS:raise ValueError(lang)
    host=portable.RESOURCES/'host'
    root=resources()
    stamp=hashlib.sha256((host/'SpireHost.dll').read_bytes()+(host/'SpireHost.Obs.dll').read_bytes()).hexdigest()[:16]
    folder=root/lang/stamp
    def generate():
        if portable.PACKAGED and os.environ.get('SPIRE_CHILD')!='1':
            print('正在从本机生成物品说明…  Preparing local item descriptions…',flush=True)
        cmd=[host/'GameRuntime.exe',portable.runtime(),host/'SpireHost.dll','--probe-saved',
             '--game-dir',portable.game_dir(),'--vocab-dir',host/'vocab','--game-log','off']
        def run(*args):
            proc=subprocess.run(cmd+list(args),input=b'',capture_output=True,timeout=100,cwd=portable.ROOT,
                env=dict(os.environ,SPIRE_TERMINAL_LOC=str(root/(lang+'.json')),SPIRE_EXPORT_ORBS='1'))
            if proc.returncode:raise RuntimeError(proc.stderr.decode('utf8','replace')[-1000:])
            return [json.loads(x) for x in proc.stdout.splitlines() if x.startswith(b'{')]
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=3) as pool:
            items=pool.submit(run,'--audit-items')
            levels=pool.submit(run,'--audit-upgrades')
            state=run('--mobile','--character','DEFECT','--seed','CACHE','--ascension','0','--manual-map')[0]
            data=items.result()[0]
            data['orb_tips']={t['id']:t for orb in state['orb_views'] for t in orb['more'] if t.get('id')=='ORB.'+orb['id']}
            upgrades=levels.result()
            if not all(data[k] for k in ('cards','potions','relics','orb_tips')) or not upgrades:
                raise ValueError('Incomplete item descriptions')
            return {'items.jsonl':encode(data),'upgrades.jsonl':b'\n'.join(map(encode,upgrades))}
    cached(folder,['items.jsonl','upgrades.jsonl'],generate)
    return folder
