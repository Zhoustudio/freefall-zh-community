<#
.SYNOPSIS
  Install the built Freefall MSI, check what a user sees, then remove it.

.DESCRIPTION
  For a throwaway Windows machine (the msi CI job), run as administrator. It
  installs the MSI silently and checks:
  - optional verified previous community MSI is upgraded in place;
  - Apps and features lists Freefall ZH Community (its independent uninstall entry, with
    its version and the uninstall command);
  - the Start menu entry "Freefall ZH Community" points at freefall.cmd in the install folder;
  - the installed files are there, and the installed brain imports, with the
    parts of pywin32 that mcp uses;
  - bin\ is on the machine PATH, and freefall-brain.cmd and freefall-windows.exe
    found by name there are the installed ones;
  - removing it takes away the entry, the Start menu entry, the folder and the
    independent install folder and shortcut.
  Both msiexec logs are written next to the MSI.

.EXAMPLE
  pwsh clients/windows/packaging/check-msi.ps1 -Msi clients/windows/packaging/out/Freefall-0.3.2-x64.msi
#>
param(
  [Parameter(Mandatory = $true)] [string] $Msi,
  # Default: the version in the file name build-msi.ps1 gives it.
  [string] $Version = "",
  [string] $PreviousMsi = "",
  [string] $PreviousVersion = ""
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$Msi = (Resolve-Path -LiteralPath $Msi).Path
if (-not $Version) {
  if ((Split-Path -Leaf $Msi) -notmatch '^Freefall-(\d+\.\d+\.\d+)-x64\.msi$') { throw "pass -Version: no version in the file name $Msi" }
  $Version = $Matches[1]
}
$Logs = Split-Path -Parent $Msi
$InstallDir = Join-Path $env:ProgramFiles "Freefall ZH Community"
$Shortcut = Join-Path $env:ProgramData "Microsoft\Windows\Start Menu\Programs\Freefall ZH Community.lnk"
$UninstallKeys = @(
  "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*",
  "HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*"
)

function Get-AppsEntry {
  @(Get-ItemProperty -Path $UninstallKeys -ErrorAction SilentlyContinue |
    Where-Object { $_.PSObject.Properties["DisplayName"] -and $_.DisplayName -ceq "Freefall ZH Community" })
}

function Invoke-Msiexec([string[]] $Arguments) {
  $p = Start-Process -FilePath "msiexec.exe" -ArgumentList $Arguments -Wait -PassThru
  # 3010: done, a restart is needed to finish; 1641: done, a restart was started.
  if ($p.ExitCode -notin @(0, 3010, 1641)) { throw "msiexec $($Arguments -join ' ') exited with $($p.ExitCode)" }
}

if (Get-AppsEntry) { throw "Freefall ZH Community is already installed on this machine; this check needs a clean one" }

if ($PreviousMsi) {
  # Only used on a clean CI runner with the verified former community package.
  # No old binary is launched. Its existing product should be upgraded in place.
  if (-not $PreviousVersion -or ([version] $PreviousVersion) -ge ([version] $Version)) {
    throw "PreviousVersion must be older than candidate"
  }
  $PreviousMsi = (Resolve-Path -LiteralPath $PreviousMsi).Path
  Write-Host "install previous community version for upgrade check"
  Invoke-Msiexec @("/i", "`"$PreviousMsi`"", "/qn", "/norestart", "/l*v", "`"$(Join-Path $Logs 'install-previous.log')`"")
  $OldEntry = @(Get-AppsEntry)
  if ($OldEntry.Count -ne 1 -or $OldEntry[0].DisplayVersion -ne $PreviousVersion) { throw "previous community version not installed" }
  $OldProductKey = $OldEntry[0].PSChildName
}
Write-Host "install"
Invoke-Msiexec @("/i", "`"$Msi`"", "/qn", "/norestart", "/l*v", "`"$(Join-Path $Logs 'install.log')`"")

$Entry = @(Get-AppsEntry)
if ($Entry.Count -ne 1) { throw "Apps and features: expected one Freefall entry, found $($Entry.Count)" }
$Entry = $Entry[0]
if ($PreviousMsi -and $Entry.PSChildName -eq $OldProductKey) { throw "major upgrade did not replace the old product" }
if ($Entry.DisplayVersion -ne $Version) { throw "Apps and features: version $($Entry.DisplayVersion), expected $Version" }
if ($Entry.Publisher -ne "Zhoustudio Community") { throw "Apps and features: publisher '$($Entry.Publisher)'" }
if (-not ($Entry.UninstallString -match "MsiExec\.exe")) { throw "Apps and features: no uninstall command ($($Entry.UninstallString))" }
Write-Host "Apps and features: $($Entry.DisplayName) $($Entry.DisplayVersion)"

foreach ($f in @("freefall.cmd", "freefall-zh.py", "freefall-brain.cmd", "bin\freefall-brain.cmd", "bin\freefall-windows.exe", "brain\python\python.exe", "LICENSE.txt", "NOTICE.md", "THIRD_PARTY_NOTICES.md")) {
  if (-not (Test-Path -LiteralPath (Join-Path $InstallDir $f))) { throw "missing after install: $f" }
}

# A distinct product must not change machine PATH or shadow the upstream client.
function Get-MachinePathEntries {
  @(([Environment]::GetEnvironmentVariable("Path", "Machine") + "") -split ";" |
    Where-Object { $_ } | ForEach-Object { $_.TrimEnd("\") })
}
$BinDir = Join-Path $InstallDir "bin"
if ((Get-MachinePathEntries) -contains $BinDir) { throw "community bin must not be added to machine PATH" }
$Help = & (Join-Path $BinDir "freefall-brain.cmd") --help | Out-String
if ($LASTEXITCODE -ne 0 -or $Help -notmatch "usage") { throw "installed native brain launcher failed: $Help" }
# The launchers keep CRLF line ends (cmd can miss a goto label in LF-only files).
$Launcher = [IO.File]::ReadAllText((Join-Path $InstallDir "freefall.cmd"))
if ($Launcher -match "[^\r]`n") { throw "freefall.cmd was installed with LF-only line ends" }
if ($Launcher -notmatch 'freefall-zh\.py') { throw "the Chinese menu is not the installed entry point" }

if (-not (Test-Path -LiteralPath $Shortcut)) { throw "no Start menu entry at $Shortcut" }
$Link = (New-Object -ComObject WScript.Shell).CreateShortcut($Shortcut)
$Want = Join-Path $InstallDir "freefall.cmd"
if ($Link.TargetPath -ne $Want) { throw "the Start menu entry points at '$($Link.TargetPath)', expected '$Want'" }
Write-Host "Start menu: Freefall ZH Community -> $($Link.TargetPath)"

$Python = Join-Path $InstallDir "brain\python\python.exe"
& $Python -I -B -c "import freefall.cli, pywintypes, win32api, win32con, win32job, mcp.os.win32.utilities; print('installed brain imports')"
if ($LASTEXITCODE -ne 0) { throw "the installed brain does not import" }
& $Python -I -B -c "import freefall,sys; assert freefall.__version__ == sys.argv[1], freefall.__version__; print('installed brain version', freefall.__version__)" $Version
if ($LASTEXITCODE -ne 0) { throw "the installed brain version does not match the MSI" }
# The MSI must contain the reviewed checkout, not merely a matching version.
$Source = Join-Path (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..\..\..")).Path "src\freefall"
$VerifySources = @'
import hashlib, pathlib, sys, freefall
source = pathlib.Path(sys.argv[1]).resolve()
installed = pathlib.Path(sys.argv[2]).resolve()
assert pathlib.Path(freefall.__file__).resolve().parent == installed
def digests(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*.py") if p.is_file()}
expected = digests(source)
assert len(expected) >= 100, "reviewed source package incomplete"
assert digests(installed) == expected, "installed Python source differs from reviewed tree"
for name in ("tested_models.json", "update_keys.json", "model_picks.json"):
    assert (installed / name).read_bytes() == (source / name).read_bytes(), name
print("installed Python source hashes verified:", len(expected))
'@
& $Python -I -B -c $VerifySources $Source (Join-Path $InstallDir "brain\python\Lib\site-packages\freefall")
if ($LASTEXITCODE -ne 0) { throw "installed source hash verification failed" }


# The runner has administrative install rights; invoke ONLY the fake brain/client
# path directly, not the guarded interactive menu or a desktop action.
$Smoke = @'
import importlib.util, pathlib, sys
entry = pathlib.Path(sys.argv[1]).resolve()
spec = importlib.util.spec_from_file_location("zh", entry)
zh = importlib.util.module_from_spec(spec)
spec.loader.exec_module(zh)
root = pathlib.Path(sys.executable).parent.parent.parent
assert zh.run_task(root, zh.OFFLINE, fake=True) == 0
assert zh.run_task(root, zh.OFFLINE, fake=True, task="中文离线模拟；禁止接触真实电脑。") == 0
print("installed offline owner handshake and synthetic task: PASS")
'@
# PowerShell's pipe must decode the UTF-8 emitted by the Python and Rust
# subprocesses, even when this runner's locale uses a legacy code page.
$OldConsoleEncoding = [Console]::OutputEncoding
try {
  [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
  $SmokeOutput = & $Python -I -B -X utf8 -c $Smoke (Join-Path $InstallDir "freefall-zh.py") | Out-String
  $SmokeExit = $LASTEXITCODE
} finally {
  [Console]::OutputEncoding = $OldConsoleEncoding
}
Write-Host $SmokeOutput
if ($SmokeExit -ne 0 -or $SmokeOutput -notmatch "任务书面回馈" -or $SmokeOutput -notmatch "模拟完成") { throw "installed offline smoke or written receipt failed" }

Write-Host "uninstall"
Invoke-Msiexec @("/x", "`"$Msi`"", "/qn", "/norestart", "/l*v", "`"$(Join-Path $Logs 'uninstall.log')`"")
if (Get-AppsEntry) { throw "Apps and features still lists Freefall ZH Community after uninstall" }
if (Test-Path -LiteralPath $Shortcut) { throw "the Start menu entry is still there after uninstall" }
if (Test-Path -LiteralPath $InstallDir) { throw "$InstallDir is still there after uninstall" }
if ((Get-MachinePathEntries) -contains $BinDir) { throw "community bin is still on machine PATH after uninstall" }
Write-Host "install check: PASS"
if ($PreviousMsi) { Write-Host "community upgrade check: PASS" }
