"""Windows integration test. Use an isolated copy, never a live slot."""
import sys,subprocess,time,tempfile,shutil
from pathlib import Path
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as folder:
        root=Path(folder)
        for name in ('src','data','locales','runtime','tui_lib','host','solver'):
            src=Path(__file__).resolve().parents[1]/name
            if src.is_dir():shutil.copytree(src,root/name)
            else:shutil.copy2(src,root/name)
        exe=root/'runtime/python.exe'
        def client():
            code="""import spire_client as c
c.__name__='__main__'
print(c.request(['preheat']),flush=True)
input()
c.request(['detach'])
"""
            proc=subprocess.Popen([exe,'-B','-X','utf8','-c',code],cwd=root,stdin=-1,stdout=-1,text=True)
            assert proc.stdout.readline().strip()=='OK'
            return proc
        def running():
            return subprocess.check_output(['powershell.exe','-NoProfile','-Command',
                "Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -like '"+str(root)+"\\*' } | Select-Object -ExpandProperty Name"],text=True)
        for crash in (False,True):
            a,b=client(),client()
            a.terminate();a.wait()
            time.sleep(2)
            assert 'GameRuntime.exe' in running()
            if crash:b.terminate()
            else:b.stdin.write('\n');b.stdin.flush()
            b.wait(timeout=10)
            for _ in range(12):
                time.sleep(1)
                if not running():break
            assert not running()
            print('cleanup OK', 'forced' if crash else 'normal')
