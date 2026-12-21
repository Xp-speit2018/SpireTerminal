import os,sys,json,subprocess,re,winreg,hashlib
from pathlib import Path
from functools import lru_cache
PACKAGED=Path(sys.executable).name.lower()=='spireterminal.exe'
SOURCE=Path(__file__).resolve().parent
ROOT=Path(sys.executable).resolve().parent if PACKAGED else SOURCE.parent
DATA=ROOT/'_internal' if PACKAGED else ROOT/'data'
RESOURCES=ROOT/'_internal' if PACKAGED else ROOT

def cpu_split(allowed):
    # Use actual allowed bits, including sparse launch masks.
    ui=allowed & -allowed
    return ui,allowed ^ ui

def isolate_cpu(*,frontend):
    """Pin only the event loop thread. Children inherit the process mask,
    so the server can partition the same CPUs before creating any workers.
    """
    import ctypes as c
    api=c.WinDLL('kernel32',use_last_error=True)
    proc=c.c_void_p(-1)
    allowed,system=c.c_size_t(),c.c_size_t()
    if not api.GetProcessAffinityMask(proc,c.byref(allowed),c.byref(system)):
        return
    ui,workers=cpu_split(allowed.value)
    if not workers:return
    if frontend:
        pin=api.SetThreadAffinityMask
        pin.restype=c.c_size_t
        ok=pin(c.c_void_p(-2),c.c_size_t(ui))
    else:
        ok=api.SetProcessAffinityMask(proc,c.c_size_t(workers))
    if not ok:
        print('CPU affinity unavailable:',c.WinError(c.get_last_error()),file=sys.stderr)
        return
    return ui if frontend else workers

def command(module):
    if PACKAGED:return [sys.executable]+{'mobile':['--backend'],'journal':['--journal'],'spire_client':[]}[module]
    return [sys.executable,'-X','utf8',str(SOURCE/(module+'.py'))]
PIPE='SpireTerminal_'+hashlib.sha256(str(ROOT).lower().encode()).hexdigest()[:12]+'_'
@lru_cache
def runtime():
    paths=[]
    if os.getenv('STS2_RUNTIME'):paths.append(Path(os.environ['STS2_RUNTIME']))
    try:
        steam=Path(winreg.QueryValueEx(winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam'),'SteamPath')[0])
        libraries=[steam]
        vdf=steam/'steamapps/libraryfolders.vdf'
        if vdf.exists():libraries.extend(Path(p.replace('\\\\','\\')) for p in re.findall(r'"path"\s*"([^"]+)"',vdf.read_text('utf8')))
        paths.extend(p/'steamapps/common/Slay the Spire 2/data_sts2_windows_x86_64' for p in libraries)
    except OSError:pass
    for p in paths:
        if (p/'sts2.dll').is_file() and (p/'coreclr.dll').is_file():return p.resolve()
    raise FileNotFoundError('未找到杀戮尖塔 2，请将 STS2_RUNTIME 指向 data_sts2_windows_x86_64')
def game_version():
    try:
        v=json.loads((runtime().parent/'release_info.json').read_bytes())['version']
        return v if isinstance(v,str) and re.fullmatch(r'v?[0-9.]{1,24}',v) else 'unknown'
    except (OSError,ValueError,TypeError,KeyError):return 'unknown'

def compatibility():
    try:runtime()
    except OSError:return '未找到游戏，请检查 Steam 安装或 STS2_RUNTIME'
    v=game_version()
    if v.lstrip('v')!='0.115.0':return f'游戏版本 {v}，已验证版本为 v0.115.0'
    return ''

def verify_plugin(folder):
    try:
        info=json.loads((folder/'manifest.json').read_bytes())
        hashes=info['sha256']
        if info['version']!=1 or not info['models']:raise ValueError
        required={'encoder.py','g32.py','cpu_model.py','spire_cpu/ux_guard.py'}
        for hero,name in info['models'].items():
            if hero not in ('IRONCLAD','SILENT','DEFECT','NECROBINDER','REGENT','FOOL') or name!=hero+'.g32':raise ValueError
            required.update([name,f'spire_cpu/{hero}/vocab.json',f'spire_cpu/{hero}/config.json',f'spire_cpu/{hero}/curses.json'])
        if not required.issubset(hashes):raise ValueError
        for name,digest in hashes.items():
            path=(folder/name).resolve()
            if not path.is_relative_to(folder.resolve()) or ':' in name:raise ValueError
            with path.open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest()!=digest:raise ValueError
    except (OSError,ValueError,TypeError,KeyError,AttributeError) as exc:
        raise ValueError('SpireNet 插件不完整或损坏，请重新解压匹配的插件包') from exc

def plugin():
    folder=Path(os.getenv('SPIRENET_DIR',ROOT/'SpireNet')).resolve()
    if (folder/'manifest.json').is_file():
        try:
            info=json.loads((folder/'manifest.json').read_bytes())
            if info['version']==1 and info['models'] and all((folder/name).is_file() for name in info['models'].values()):
                return None,folder
        except (ValueError,OSError,KeyError,TypeError,AttributeError):pass
        return None
    try:
        exe=Path(os.getenv('SPIRENET_PYTHON',Path.home()/'.spireadvisor/venv/Scripts/python.exe'))
        path=Path(os.environ['SPIRENET_DIR']) if 'SPIRENET_DIR' in os.environ else runtime().parent/'mods/SpireAdvisor'
        if exe.is_file() and (path/'server/infer.py').is_file() and any((path/'models').glob('*.pt')):return exe,path
    except OSError:pass
    return None
class Advisor:
    def __init__(self,hero):
        exe,path=plugin()
        self.cpu=exe is None
        if self.cpu:verify_plugin(path)
        bridge=RESOURCES/'advisor.pyz' if PACKAGED else SOURCE/'advisor_bridge.py'
        args=[exe,'-X','utf8','-B',bridge] if exe else ([sys.executable,'--cpu-advisor'] if PACKAGED else [sys.executable,'-I','-B','-X','utf8',SOURCE/'cpu_bridge.py'])
        self.p=subprocess.Popen([*args,path,hero],stdin=-1,stdout=-1,text=True,encoding='utf8',creationflags=subprocess.CREATE_NO_WINDOW)
    def call(self,**data):
        print(json.dumps(data),file=self.p.stdin,flush=True)
        reply=self.p.stdout.readline()
        if not reply:raise RuntimeError('SpireNet 插件已退出')
        result=json.loads(reply)
        if result.get('error'):raise RuntimeError(result['error'])
        return result
    def infer(self,**data):
        import base64
        return self.call(**dict(data,frame_bytes=base64.b64encode(data['frame_bytes']).decode()))
    def reset_game(self,key):return self.call(reset=key)
    def close(self):
        if hasattr(self,'p') and self.p.poll() is None:self.p.terminate()
    __del__=close

@lru_cache
def game_dir():
    import shutil,uuid
    source=runtime()
    from game_cache import resources,BUNDLE
    meta=resources()
    folder=meta/'game'
    folder.mkdir(parents=True,exist_ok=True)
    for src in [*(source/n for n in (RESOURCES/'host/files.txt').read_text().splitlines()),meta/BUNDLE,meta/'release_info.json']:
        dest=folder/src.name
        if dest.exists() and (dest.samefile(src) or (dest.stat().st_size,dest.stat().st_mtime_ns)==(src.stat().st_size,src.stat().st_mtime_ns)):continue
        tmp=folder/uuid.uuid4().hex
        try:
            if src.parent==source:
                try:os.link(src,tmp)
                except OSError:shutil.copy2(src,tmp)
            else:shutil.copy2(src,tmp)
            os.replace(tmp,dest)
        finally:tmp.unlink(missing_ok=True)
    return folder

# Each terminal holds a handle while attached. Windows closes it on crashes too.
import ctypes
from ctypes import wintypes
_kernel=ctypes.WinDLL('kernel32',use_last_error=True)
_kernel.CreateEventW.argtypes=[ctypes.c_void_p,wintypes.BOOL,wintypes.BOOL,wintypes.LPCWSTR]
_kernel.CreateEventW.restype=wintypes.HANDLE
_kernel.OpenEventW.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.LPCWSTR]
_kernel.OpenEventW.restype=wintypes.HANDLE
_kernel.CloseHandle.argtypes=[wintypes.HANDLE]
_leases={}

def attach(slot):
    if slot in _leases:return
    handle=_kernel.CreateEventW(None,True,False,PIPE+slot)
    if not handle:raise ctypes.WinError(ctypes.get_last_error())
    if _leases.setdefault(slot,handle)!=handle:_kernel.CloseHandle(handle)

def detach(slot):
    handle=_leases.pop(slot,None)
    if handle:_kernel.CloseHandle(handle)

def attached(slot):
    handle=_kernel.OpenEventW(0x100000,False,PIPE+slot)
    if not handle:return ctypes.get_last_error()!=2
    _kernel.CloseHandle(handle)
    return True
