[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string] $Installer,
    [Parameter(Mandatory=$true)][string] $ServerDir,
    [Parameter(Mandatory=$true)][ipaddress] $LanIP,
    [ValidateRange(1024,65535)][int] $Port=25565,
    [string] $Java='java',
    [switch] $CheckOnly
)
$ErrorActionPreference='Stop'
if ($LanIP.AddressFamily -ne 'InterNetwork' -or $LanIP.IPAddressToString -notmatch '^(10\.|192\.168\.|172\.(1[6-9]|2[0-9]|3[0-1])\.)') {
    throw 'Use a private IPv4 address on this server'
}
& "$PSScriptRoot/Check-Run.ps1" -Java $Java | Out-Null
$javaExe=(Get-Command -Name $Java -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
$file=Get-Item -LiteralPath $Installer
if ((Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash -ne '6e9da1f350ab34b303ebdec2d446389bd176632d84b61f7ba52eb5a80086c8ff') {
    throw 'Expected the verified NeoForge 21.1.268 installer'
}
$dest=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($ServerDir)
if (Test-Path -LiteralPath $dest) { throw 'Choose a new server directory' }
if ($CheckOnly) { 'Kit, installer, Java and settings checked. No server created.'; return }
$addresses=[Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() |
    Where-Object { $_.OperationalStatus -eq 'Up' } |
    ForEach-Object { $_.GetIPProperties().UnicastAddresses } |
    ForEach-Object { $_.Address.IPAddressToString }
if ($addresses -notcontains $LanIP.IPAddressToString) { throw 'LAN IP is not assigned to a local interface' }
New-Item -ItemType Directory -Path $dest | Out-Null
Push-Location -LiteralPath $dest
try {
    & $javaExe -jar $file.FullName --installServer
    if ($LASTEXITCODE -ne 0 -or !(Test-Path -LiteralPath 'run.bat')) { throw 'Installer failed' }
    if (!(Test-Path -LiteralPath 'mods')) { New-Item -ItemType Directory -Path 'mods' | Out-Null }
    Copy-Item -LiteralPath "$PSScriptRoot/mods/sunmint-2.6.0.jar" -Destination 'mods'
    @("server-ip=$($LanIP.IPAddressToString)","server-port=$Port",'online-mode=true','white-list=true',
      'enforce-whitelist=true','enable-query=false','enable-rcon=false','max-players=2','gamemode=creative',
      'difficulty=peaceful','view-distance=6','simulation-distance=4') | Set-Content -LiteralPath 'server.properties' -Encoding ascii
    'Prepared. No server started. Read the EULA and finish the setup yourself.'
} finally { Pop-Location }
