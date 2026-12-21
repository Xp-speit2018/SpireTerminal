"""Lightweight Windows Terminal client. The game and model live in mobile.py serve."""
import os,sys,json,time,subprocess
from pathlib import Path
from multiprocessing.connection import Client
if __name__=='__main__':
    sys.modules['spire_client']=sys.modules[__name__]
    # Match Spire.cmd before Textual reads terminal capabilities.
    os.environ.pop('NO_COLOR',None)
    os.environ.update(TERM='xterm-256color',COLORTERM='truecolor',TEXTUAL_COLOR_SYSTEM='truecolor')
    try:
        import language,game_cache
        game_cache.descriptions(language.LANG)
    except (OSError,RuntimeError,ValueError,subprocess.SubprocessError) as error:
        print('无法读取本机游戏资源。请检查 Steam 游戏版本 v0.115.0 和 STS2_RUNTIME。')
        print('Cannot load local game resources. Check Steam installation and STS2_RUNTIME.',error)
        if sys.stdin.isatty():input('Enter')
        sys.exit(1)
from tower_ui import Tower

from portable import ROOT as root,RESOURCES
import profiles,language,threading,portable

def request(args):
    return request_at(profiles.key(),args)

def stream(args,callback):
    return request_at(profiles.key(),args,callback)
request.stream=stream

ACT_NAMES={'OVERGROWTH':'密林','UNDERDOCKS':'暗港','HIVE':'巢穴','GLORY':'荣耀','FACTORY':'工厂'}
ACT_NAMES={k:language.title('acts',k,v) for k,v in ACT_NAMES.items()}
def map_titles(raw,slot):
    body,sep,meta=raw.partition('\n@view ')
    if not sep or '"act_index"' not in meta or '"act_names"' in meta:return raw
    try:
        view=json.loads(meta)
        save=json.loads((root/'terminal-saves'/slot/'room.save').read_text('utf8'))
        view['act_names']=[ACT_NAMES.get(a['id'].split('.')[-1],'') for a in save['acts']]
        return body+sep+json.dumps(view,ensure_ascii=False)
    except (OSError,ValueError,KeyError,TypeError):return raw

checked=set()
check_lock=threading.RLock()
def request_at(n,args,callback=None):
    if args==['detach']:
        portable.detach(profiles.stem(n))
        checked.discard(n)
        return 'OK'
    if args==['stop']:checked.discard(n)
    elif __name__=='__main__':portable.attach(profiles.stem(n))
    if n not in checked and args not in (['language'],['stop']):
        with check_lock:
            if n not in checked:
                if request_at(n,['language'])!=language.LANG:
                    request_at(n,['stop'])
                    time.sleep(.2)
                checked.add(n)
    slot=profiles.stem(n)
    pipe=r'\\.\pipe\py_'+portable.PIPE+os.environ['USERNAME']+slot
    for i in range(100):
        try:
            connection=Client(pipe,family='AF_PIPE')
            break
        except FileNotFoundError:
            if args==["stop"]:return "OK"
            if not i:
                with (root/(slot+'.log')).open('a') as log:
                    subprocess.Popen(portable.command('mobile')+['serve'],
                        cwd=root,stdin=subprocess.DEVNULL,stdout=log,stderr=log,
                        env=dict(os.environ,SPIRE_CHILD='1',SPIRE_PROFILE=n,SPIRE_MANAGED='1' if __name__=='__main__' else '0'),creationflags=0x08000000)
            time.sleep(.1)
    else:raise TimeoutError('后台连接超时')
    with connection:
        connection.send_bytes(json.dumps(args if args==['stop'] else ['ui']+args+(['@stream'] if callback else [])).encode())
        while True:
            raw=connection.recv_bytes().decode()
            if not callback or not raw.startswith('@progress '):return map_titles(raw,slot)
            callback(raw[len('@progress '):])

class History:
    proc=None
    def select(self,n):
        if self.proc:self.proc.stdin.close()
        self.proc=None
        os.environ['SPIRE_PROFILE']=n
    def __call__(self):
        if self.proc is None or self.proc.poll() is not None:
            self.proc=subprocess.Popen(portable.command('journal'),cwd=root,
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                text=True,encoding='utf8',creationflags=0x08000000)
        proc=self.proc
        print('sync',file=proc.stdin,flush=True)
        result=json.loads(proc.stdout.readline())
        if isinstance(result,str):raise ValueError(result)
        return result

if __name__=='__main__':
    portable.isolate_cpu(frontend=True)
    if '--current' not in sys.argv:profiles.first_launch()
    history=History()
    try:result=Tower(request,history,landing='--current' not in sys.argv).run()
    finally:
        if history.proc:history.proc.stdin.close()
        for slot in list(portable._leases):portable.detach(slot)
    if isinstance(result,tuple) and result[0]=='language':
        _,landing,n=result
        os.environ['SPIRE_PROFILE']=n
        sys.exit(subprocess.call(portable.command('spire_client')+([] if landing else ['--current'])))
