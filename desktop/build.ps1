param([string]$Compiler = "runtime\inno\ISCC.exe", [string]$Environment = "runtime\desktop-env")
$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\.."
function Run($command, [string[]]$arguments) {
    & $command @arguments
    if ($LASTEXITCODE -ne 0) { throw "$command failed: $LASTEXITCODE" }
}
if (!(Test-Path $Compiler)) { throw "Provide -Compiler pointing to Inno Setup 7 ISCC.exe" }
$python = Join-Path $Environment "Scripts\python.exe"
if (!(Test-Path $python)) { Run py @("-3.15","-m","venv",$Environment) }
Run $python @("-m","pip","install","--only-binary=:all:","-r","desktop\requirements.txt")
Run $python @("-m","pip","check")
Run $python @("-c","from desktop.window import Studio; import cv2, mediapipe, struct; assert struct.calcsize('P') == 8")
Run $python @("desktop\resources.py")
Run $python @("-m","unittest","desktop.checks")
Run $python @("-m","PyInstaller","--noconfirm","--clean","--distpath","runtime\desktop-dist","--workpath","runtime\desktop-build","desktop\ASCII-EYES.spec")
Run $python @("desktop\notices.py")
Run $python @("desktop\audit.py")
Run $Compiler @("/Qp","desktop\setup.iss")
$exe = "runtime\release\ASCII-EYES-Setup.exe"
$hash = (Get-FileHash $exe -Algorithm SHA256).Hash.ToLowerInvariant()
"$hash  ASCII-EYES-Setup.exe" | Set-Content "$exe.sha256" -Encoding ascii
Copy-Item desktop\RELEASE.md runtime\release\RELEASE.md -Force
Write-Host "$exe SHA-256: $hash"
