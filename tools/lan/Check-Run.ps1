[CmdletBinding()]
param(
    [ValidateSet('Kit','Server','A','B')] [string] $Role='Kit',
    [string] $Instance,
    [string] $Java='java',
    [string] $LogFile,
    [string] $Report
)
$ErrorActionPreference='Stop'
$modVersion='3.0.0'
$jar="sunmint-$modVersion.jar"
$jarPattern=[regex]::Escape($jar)
$versionPattern=[regex]::Escape($modVersion)
$sum=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'SHA256SUMS.txt') -Encoding UTF8
$expected=($sum | Where-Object { $_ -match ('^[0-9a-fA-F]{64}  mods/' + $jarPattern + '$') })
if (@($expected).Count -ne 1) { throw 'Missing mod checksum' }
$expected=$expected.Substring(0,64)
$version=@(& $Java --version)[0]
if ($LASTEXITCODE -ne 0 -or $version -notmatch '^(openjdk|java) 21(\.| |$)') { throw 'Select Java 21 using -Java' }
if ($Role -eq 'Kit') {
    $Instance=$PSScriptRoot
    foreach ($line in $sum) {
        if ($line -notmatch '^([0-9a-f]{64})  ((?:mods/)?[\w.\-]+)$') { throw 'Check package manifest' }
        $file=Join-Path $PSScriptRoot $Matches[2]
        if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $Matches[1]) { throw "Checksum mismatch: $file" }
    }
}
if (!$Instance) { throw 'Set -Instance to the server or game directory' }
$mods=Join-Path $Instance 'mods'
$copies=@(Get-ChildItem -LiteralPath $mods -File -Filter 'sunmint*.jar')
if ($copies.Count -ne 1 -or $copies[0].Name -notin @($jar,'sunmint.jar')) { throw 'Use exactly one sunmint-3.0.0.jar in mods' }
$hash=(Get-FileHash -LiteralPath $copies[0].FullName -Algorithm SHA256).Hash.ToLowerInvariant()
if ($hash -ne $expected) { throw 'Wrong mod SHA-256' }
$data=[ordered]@{role=$Role; utc=[datetime]::UtcNow.ToString('o'); java=$version; sha256=$hash}
if ($Role -ne 'Kit') {
    if (!$LogFile) { $LogFile=Join-Path $Instance 'logs/latest.log' }
    $info=Get-Item -LiteralPath $LogFile
    if ($info.PSIsContainer -or $info.Length -gt 128MB -or $info.Extension -ne '.log') { throw 'Provide a local .log up to 128 MiB' }
    $seen=@{}; $present=@{}; $peak=0; $rejoins=0; $errors=0; $connections=0
    $neo=$false; $mod=$false; $started=$false
    foreach ($line in [IO.File]::ReadLines($info.FullName)) {
        if ($line -match 'NeoForge.{0,100}\b21\.1\.268\b') { $neo=$true }
        if ($line -match "$versionPattern\s+\(sunmint\)|$jarPattern|sunmint.{1,20}$versionPattern") { $mod=$true }
        if ($line -match '/(ERROR|FATAL)\]') { $errors++ }
        if ($line -match 'Connecting to ') { $connections++ }
        if ($line -match 'DedicatedServer.*Done \(') { $started=$true }
        if ($Role -eq 'Server' -and $line -match 'Server thread/INFO\].*\]: (\w{1,16}) (joined|left) the game\s*$') {
            $person=$Matches[1]
            if ($Matches[2] -eq 'joined') {
                if ($seen[$person] -and !$present[$person]) { $rejoins++ }
                $seen[$person]=$true; $present[$person]=$true
                $peak=[Math]::Max($peak,$present.Count)
            } else { $present.Remove($person) }
        }
    }
    $data.neoVersionSeen=$neo; $data.modVersionSeen=$mod; $data.errorLines=$errors
    $data.logTime=$info.LastWriteTimeUtc.ToString('o')
    if ($Role -eq 'Server') {
        $data.dedicatedReady=$started; $data.uniquePlayers=$seen.Count
        $data.peakPlayers=$peak; $data.rejoins=$rejoins
    } else { $data.connectionAttempts=$connections }
}
$data.manualCheck='Verify distinct computers, session times, shared view and animations by hand.'
$json=$data|ConvertTo-Json
if ($Report) {
    if ([IO.Path]::GetExtension($Report) -ne '.json') { throw 'Use a new .json file' }
    $out=[IO.File]::Open($ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Report),'CreateNew','Write')
    try { $raw=[Text.Encoding]::UTF8.GetBytes($json); $out.Write($raw,0,$raw.Length) }
    finally { $out.Dispose() }
}
$json
