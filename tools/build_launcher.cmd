@echo off
setlocal
cd /d "%~dp0.."
if not exist build mkdir build
where cl >nul 2>&1
if not errorlevel 1 goto compile
"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath >build\vs.txt
set /p VSROOT=<build\vs.txt
call "%VSROOT%\VC\Auxiliary\Build\vcvars64.bat"
:compile
cl /nologo /std:c++17 /EHsc /O2 /MT /Fo:build\launcher.obj /Fe:build\SpireTerminal.exe tools\launcher.cpp /link /machine:x64
