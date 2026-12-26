# Rebuilding the progress bridge

Use the v0.115 host115 source tree with its game references and the adjacent .NET 9 SDK. The distributed host DLL is prebuilt. From the repository root, with $h set to that tree, run in PowerShell

    New-Item -ItemType Directory -Force build/progress
    Copy-Item "$h/SpireHost/*.cs" build/progress
    Copy-Item progression/TerminalProgress.cs build/progress
    ./runtime/python.exe -I -B progression/adapt.py
    git apply --directory=build/progress patches/solver-health.patch patches/health-sources.patch
    git apply --directory=build/progress patches/native-deployment.patch
    & ./progression/compile.ps1 $h
    if ($LASTEXITCODE -eq 0) { Copy-Item build/progress/SpireHost.dll host/SpireHost.dll }

The --probe-saved --fresh-progress probe emits the engine default in host/fresh.json. The terminal replaces the profile ID and disables tutorials on creation. Run tests/test_progression.py with the bundled interpreter and an installed game to exercise six sequential runs and recovery.

Run ./progression/compile_obs.ps1 $h when rebuilding the observation adapter. It accepts the catalog with localized text fields removed while checking the game and vocabulary versions.
