"""Isolated terminal profiles. Source snapshots are never written by play."""
import json,os,hashlib
from pathlib import Path

from language import title,tables,LANG,ui
from portable import ROOT,RESOURCES,DATA
BASE=ROOT/'terminal-saves'
EPOCHS=json.loads((DATA/'epochs-115.json').read_text('utf8'))
HEROES=dict(zip('IRONCLAD SILENT REGENT NECROBINDER DEFECT FOOL'.split(),'铁甲战士 静默猎手 储君 亡灵契约师 故障机器人 愚者'.split()))
HEROES={k:title('characters',k,v) for k,v in HEROES.items()}
import re
for row in EPOCHS:
    row['title']=title('epochs',row['id'])
    names=[title(row['kind'].lower(),k) for k in row['items']]
    for field,key in [('need','unlockInfo'),('effect','unlockText')]:
        val=tables['epochs'].get(row['id']+'.'+key,'')
        val=re.sub(r'\{IsRevealed:([^|]*)\|([^}]*)\}',r'\2',val)
        for i,name in enumerate(names,1):
            val=val.replace('{Potion'+str(i)+'}',name).replace('{Event}',name)
        if field=='effect' and names and not val:
            val=ui({'Cards':'卡牌','Potions':'药水','Relics':'遗物','Events':'事件'}[row['kind']])+'  '+(', ' if LANG=='eng' else '、').join(names)
        row[field]=re.sub(r'\[/?\w+\]','',val)
import uuid,unicodedata
BASE.mkdir(exist_ok=True)
DEFAULTS={'1':'一号位','3':'三号位','0':'终端自由档'}
LABELS={}
DELETED={}

IMPORTED=set()
PROGRESSIVE=set()
def imported(n):return n in IMPORTED

def reload_slots():
    active,deleted={},{}
    PROGRESSIVE.clear()
    copies={'1','3'}
    for n,name in DEFAULTS.items():
        if n not in copies or (BASE/('profile'+n)/'progress.save').is_file():
            active[n]=name
    registry=BASE/'slots.json'
    if registry.exists():
        import re
        for n,row in json.loads(registry.read_text('utf8')).items():
            if n not in active and not re.fullmatch('u[0-9a-f]{12}',n):continue
            if row.get('progressive'):PROGRESSIVE.add(n)
            if row.get('imported'):copies.add(n)
            active.pop(n,None)
            (deleted if row['deleted'] else active)[n]=row['name']
    if not active:
        active['0']=deleted.pop('0',DEFAULTS['0'])
    IMPORTED.clear();IMPORTED.update(copies)
    LABELS.clear();LABELS.update(active)
    DELETED.clear();DELETED.update(deleted)

def update_slot(action,n=None,name='',snapshot=None):
    import msvcrt
    with (BASE/'slots.lock').open('a+b') as lock:
        msvcrt.locking(lock.fileno(),msvcrt.LK_LOCK,1)
        reload_slots()
        if action in ('create','rename'):
            name=unicodedata.normalize('NFC',name.strip())
            if not 1<=len(name)<=16 or not name.isprintable() or any(c in name for c in '[]'):
                raise ValueError('请输入有效名称')
            if any(v.casefold()==name.casefold() for k,v in LABELS.items() if k!=n):
                raise ValueError('名称已存在')
        if action=='create':
            n='u'+uuid.uuid4().hex[:12]
            import secrets,string
            data=json.loads((RESOURCES/'host/fresh.json').read_text('utf8'))
            data.update(unique_id=''.join(secrets.choice(string.ascii_uppercase) for _ in range(7)),enable_ftues=False)
            dest=BASE/('profile'+n)
            dest.mkdir()
            (dest/'progress.save').write_text(json.dumps(data),'utf8')
        elif action=='import' or (action=='restore' and n in DELETED):
            if action=='import':
                n='u'+uuid.uuid4().hex[:12]
                name=snapshot[0]
            else:name=DELETED[n]
            original=name
            used={v.casefold() for v in LABELS.values()}
            i=2
            while name.casefold() in used:
                suffix=f' ({i})'
                name=original[:16-len(suffix)]+suffix
                i+=1
        elif action=='delete' and n in LABELS:
            if len(LABELS)==1:raise ValueError('至少保留一个存档位')
            name=LABELS[n]
        elif action!='rename' or n not in LABELS:
            raise ValueError('存档位已变化')
        rows={k:dict(name=v,deleted=k in DELETED,progressive=k in PROGRESSIVE,imported=imported(k)) for k,v in {**LABELS,**DELETED}.items()}
        rows[n]=dict(name=name,deleted=action=='delete',progressive=action=='create' or n in PROGRESSIVE,imported=action=='import' or imported(n))
        if action=='import':
            dest=BASE/('profile'+n)
            dest.mkdir()
            for filename,raw in snapshot[1].items():
                if filename not in ('progress.save','current_run.save'):raise ValueError('存档不可用')
                (dest/filename).write_bytes(raw)
        tmp=BASE/'slots.tmp'
        tmp.write_text(json.dumps(rows,ensure_ascii=False),'utf8')
        tmp.replace(BASE/'slots.json')
        reload_slots()
        return n

reload_slots()

def first_launch():
    if os.getenv('SPIRE_TEST') or os.getenv('SPIRE_PROFILE'):return
    if (BASE/'slots.json').exists() or (BASE/'selected-profile.txt').exists():return
    if any(ROOT.glob('phone115*.json')) or len(LABELS)!=1:return
    try:remember(update_slot('create',name={'eng':'Player 1','zht':'一號位'}.get(LANG,'一号位')))
    except ValueError:
        reload_slots()
        if not PROGRESSIVE:raise

def key():
    n=os.getenv('SPIRE_PROFILE') or last()
    if n not in LABELS:raise ValueError('非法存档位')
    return n

def stem(n):
    if n not in LABELS:raise ValueError('非法存档位')
    return ('test115' if os.getenv('SPIRE_TEST') else 'phone115')+('-p'+n if n!='0' else '')

def tracks(n):
    return imported(n) or n in PROGRESSIVE

def folder(n):
    if not tracks(n):raise ValueError('未导入的档位')
    return BASE/('profile'+n)

def path(n):return ROOT/(stem(n)+'.json')

def progress(n):
    if not tracks(n):return {r['id'] for r in EPOCHS},dict.fromkeys(HEROES,10)
    data=json.loads((folder(n)/'progress.save').read_text('utf-8-sig'))
    return decode_progress(data)

def decode_progress(data):
    ids={x['id'] for x in data['epochs'] if x['state']=='revealed'}
    levels={x['id'].split('.')[-1]:x.get('max_ascension',0) for x in data['character_stats']}
    return ids,{h:min(10,levels.get(h,0)) for h in HEROES if h=='IRONCLAD' or h+'1_EPOCH' in ids}

def initialize(n):
    if not imported(n) or path(n).exists() or os.getenv('SPIRE_TEST'):return
    source=folder(n)/'current_run.save'
    if not source.exists():return
    r=json.loads(source.read_text('utf-8-sig'))
    state=decode_run(r,n)
    try:
        with path(n).open('x',encoding='utf8') as f:json.dump(state,f)
    except FileExistsError:pass

def decode_run(r,n):
    pl=r['players'][0]
    floor=sum(map(len,r.get('map_point_history') or [r['visited_map_coords']]))
    state=dict(hero=pl['character_id'].split('.')[-1],seed=r['rng']['seed'],level=r['ascension'],
               profile=n,mode="dread" if r.get("game_mode")=="dread" else "standard",imported=True,moves=[],auto=True,
               summary=f"{r['current_act_index']+1}幕{floor}层 · HP {pl['current_hp']}/{pl['max_hp']} · 金币 {pl['gold']}")
    if len(r['players'])!=1 or state['hero'] not in HEROES:raise ValueError('不支持的对局')
    return state

def native_slots():
    base=os.environ.get('APPDATA')
    if not base:return
    steam=Path(base)/'SlayTheSpire2'/'steam'
    if not steam.is_dir():return
    accounts=sorted(d for d in steam.iterdir() if d.name.isdecimal() and d.is_dir())
    for account in accounts:
        for i in range(1,4):
            src=account/f'profile{i}'/'saves'
            name=ui('原版存档')+' '+str(i)
            label=name+(' · '+account.name if len(accounts)>1 else '')
            try:
                if not (src/'progress.save').is_file():
                    yield label,ui('空槽'),None
                    continue
                files={f:(src/f).read_bytes() for f in ('progress.save','current_run.save') if (src/f).is_file()}
                data=json.loads(files['progress.save'])
                ids,_=decode_progress(data)
                state=decode_run(json.loads(files['current_run.save']),None) if 'current_run.save' in files else {}
                if state:state['dread_counts']=read_streaks(data['character_stats'])
                info=f'{len(ids)}/{len(EPOCHS)}  ·  '+ui(describe(state))
                yield label,info,(name,files)
            except (OSError,ValueError,KeyError,IndexError,TypeError,AttributeError):
                yield label,ui('存档不可用'),None

def stage_progress(n,state,result):
    if not tracks(n) or state.get('ended') or state.get('seeded') or state.get('mode')=='custom':return
    data=result.get('profile_progress')
    if not data:raise ValueError('无法读取结算进度')
    old,levels=progress(n)
    ids,after=decode_progress(data)
    if not old<=ids:raise ValueError('时间线进度不一致')
    state['progress_after']=data
    state['unlocks']=[r['id'] for r in EPOCHS if r['id'] in ids-old]
    state['ascensions']={h:a for h,a in after.items() if a>levels.get(h,0)}

def sync_progress(n,state):
    # The ended run is the commit record. Reapply after interrupted writes.
    if not state.get('ended') or not state.get('progress_after') or os.getenv('SPIRE_TEST'):return
    target=folder(n)/'progress.save'
    raw=json.dumps(state['progress_after']).encode()
    if target.read_bytes()!=raw:
        tmp=target.with_suffix('.'+uuid.uuid4().hex+'.tmp')
        tmp.write_bytes(raw)
        tmp.replace(target)

def inspect(n):
    initialize(n)
    if not path(n).exists():return {},'-'
    raw=path(n).read_bytes()
    data=json.loads(raw)
    sync_progress(n,data)
    return data,hashlib.sha256(raw).hexdigest()

def read_streaks(rows):
    return {r['id'].split('.')[-1]:r.get('current_singleplayer_dread_win_streak',0) for r in rows}

def streaks(state,n,abandon=False):
    counts=state.get('dread_counts')
    if counts is None:
        counts={}
        if imported(n):
            rows=json.loads((folder(n)/'progress.save').read_text('utf-8-sig'))['character_stats']
            counts=read_streaks(rows)
    counts=counts.copy()
    if abandon and state.get('mode')=='dread' and not state.get('ended'):
        counts[state['hero']]=0
    return counts

def chain(state):
    return '⛓ '+str(streaks(state,state.get('profile','0')).get(state['hero'],0))

def describe(state):
    if not state or state.get('ended'):return '暂无进行中的对局'
    rank=chain(state) if state.get("mode")=="dread" else "A"+str(state["level"])
    return MODES[state.get("mode","standard")]+"  ·  "+f"{HEROES.get(state['hero'],state['hero'])}  {rank}  ·  "+state.get('summary',f"已进行 {len(state['moves'])} 步")

def last():
    pref=BASE/'selected-profile.txt'
    n=pref.read_text().strip() if pref.exists() else '0'
    return n if n in LABELS else next(iter(LABELS))

def remember(n):
    if n in LABELS and not os.getenv('SPIRE_TEST'):
        (BASE/'selected-profile.txt').write_text(n)

MODES={'standard':'普通模式','custom':'自定义模式','dread':'恐惧模式'}
RULES=json.loads((DATA/'mode_rules.json').read_text('utf8'))
MODS={}
for mod_id in RULES['ids']:
    if mod_id+'.title' not in tables['modifiers']:continue
    desc=tables['modifiers'].get(mod_id+'.description','')
    MODS[mod_id]=[title('modifiers',mod_id),re.sub(r'\[/?\w+\]','',desc)]
UNAVAILABLE={'DRAFT','CHARACTER_CARDS'}
def check_mode(mode,ids,level,mods):
    if mode not in MODES or (mods and mode!='custom'):raise ValueError('模式无效')
    if mode=='dread' and ('DREAD_EPOCH' not in ids or level!=10):raise ValueError('恐惧模式需要解锁并使用 A10')
    if mode=='custom' and 'CUSTOM_AND_SEEDS_EPOCH' not in ids:raise ValueError('尚未解锁自定义模式')
    if set(mods)-set(MODS) or set(mods)&UNAVAILABLE or len(set(mods))!=len(mods):raise ValueError('调整项不可用')
    if any(len(set(group)&set(mods))>1 for group in RULES['conflicts']):raise ValueError('调整项互斥')
