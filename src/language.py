"""Game tables and terminal-only strings. Never translate wire commands or save keys."""
import json,os,re
from pathlib import Path
from portable import ROOT,RESOURCES
PREF=ROOT/'terminal-saves'/'language.txt'
LANGS={'zhs':'简体中文','zht':'繁體中文','eng':'English'}
def selected():
    key=os.getenv('SPIRE_LANG') or (PREF.read_text().strip() if PREF.exists() else 'zhs')
    return key if key in LANGS else 'zhs'
def save_language(key):
    if key not in LANGS:raise ValueError(key)
    PREF.parent.mkdir(exist_ok=True)
    temp=PREF.with_suffix('.tmp')
    temp.write_text(key)
    temp.replace(PREF)
LANG=selected()
DIR=RESOURCES/'locales'/LANG
from game_cache import resources
GAME=resources()/(LANG+'.json')
tables=json.loads(GAME.read_text('utf8'))
WAX_PREFIX=tables['relics']['TOY_BOX.waxRelicPrefix'].replace('{Title}','')
MELTED={'zhs':'已融化','zht':'已融化','eng':'Melted'}[LANG]
def wax_name(name):
    return WAX_PREFIX+name

def title(group,key,default=None):
    table=tables[group]
    return table.get(key+'.title') or table.get(key+'.name') or default or key
def boss_name(d,key):
    base=key.removesuffix('_BOSS')
    live=(d.get('monster_titles') or {}).get(base)
    if live and live!=base and '{' not in live:return live
    return title('encounters',key,title('monsters',base))
strings=json.loads((DIR/'ui.json').read_text('utf8')) if LANG!='zhs' else {}
if LANG!='zhs':
    zh=json.loads((resources()/'zhs.json').read_bytes())
    pairs={value:tables[g][k] for g,group in zh.items() for k,value in group.items() if k in tables[g] and value}
    strings={**pairs,**strings}
    del pairs,zh
def ui(s):
    if LANG=='zhs' or not s:return s
    if s in strings:return strings[s]
    if LANG=='eng':
        s=re.sub(r'第(\d+)层',r'Floor \1',s)
        s=re.sub(r'第(\d+)幕',r'Act \1',s)
        s=re.sub(r'(\d+)幕(\d+)层',r'Act \1, Floor \2',s)
        s=re.sub(r'第\s*(\d+)\s*回合',r'Turn \1',s)
        s=s.replace('（',' (').replace('）',')').replace('？','?').replace('，',', ').replace('。','.')
    return re.sub(r'[\u3400-\u9fff]+',lambda m:strings.get(m[0],m[0]),s)
