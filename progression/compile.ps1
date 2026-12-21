param($h)
$sdk="$h/../sdk"
$refs=Get-ChildItem "$sdk/packs/Microsoft.NETCore.App.Ref/*/ref/net9.0/*.dll","host/*.dll","$h/game/sts2.dll","$h/game/GodotSharp.dll","$h/game/0Harmony.dll" |Where-Object Name -ne 'SpireHost.dll'|ForEach-Object {"-r:$($_.FullName)"}
& "$sdk/dotnet.exe" "$sdk/sdk/9.0.321/Roslyn/bincore/csc.dll" -nologo -target:exe -langversion:latest -nullable:enable -unsafe -optimize -out:build/progress/SpireHost.dll @refs build/progress/*.cs
