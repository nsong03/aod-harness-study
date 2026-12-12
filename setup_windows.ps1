# One-time setup on Windows. Double-click run_setup.cmd, or in PowerShell:
#   powershell -ExecutionPolicy Bypass -File .\setup_windows.ps1
# Creates .venv with Python 3.11+, installs requirements, fetches the reading
# packet, runs the tests and the worked example, and reports on Codex CLI
# (with a one-request smoke test if it is signed in). Everything it prints is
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

# ---------------------------------------------------------------- 5. Codex CLI
Log "`n== 5. Codex CLI"
function Show([string]$name) {
    $c = @(Get-Command $name -All -ErrorAction SilentlyContinue)
    if ($c.Count -eq 0) { Log "  $name : not found" } else { $c | ForEach-Object { Log "  $name : $($_.Source)" } }
}
Show "codex"; Show "node"; Show "npm"
$codexPath = $null
$c = Get-Command codex -ErrorAction SilentlyContinue
if ($c) { $codexPath = $c.Source }
if (-not $codexPath -and (Test-Path "$env:APPDATA\npm\codex.cmd")) { $codexPath = "$env:APPDATA\npm\codex.cmd" }
if (-not $codexPath) {
    # a real npm sits next to node.exe; ignore other npm scripts on PATH
    $npmCmd = $null
    $node = Get-Command node.exe -ErrorAction SilentlyContinue
    if ($node) { $cand = Join-Path (Split-Path $node.Source) "npm.cmd"; if (Test-Path $cand) { $npmCmd = $cand } }
    if (-not $npmCmd -and (Test-Path "$env:ProgramFiles\nodejs\npm.cmd")) { $npmCmd = "$env:ProgramFiles\nodejs\npm.cmd" }
    if ($npmCmd) {
        Run $npmCmd @("install", "-g", "@openai/codex") | Out-Null
        foreach ($cand in "$env:APPDATA\npm\codex.cmd", (Join-Path (Split-Path $npmCmd) "codex.cmd")) {
            if (Test-Path $cand) { $codexPath = $cand; break }
        }
    } else {
        Log "Node.js (node.exe + npm.cmd) not found, so Codex CLI cannot be installed with npm."
        Log "Codex executables already on this machine (from the Codex app, if any):"
        foreach ($d in "$env:LOCALAPPDATA\Programs", "$env:LOCALAPPDATA\OpenAI", "$env:ProgramFiles", "$env:USERPROFILE\.codex") {
            Get-ChildItem -Path $d -Filter "codex*.exe" -Recurse -Depth 4 -ErrorAction SilentlyContinue |
                Select-Object -First 5 | ForEach-Object { Log "  $($_.FullName)" }
        }
        Get-AppxPackage -Name "*codex*" -ErrorAction SilentlyContinue | ForEach-Object { Log "  Store app: $($_.Name) $($_.Version)" }
    }
}
$loggedIn = $false
if ($codexPath) {
    Log "codex: $codexPath"
    Run $codexPath @("--version") | Out-Null
    $st = (& $codexPath login status 2>&1 | Out-String).Trim()
    Log ">> codex login status`n$st"
    $loggedIn = $st -match "Logged in"
} else { Log "codex not available yet" }

# ---------------------------------------------------------------- 6. Agent smoke test
Log "`n== 6. Codex smoke test (one short request: write a file, run the study Python)"
if ($loggedIn) {
    Run $py @("research\trials.py", "--smoke") | Out-Null
} else { Log "skipped: codex is not logged in (run: codex login, then: .venv\Scripts\python research\trials.py --smoke)" }
foreach ($f in "$env:USERPROFILE\.codex\AGENTS.md", "$env:USERPROFILE\.claude\CLAUDE.md") {
    if (Test-Path $f) { Log "NOTE: global instruction file $f exists (the runner passes --ignore-user-config, but check it)" }
}

Log "`nSETUP FINISHED $(Get-Date -Format o) (tests and example exit code $rc)"
