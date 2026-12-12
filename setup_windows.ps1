# One-time setup on Windows. Double-click run_setup.cmd, or in PowerShell:
#   powershell -ExecutionPolicy Bypass -File .\setup_windows.ps1
# Creates .venv with Python 3.11+, installs requirements, fetches the reading
# packet, and runs the tests and the worked example. The recorded sessions ran in
# the Codex desktop app, which needs no setup here. Everything this prints is
# also written to setup_log.txt.

$ErrorActionPreference = "Continue"
$root = $PSScriptRoot
Set-Location $root
$log = Join-Path $root "setup_log.txt"
Set-Content -Path $log -Value "setup_windows.ps1 started $(Get-Date -Format o)" -Encoding UTF8

function Log([string]$m) { Write-Host $m; Add-Content -Path $log -Value $m -Encoding UTF8 }
function Run([string]$exe, [string[]]$argv) {
    Log ">> $exe $($argv -join ' ')"
    & $exe @argv 2>&1 | ForEach-Object { $s = "$_"; Write-Host $s; Add-Content -Path $log -Value $s -Encoding UTF8 }
    Log "   (exit code $LASTEXITCODE)"
    return $LASTEXITCODE
}
function PyVersion([string]$exe, [string[]]$pre) {
    try {
        $out = & $exe @pre -c "import sys;print(sys.version_info[0]*100+sys.version_info[1])" 2>$null
        if ($LASTEXITCODE -eq 0 -and $out) { return [int]("$out".Trim().Split()[-1]) }
    } catch {}
    return $null
}

# ---------------------------------------------------------------- 1. Python
Log "== 1. Python 3.11+ environment"
$venvPy = Join-Path $root ".venv\Scripts\python.exe"
$condaPy = Join-Path $root ".conda-env\python.exe"
$py = $null
if (Test-Path $venvPy) { $py = $venvPy; Log "existing .venv found" }
elseif (Test-Path $condaPy) { $py = $condaPy; Log "existing .conda-env found" }
else {
    $base = $null; $basePre = @()
    if (Get-Command py -ErrorAction SilentlyContinue) {
        foreach ($v in "3.12", "3.13", "3.11", "3.14") {
            $ver = PyVersion "py" @("-$v")
            if ($ver -and $ver -ge 311) { $base = "py"; $basePre = @("-$v"); Log "found py -$v (Python code $ver)"; break }
        }
    }
    if (-not $base) {
        $paths = @()
        foreach ($n in "python", "python3") {
            Get-Command $n -All -ErrorAction SilentlyContinue | ForEach-Object { $paths += $_.Source }
        }
        foreach ($d in "$env:USERPROFILE\anaconda3", "$env:LOCALAPPDATA\anaconda3", "C:\ProgramData\anaconda3",
                       "$env:USERPROFILE\miniconda3", "$env:LOCALAPPDATA\miniconda3", "C:\ProgramData\miniconda3",
                       "$env:LOCALAPPDATA\Programs\Python\Python312", "$env:LOCALAPPDATA\Programs\Python\Python313",
                       "$env:LOCALAPPDATA\Programs\Python\Python311") {
            if (Test-Path "$d\python.exe") { $paths += "$d\python.exe" }
        }
        foreach ($p in $paths) {
            if ($p -like "*WindowsApps*") { continue }   # Microsoft Store alias stub
            $ver = PyVersion $p @()
            if ($ver -and $ver -ge 311) { $base = $p; Log "found $p (Python code $ver)"; break }
            elseif ($ver) { Log "skipping $p (Python code $ver, need 311+)" }
        }
    }
    if ($base) {
        Run $base ($basePre + @("-m", "venv", (Join-Path $root ".venv"))) | Out-Null
        if (Test-Path $venvPy) { $py = $venvPy }
    }
    if (-not $py) {
        $conda = Get-Command conda -ErrorAction SilentlyContinue
        if (-not $conda) {
            foreach ($d in "$env:USERPROFILE\anaconda3", "$env:LOCALAPPDATA\anaconda3", "C:\ProgramData\anaconda3",
                           "$env:USERPROFILE\miniconda3", "$env:LOCALAPPDATA\miniconda3", "C:\ProgramData\miniconda3") {
                if (Test-Path "$d\condabin\conda.bat") { $conda = "$d\condabin\conda.bat"; break }
            }
        } else { $conda = $conda.Source }
        if ($conda) {
            Log "no Python 3.11+ found for a venv; creating a conda environment in .conda-env"
            Run $conda @("create", "-y", "-p", (Join-Path $root ".conda-env"), "python=3.12") | Out-Null
            if (Test-Path $condaPy) { $py = $condaPy }
        }
    }
}
if (-not $py) {
    Log "SETUP STOPPED: no Python 3.11+ and no conda found. Install Python 3.12 from python.org, then rerun this script."
    exit 1
}
Log "using $py"

# ---------------------------------------------------------------- 2. Packages
Log "`n== 2. Packages"
Run $py @("-m", "pip", "install", "--disable-pip-version-check", "-q", "-r", "requirements.txt") | Out-Null

# ---------------------------------------------------------------- 3. Reading packet
Log "`n== 3. Reading packet"
$pdfs = @(Get-ChildItem -Path "refs\packet" -Filter *.pdf -ErrorAction SilentlyContinue).Count
if ($pdfs -lt 7) { Run $py @("refs\fetch_refs.py") | Out-Null } else { Log "7 papers present" }

# ---------------------------------------------------------------- 4. Checks
Log "`n== 4. Tests and worked example"
$env:PYTHONUTF8 = "1"
$rc = Run $py @("-m", "pytest", "-q", "tests")
$rc2 = Run $py @("check_example.py")
if ($rc -eq 0) { $rc = $rc2 }

Log "`nSETUP FINISHED $(Get-Date -Format o) (tests and example exit code $rc)"
