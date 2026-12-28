$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
if (-not (Test-Path $python)) { throw 'Install requirements-build.txt into .venv first' }
& $python -m PyInstaller --onefile --console --icon LoginWatch.ico --name LoginWatch --distpath dist/v1.2.0 --noconfirm --log-level WARN --add-data 'web;web' --add-data 'samples/demo.csv;samples' --hidden-import win32evtlog --hidden-import win32gui --hidden-import win32con server.py
if ($LASTEXITCODE) { throw 'Build failed' }
