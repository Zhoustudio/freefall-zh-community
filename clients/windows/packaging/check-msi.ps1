<#
.SYNOPSIS
  Install the built Freefall MSI, check what a user sees, then remove it.

.DESCRIPTION
  For a throwaway Windows machine (the msi CI job), run as administrator. It
  installs the MSI silently and checks:
  - Apps and features lists Freefall (an uninstall entry named Freefall, with
    its version and the uninstall command);
  - the Start menu entry "Freefall" points at freefall.cmd in the install folder;
  - the installed files are there, and the installed brain imports, with the
    parts of pywin32 that mcp uses;
  - bin\ is on the machine PATH, and freefall.exe, freefall-brain.exe and freefall-windows.exe
    found by name there are the installed ones;
  - removing it takes away the entry, the Start menu entry, the folder and the
    PATH entry.
  Both msiexec logs are written next to the MSI.

.EXAMPLE
  pwsh clients/windows/packaging/check-msi.ps1 -Msi clients/windows/packaging/out/Freefall-0.4.0-x64.msi
#>
param(
  [Parameter(Mandatory = $true)] [string] $Msi,
  # Default: the version in the file name build-msi.ps1 gives it.
  [string] $Version = "",
  [switch] $Community,
  [string] $PreviousMsi = "",
  [string] $PreviousVersion = ""
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$Msi = (Resolve-Path -LiteralPath $Msi).Path
if (-not $Version) {
  if ((Split-Path -Leaf $Msi) -notmatch '^Freefall-(?:ZH-)?(\d+\.\d+\.\d+)-x64\.msi$') { throw "pass -Version: no version in the file name $Msi" }
  $Version = $Matches[1]
}
$Logs = Split-Path -Parent $Msi
$InstallDir = Join-Path $env:ProgramFiles "Freefall"
$Shortcut = Join-Path $env:ProgramData "Microsoft\Windows\Start Menu\Programs\Freefall.lnk"
if ($Community) {
  $InstallDir = Join-Path $env:ProgramFiles "Freefall ZH Community"
  $Shortcut = Join-Path $env:ProgramData "Microsoft\Windows\Start Menu\Programs\Freefall ZH Community.lnk"
}
$BaselineMachinePath = [Environment]::GetEnvironmentVariable("Path", "Machine")
$BaselineUserPath = [Environment]::GetEnvironmentVariable("Path", "User")
function Assert-CommunityPath {
  if ($Community -and (([Environment]::GetEnvironmentVariable("Path", "Machine") -cne $BaselineMachinePath) -or
      ([Environment]::GetEnvironmentVariable("Path", "User") -cne $BaselineUserPath))) { throw "community package changed global PATH" }
}
$UninstallKeys = @(
  "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*",
  "HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*"
)

function Get-AppsEntry {
  if ($Community) {
    return @(Get-ItemProperty -Path $UninstallKeys -ErrorAction SilentlyContinue |
      Where-Object { $_.PSObject.Properties["DisplayName"] -and $_.DisplayName -ceq "Freefall ZH Community" })
  }
  @(Get-ItemProperty -Path $UninstallKeys -ErrorAction SilentlyContinue |
    Where-Object { $_.PSObject.Properties["DisplayName"] -and $_.DisplayName -ceq "Freefall" })
}

function Invoke-Msiexec([string[]] $Arguments) {
  $p = Start-Process -FilePath "msiexec.exe" -ArgumentList $Arguments -Wait -PassThru
  # 3010: done, a restart is needed to finish; 1641: done, a restart was started.
  if ($p.ExitCode -notin @(0, 3010, 1641)) { throw "msiexec $($Arguments -join ' ') exited with $($p.ExitCode)" }
}

if (Get-AppsEntry) { throw "Freefall is already installed on this machine; this check needs a clean one" }

if ($PreviousMsi -and -not $Community) { throw "upgrade fixture is community-only" }
if ($PreviousMsi) {
  # Only used on a clean CI runner with the verified former community package.
  # No old binary is launched. Its existing product should be upgraded in place.
  if (-not $PreviousVersion -or ([version] $PreviousVersion) -ge ([version] $Version)) {
    throw "PreviousVersion must be older than candidate"
  }
  $PreviousMsi = (Resolve-Path -LiteralPath $PreviousMsi).Path
  # Deliberately accept only the already published, verified prior community MSI.
  if ($PreviousVersion -ne "0.3.2" -or
      (Get-FileHash -Algorithm SHA256 -LiteralPath $PreviousMsi).Hash.ToLowerInvariant() -ne
      "6eaf92d6432d4ef9217e76d041446845763c82f457970027dc6785330ab08f73") {
    throw "previous community MSI identity/checksum mismatch"
  }
  Write-Host "install previous community version for upgrade check"
  Invoke-Msiexec @("/i", "`"$PreviousMsi`"", "/qn", "/norestart", "/l*v", "`"$(Join-Path $Logs 'install-previous.log')`"")
  $OldEntry = @(Get-AppsEntry)
  if ($OldEntry.Count -ne 1 -or $OldEntry[0].DisplayVersion -ne $PreviousVersion) { throw "previous community version not installed" }
  $OldProductKey = $OldEntry[0].PSChildName
}
Assert-CommunityPath
Write-Host "install"
Invoke-Msiexec @("/i", "`"$Msi`"", "/qn", "/norestart", "/l*v", "`"$(Join-Path $Logs 'install.log')`"")

$Entry = @(Get-AppsEntry)
if ($Entry.Count -ne 1) { throw "Apps and features: expected one Freefall entry, found $($Entry.Count)" }
$Entry = $Entry[0]
if ($PreviousMsi -and $Entry.PSChildName -eq $OldProductKey) { throw "major upgrade did not replace old product" }
Assert-CommunityPath
if ($Entry.DisplayVersion -ne $Version) { throw "Apps and features: version $($Entry.DisplayVersion), expected $Version" }
if ($Community) {
  if ($Entry.Publisher -ne "Zhoustudio Community") { throw "community publisher mismatch" }
} elseif ($Entry.Publisher -ne "Freefall") { throw "Apps and features: publisher '$($Entry.Publisher)'" }
if (-not ($Entry.UninstallString -match "MsiExec\.exe")) { throw "Apps and features: no uninstall command ($($Entry.UninstallString))" }
Write-Host "Apps and features: $($Entry.DisplayName) $($Entry.DisplayVersion)"

foreach ($f in @("freefall.cmd", "bin\freefall.exe", "bin\freefall-brain.exe", "bin\freefall-windows.exe", "brain\python\python.exe", "LICENSE.txt")) {
  if (-not (Test-Path -LiteralPath (Join-Path $InstallDir $f))) { throw "missing after install: $f" }
}
if ($Community) {
  foreach ($f in @("freefall-zh.py", "NOTICE.md", "THIRD_PARTY_NOTICES.md")) {
    if (-not (Test-Path -LiteralPath (Join-Path $InstallDir $f))) { throw "missing community file: $f" }
  }
}
foreach ($f in @("freefall-brain.cmd", "bin\freefall-brain.cmd", "bin\freefall.cmd")) {
  if (Test-Path -LiteralPath (Join-Path $InstallDir $f)) { throw "installed a launcher that passes %* through cmd.exe: $f" }
}

# What a user types in a new CMD window finds the commands on PATH (public
# #1105: freefall-brain was only in the install folder, not on PATH). A new
# terminal reads PATH from the registry; this process still has the old one.
# The installer adds bin\ to the machine PATH (System="yes"), and the
# uninstall takes it away again (public #1131).
function Get-MachinePathEntries {
  @(([Environment]::GetEnvironmentVariable("Path", "Machine") + "") -split ";" |
    Where-Object { $_ } | ForEach-Object { $_.TrimEnd("\") })
}
$BinDir = Join-Path $InstallDir "bin"
if ($Community) {
  if ((Get-MachinePathEntries) -contains $BinDir) { throw "community bin must not be on machine PATH" }
} elseif ((Get-MachinePathEntries) -notcontains $BinDir) { throw "machine PATH is missing $BinDir" }
# cmd.exe and where.exe look in the current folder before PATH: run from one
# with no launcher in it, so only the installed copy can answer (public #1131).
Push-Location -LiteralPath $env:TEMP
$OldPath = $env:Path
$env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
# The original argument-injection tests run from TEMP with isolated, process-local
# PATH only. Verify they target the exact installed native PE, not an upstream copy.
if ($Community) { $env:Path = "$BinDir;$env:Path" }
try {
  foreach ($Name in @("freefall.exe", "freefall-brain.exe", "freefall-windows.exe")) {
    $Found = @(& where.exe $Name 2>$null)
    if ($LASTEXITCODE -ne 0 -or -not $Found) { throw "$Name is not on PATH after install" }
    $Want = Join-Path $BinDir $Name
    if ($Found[0].Trim() -ne $Want) { throw "$Name resolves to '$($Found[0])', expected '$Want'" }
    Write-Host "on PATH: $Name -> $($Found[0])"
  }
  # By name, to the brain: it answers --help.
  $Help = & cmd.exe /d /c "freefall-brain --help" | Out-String
  if ($LASTEXITCODE -ne 0 -or $Help -notmatch "usage") { throw "freefall-brain --help by name failed: $Help" }
  Write-Host "freefall-brain by name: starts the brain"
  # freefall by name is the command line (public #2555): --help prints its
  # usage instead of asking for a task.
  $Usage = & cmd.exe /d /c "freefall --help" | Out-String
  if ($LASTEXITCODE -ne 0 -or $Usage -notmatch "usage" -or $Usage -match "What should Freefall do") { throw "freefall --help by name failed: $Usage" }
  # Each argument arrives as typed, and nothing in it runs as a command: from
  # cmd.exe, from PowerShell and from a program's argument list, for both
  # commands. argparse names the argument back (exit 2), so no task runs and
  # no brain starts. A launcher that let cmd.exe parse the arguments again
  # would print PWNED on a line of its own.
  # Each caller gets its command line exactly as written here (no PowerShell
  # quoting in between), with this PATH, from %TEMP%, with no stdin, and both
  # output streams are read; a run that does not end in a minute fails.
  function Invoke-CommandLine([string] $Exe, [string] $Line) {
    $Start = New-Object System.Diagnostics.ProcessStartInfo $Exe, $Line
    $Start.UseShellExecute = $false
    $Start.WorkingDirectory = $env:TEMP
    $Start.RedirectStandardInput = $true
    $Start.RedirectStandardOutput = $true
    $Start.RedirectStandardError = $true
    $Run = [System.Diagnostics.Process]::Start($Start)
    $Run.StandardInput.Close()
    $Err = $Run.StandardError.ReadToEndAsync()
    $Out = $Run.StandardOutput.ReadToEndAsync()
    if (-not $Run.WaitForExit(60000)) { $Run.Kill(); throw "$Exe $Line did not end within a minute" }
    $Out.Result + $Err.Result
  }
  $Arg = "a&echo PWNED"
  $BundledPython = Join-Path $InstallDir "brain\python\python.exe"
  $Commands = [ordered]@{
    "freefall" = @{
      Typed = 'freefall run "a&echo PWNED"'; InPowerShell = "freefall run 'a&echo PWNED'"
      List = "['freefall', 'run', 'a&echo PWNED']"; Says = "unrecognized arguments: $Arg"
    }
    "freefall-brain" = @{
      Typed = 'freefall-brain --port "a&echo PWNED"'; InPowerShell = "freefall-brain --port 'a&echo PWNED'"
      List = "['freefall-brain', '--port', 'a&echo PWNED']"; Says = "invalid int value: '$Arg'"
    }
  }
  foreach ($Command in $Commands.Keys) {
    $c = $Commands[$Command]
    $Tried = [ordered]@{
      "cmd.exe" = @("cmd.exe", "/d /c $($c.Typed)")
      "PowerShell" = @("powershell.exe", "-NoProfile -NonInteractive -Command $($c.InPowerShell)")
      "an argument list" = @($BundledPython, "-I -B -c `"import subprocess; r = subprocess.run($($c.List), capture_output=True, text=True); print(r.returncode, r.stdout + r.stderr)`"")
    }
    foreach ($Way in $Tried.Keys) {
      $Said = Invoke-CommandLine $Tried[$Way][0] $Tried[$Way][1]
      if ($Said -match "(?m)^\s*PWNED\s*$") { throw "$Command from $($Way): part of an argument ran as a command: $Said" }
      if (-not $Said.Contains($c.Says)) { throw "$Command from $($Way): the argument did not arrive whole: $Said" }
      Write-Host "$Command from $($Way): '$Arg' arrives whole, nothing else runs"
    }
  }
} finally {
  $env:Path = $OldPath
  Pop-Location
}
# The launchers keep CRLF line ends (cmd can miss a goto label in LF-only files).
$Launcher = [IO.File]::ReadAllText((Join-Path $InstallDir "freefall.cmd"))
if ($Launcher -match "[^\r]`n") { throw "freefall.cmd was installed with LF-only line ends" }
if ($Community -and $Launcher -notmatch 'freefall-zh\.py') { throw "community menu wrapper not installed" }

if (-not (Test-Path -LiteralPath $Shortcut)) { throw "no Start menu entry at $Shortcut" }
$Link = (New-Object -ComObject WScript.Shell).CreateShortcut($Shortcut)
$Want = Join-Path $InstallDir "freefall.cmd"
if ($Link.TargetPath -ne $Want) { throw "the Start menu entry points at '$($Link.TargetPath)', expected '$Want'" }
Write-Host "Start menu: Freefall -> $($Link.TargetPath)"

$Python = Join-Path $InstallDir "brain\python\python.exe"
& $Python -I -B -c "import freefall.cli, pywintypes, win32api, win32con, win32job, mcp.os.win32.utilities; print('installed brain imports')"
if ($LASTEXITCODE -ne 0) { throw "the installed brain does not import" }

if ($Community) {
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

}

Write-Host "uninstall"
Invoke-Msiexec @("/x", "`"$Msi`"", "/qn", "/norestart", "/l*v", "`"$(Join-Path $Logs 'uninstall.log')`"")
if (Get-AppsEntry) { throw "Apps and features still lists Freefall after uninstall" }
if (Test-Path -LiteralPath $Shortcut) { throw "the Start menu entry is still there after uninstall" }
if (Test-Path -LiteralPath $InstallDir) { throw "$InstallDir is still there after uninstall" }
if ((Get-MachinePathEntries) -contains $BinDir) { throw "machine PATH still has $BinDir after uninstall" }
Assert-CommunityPath
Write-Host "install check: PASS"
if ($PreviousMsi) { Write-Host "community upgrade check: PASS" }
