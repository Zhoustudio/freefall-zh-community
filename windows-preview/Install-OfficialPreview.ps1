# Run in Windows PowerShell with the normal execution policy. No policy change,
# no bundled credentials, and user confirmation before the verified MSI runs.
param([switch] $DownloadOnly)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if (-not [Environment]::Is64BitOperatingSystem) { throw 'Windows x64 required.' }
$Url = 'https://github.com/walidboulanouar/freefall/releases/download/v0.3.2/Freefall-windows-x64.msi'
$Expected = '146223ce08cc334e49f388a767fa00d15088e561caff42fd3ade8ce24e6e2e19'
$Folder = Join-Path $env:LOCALAPPDATA 'Freefall-006-preview'
New-Item -Path $Folder -ItemType Directory -Force | Out-Null
$Msi = Join-Path $Folder 'Freefall-0.3.2-windows-x64.msi'
if (-not (Test-Path -LiteralPath $Msi -PathType Leaf)) {
    $Temporary = Join-Path $Folder ('download-' + [Guid]::NewGuid().ToString('N') + '.msi')
    try {
        Invoke-WebRequest -Uri $Url -OutFile $Temporary -UseBasicParsing
        if ((Get-FileHash -Algorithm SHA256 -LiteralPath $Temporary).Hash.ToLowerInvariant() -ne $Expected) {
            throw 'SHA-256 mismatch; refusing installation.'
        }
        Move-Item -LiteralPath $Temporary -Destination $Msi
    } finally {
        if (Test-Path -LiteralPath $Temporary) { Remove-Item -LiteralPath $Temporary -Force }
    }
}
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $Msi).Hash.ToLowerInvariant() -ne $Expected) {
    throw 'Existing MSI hash mismatch; refusing installation. Remove the invalid download manually.'
}
Write-Host "Verified official v0.3.2 MSI: $Msi"
Write-Host "SHA-256: $Expected"
if ($DownloadOnly) { return }
if (Test-Path -LiteralPath (Join-Path $env:ProgramFiles 'Freefall')) {
    Write-Host 'Freefall already exists. Preserving it; no installation or replacement performed.'
    return
}
if ((Read-Host 'Type INSTALL to install the pinned official MSI (UAC may prompt)') -cne 'INSTALL') {
    Write-Host 'Installation cancelled.'
    return
}
$Installer = Join-Path $env:SystemRoot 'System32\msiexec.exe'
$Process = Start-Process -FilePath $Installer -ArgumentList @('/i', ('"' + $Msi + '"')) -Wait -PassThru
if ($Process.ExitCode -notin @(0, 3010, 1641)) {
    throw "MSI exit code $($Process.ExitCode). No successful installation claimed."
}
Write-Host "MSI exit code $($Process.ExitCode). Open the Chinese preview launcher from the source folder after setup is complete."
