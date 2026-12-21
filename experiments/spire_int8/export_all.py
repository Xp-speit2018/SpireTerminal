import sys,subprocess,shutil
from pathlib import Path
base=Path(__file__).resolve().parent
root=Path.cwd()
failed=[]
for hero in sys.argv[1:]:
    if hero=="--resume":continue
    wd=root/'build'/hero
    b=wd/'build'
    b.mkdir(parents=True,exist_ok=True)
    shutil.copy(root/'build'/f'{hero}.frame',b)
    for phase in [f'dynamic {hero}','fixgraph','patchdyn',('dquant 63' if hero=='FOOL' else 'dquant 127'),'checkdyn dq opt','dcompact',f'pack_g32 build/dcompact.onnx build/{hero}.g32']:
        if phase.startswith(("dynamic","fixgraph")) and "--resume" in sys.argv and (b/"dynrun.onnx").exists():continue
        name,*args=phase.split()
        print(hero,name,flush=True)
        with (wd/(name+'.log')).open('w') as log:
            p=subprocess.run([sys.executable,str(base/(name+'.py')),*args],cwd=wd,stdout=log,stderr=log)
        if p.returncode:
            failed.append((hero,name))
            break
    else:shutil.copy(b/f'{hero}.g32',root/'build')

if failed:raise SystemExit(str(failed))
