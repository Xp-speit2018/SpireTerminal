"""Build the portable Windows x64 distribution with the bundled interpreter."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
root=Path(__file__).resolve().parents[1]
dest=root/'dist/SpireTerminal-win-x64.zip'
dest.parent.mkdir(exist_ok=True)
scripts='game_cache diagnostics cpu_bridge smoke chart115 console_play console_ui crystal_sl eventpaths face_text itemtips journal language mobile panel_actions portable profiles route_lines solver_options solver_panel spire_client start_menu terminal tower_ui'
import importlib.util,marshal,subprocess,sys
if sys.version_info[:2]!=(3,11):raise SystemExit('Use runtime/python.exe')
subprocess.run([str(root/'tools/build_launcher.cmd')],cwd=root,check=True)
build=root/'build'
def bytecode(src,name):
    code=compile(src.read_bytes(),name,'exec')
    return importlib.util.MAGIC_NUMBER+bytes(12)+marshal.dumps(code)
with ZipFile(build/'app.zip','w') as app:
    for module in scripts.split():
        name=module+'.py'
        app.writestr(name+'c',bytecode(root/'src'/name,name))
    for src in sorted((root/'tui_lib').rglob('*')):
        rel=src.relative_to(root/'tui_lib')
        if not src.is_file() or {'bin','__pycache__'}.intersection(rel.parts):continue
        name=rel.as_posix()
        if src.suffix=='.py':app.writestr(name+'c',bytecode(src,name))
        elif src.suffix not in ('.pyi','.pyc'):app.write(src,name)
# The optional plugin owns its interpreter and may use a different bytecode version.
with ZipFile(build/'advisor.pyz','w',ZIP_DEFLATED) as bridge:
    bridge.write(root/'src/advisor_bridge.py','__main__.py')
with ZipFile(dest,'w',ZIP_DEFLATED,compresslevel=9) as z:
    z.writestr('Diagnostics.cmd','@echo off'+chr(13)+chr(10)+'"%~dp0SpireTerminal.exe" --diagnostics'+chr(13)+chr(10)+'pause'+chr(13)+chr(10))
    z.write(build/'SpireTerminal.exe' ,'SpireTerminal.exe')
    for name in ('VERSION','docs/assets/queen-eng.gif','docs/assets/queen-zhs.gif',
                 'docs/assets/controls-eng.gif','docs/assets/controls-zhs.gif'):
        z.write(root/name,name)
    for name in ('README.md','README.en.md'):
        text=(root/name).read_text('utf8').replace('](solver/','](_internal/solver/')
        text=text.replace('](docs/DEVELOPMENT.md)','](https://github.com/Xp-speit2018/SpireTerminal/blob/main/docs/DEVELOPMENT.md)')
        z.writestr(name,text)
    for name in ('app.zip','advisor.pyz'):z.write(build/name,'_internal/'+name)
    for name in ('epochs-115.json','mode_rules.json'):z.write(root/'data'/name,'_internal/'+name)
    z.writestr('_internal/python311._pth','python311.zip\n.\napp.zip\n')
    for src in sorted((root/'runtime').iterdir()):
        if src.suffix in ('.dll','.pyd','.zip','.txt'):z.write(src,'_internal/'+src.name)
    for f in (root/'notices').iterdir():
        if f.is_file():z.write(f,'notices/'+f.name)
    for name in '''locales/eng/ui.json
locales/zht/ui.json
host/export115/catalog.json
host/export115/vocab.json
host/files.txt
host/Foreseer.dll
host/fresh.json
host/GameRuntime.exe
host/SpireHost.Core.dll
host/SpireHost.dll
host/SpireHost.Driver.Combat.dll
host/SpireHost.Driver.dll
host/SpireHost.Driver.Events.dll
host/SpireHost.Driver.Rooms.dll
host/SpireHost.Fidelity.dll
host/SpireHost.Obs.dll
host/SpireHost.Replay.dll
host/SpireHost.Search.dll
host/vocab/catalog.json
host/vocab/vocab.json
solver/CombatSolver.dll
solver/compat/0.114.0/STS2-RitsuLib.dll
solver/compat/0.114.0/STS2-RitsuLib.Runtime.dll
solver/LICENSE
solver/shared/STS2-RitsuLib.Settings.dll
solver/shared/STS2-RitsuLib.Shared.dll
solver/shared/STS2-RitsuLib.Ui.dll
solver/THIRD_PARTY_NOTICES.md'''.splitlines():
        z.write(root/name,'_internal/'+name)
print(dest,dest.stat().st_size)
