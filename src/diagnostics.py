"""Allowlisted local diagnostics. Never copy log text, paths or save data."""
import json, platform, re, time, zipfile
import portable as p

def collect():
    report=dict(version=(p.ROOT/'VERSION').read_text().strip(),game=p.game_version(),
                windows=platform.version(),python=platform.python_version())
    spec=p.plugin()
    folder=p.ROOT/'SpireNet'
    if spec and spec[0]:
        report['plugin']='legacy'
    elif spec or folder.exists():
        try:p.verify_plugin(spec[1] if spec else folder)
        except ValueError:report['plugin']='damaged'
        else:report['plugin']='verified'
    else:report['plugin']='absent'
    report['missing']=[name for name in ('host/GameRuntime.exe','host/SpireHost.dll','solver/CombatSolver.dll','app.zip')
                       if not (p.RESOURCES/name).is_file()]
    errors={k:0 for k in ('Traceback','ValueError','RuntimeError','TimeoutError','FileNotFoundError','PermissionError','AssertionError')}
    for path in p.ROOT.glob('phone115*.log'):
        try:
            with path.open('rb') as f:
                f.seek(max(0,path.stat().st_size-262144))
                tail=f.read()
            for key in errors:errors[key]+=tail.count(key.encode())
        except OSError:continue
    report['recent_error_counts']=errors
    return report

if __name__=='__main__':
    path=p.ROOT/('Diagnostics-'+str(time.time_ns())+'.zip')
    with zipfile.ZipFile(path,'x') as z:
        z.writestr('report.json',json.dumps(collect(),indent=2))
    print('本地诊断文件已生成 / Local report:',path.name)
