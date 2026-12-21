param($h)
$ErrorActionPreference='Stop'
$sdk="$h/../sdk"
$files=Get-ChildItem "$h/SpireHost.Obs" -Recurse -Filter *.cs | Where-Object Name -ne ObsRuntime.cs
$source=Get-Content "$h/SpireHost.Obs/ObsRuntime.cs" -Raw
if (!$source.Contains('0x94BE17D6')) {throw 'Unexpected upstream catalog version'}
# Same observation vocabulary, catalog without localized text fields.
$source.Replace('0x94BE17D6','0xE453CA52') | Set-Content -Encoding utf8 build/ObsRuntime.cs
$refs=Get-ChildItem "$sdk/packs/Microsoft.NETCore.App.Ref/*/ref/net9.0/*.dll","host/SpireHost.Core.dll","host/SpireHost.Driver*.dll","$h/publicized/sts2.dll","$h/game/GodotSharp.dll","$h/game/0Harmony.dll" |ForEach-Object {"-r:$($_.FullName)"}
($refs + $files.FullName | ForEach-Object {'"'+$_+'"'}) | Set-Content build/obs.rsp -Encoding utf8
'[assembly: System.Reflection.AssemblyVersion("1.0.0.0")]' | Set-Content build/ObsVersion.cs
& "$sdk/dotnet.exe" "$sdk/sdk/9.0.321/Roslyn/bincore/csc.dll" -nologo -target:library -langversion:latest -nullable:enable -unsafe -optimize -out:build/SpireHost.Obs.dll '@build/obs.rsp' build/ObsRuntime.cs build/ObsVersion.cs "$h/shared/IgnoresAccessChecksTo.cs"
if ($LASTEXITCODE) {throw 'Obs compile failed'}
Copy-Item build/SpireHost.Obs.dll host/SpireHost.Obs.dll -Force
