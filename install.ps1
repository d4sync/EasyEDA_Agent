# Installs the Python packages and copies the skill to the Claude Code skill folder. Run: powershell -ExecutionPolicy Bypass -File install.ps1
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) { Write-Host 'Python is missing. Install Python 3.10 or newer from https://www.python.org/downloads/ and run this again.'; exit 1 }
& python -c "import sys; sys.exit(sys.version_info < (3, 10))"
if ($LASTEXITCODE -ne 0) { Write-Host 'Python 3.10 or newer is needed.'; exit 1 }
& python -m pip install --disable-pip-version-check -r (Join-Path $here 'requirements.txt')
if ($LASTEXITCODE -ne 0) { Write-Host 'The Python packages could not be installed, see the message above.'; exit 1 }
$base = Join-Path $HOME '.claude'; $dst = Join-Path $base 'skills\easyeda-pcb'
if (Test-Path $dst) {
    $old = Join-Path $base ('skills-backup\easyeda-pcb-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
    New-Item -ItemType Directory -Force (Split-Path $old) | Out-Null
    Move-Item $dst $old
    Write-Host "The earlier version was kept in $old"
}
New-Item -ItemType Directory -Force (Split-Path $dst) | Out-Null
Copy-Item -Recurse (Join-Path $here 'skills\easyeda-pcb') $dst
Write-Host "Skill installed in $dst"
& python -X utf8 (Join-Path $dst 'scripts\doctor.py')
