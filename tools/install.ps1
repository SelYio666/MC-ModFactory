# Windows PowerShell 5.1 / PowerShell 7. All writes stay local to one version.
[CmdletBinding()]
param(
    [string] $Destination,
    [string] $CacheDirectory,
    [switch] $PrivateRuntime,
    [switch] $WorkbenchOnly,
    [switch] $Offline,
    [switch] $SkipSetup,
    [switch] $NoLaunch
)
$ErrorActionPreference='Stop'
$source=[IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
$version='3.0.0'
$marker='.local\installed-v3'
$packages=@{
    python=@('https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-amd64.zip',
             '9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38')
    jdk21=@('https://corretto.aws/downloads/resources/21.0.13.1.2/amazon-corretto-21.0.13.1.2-windows-x64-jdk.zip',
            'e91d8d38fe7af1e13ddde5c65d6c0cdd62d68fe091e9003464f5b45c422fb683')
}

function Assert-LocalPath([string]$path) {
    for($p=$path; $p; $p=[IO.Path]::GetDirectoryName($p)){
        if(([IO.Directory]::Exists($p) -or [IO.File]::Exists($p)) -and ([IO.File]::GetAttributes($p) -band [IO.FileAttributes]::ReparsePoint)){
            throw "路径含有链接，请使用独立的本地目录。$p"
        }
    }
}

function New-InstallStage([string]$parent) {
    $tmp=Join-Path $parent ('.mf-install-'+[guid]::NewGuid().ToString('N'))
    [IO.Directory]::CreateDirectory($tmp) | Out-Null
    return $tmp
}

function Clear-InstallStage([string]$tmp,[string]$parent){
    if(![IO.Directory]::Exists($tmp)){return}
    $full=[IO.Path]::GetFullPath($tmp)
    if([IO.Path]::GetDirectoryName($full) -ne $parent -or [IO.Path]::GetFileName($full) -notmatch '^\.mf-install-[a-f0-9]{32}$'){
        throw '安装临时目录不匹配。'
    }
    Assert-LocalPath $full
    Remove-Item -LiteralPath $full -Recurse -Force
}

function Install-Workbench {
    $manifest=Join-Path $source 'tools\release-files.txt'
    Assert-LocalPath $manifest
    $names=[IO.File]::ReadAllLines($manifest)
    $seen=@{}
    foreach($name in $names){
        if(!$name -or $name -match '(^|/)(CON|NUL|AUX|PRN|COM[1-9]|LPT[1-9])(\.|/|$)' -or $name -match '[:\\*?"<>|\x00-\x1f]|(^|/)(\.{0,2}|\.local|local\.json|\.git|history|dist|builds|\.work|__pycache__)(/|$)|\.(log|zip|pyc|hprof|env)$|[. ](/|$)' -or
           ($name -like 'projects/*' -and $name -notin 'projects/sunmint/project.json','projects/pinegrove/project.json') -or $seen[$name]){
            throw "无效的发布清单条目 $name"
        }
        $seen[$name]=$true
    }
    foreach($name in 'LICENSE','factory.py','workbench.py','tools/release-files.txt','tools/install.ps1','projects/sunmint/project.json'){
        if(!$seen[$name]){throw "发布清单缺少文件 $name"}
    }
    $stamp=Join-Path $Destination $marker
    Assert-LocalPath $stamp
    $existing=[IO.Directory]::Exists($Destination)
    if($existing -and (![IO.File]::Exists($stamp) -or [IO.File]::ReadAllText($stamp) -ne $version)){
        throw "目标已存在且不属于此版本，请选择未使用的新目录。$Destination"
    }
    $parent=[IO.Path]::GetDirectoryName($Destination)
    $root=$Destination
    if(!$existing){$root=New-InstallStage $parent}
    try {
        foreach($name in $names){
            if($existing -and $name -like 'projects/*'){continue}
            $src=Join-Path $source $name
            $dst=Join-Path $root $name
            Assert-LocalPath $src
            if(![IO.File]::Exists($src)){throw "请完整解压工作台，缺少 $name"}
            if($existing){
                Assert-LocalPath $dst
                if(![IO.File]::Exists($dst) -or ($src -ne $dst -and
                   (Get-FileHash -LiteralPath $src).Hash -ne (Get-FileHash -LiteralPath $dst).Hash)){
                    throw "已安装文件不同。为保留修改，请换用新目录安装。$name"
                }
            }else{
                [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dst)) | Out-Null
                [IO.File]::Copy($src,$dst,$false)
            }
        }
        if(!$existing){
            [IO.Directory]::CreateDirectory((Join-Path $root '.local')) | Out-Null
            [IO.File]::WriteAllText((Join-Path $root $marker),$version)
            [IO.Directory]::Move($root,$Destination)
        }
    } finally {
        if(!$existing){Clear-InstallStage $root $parent}
    }
}

function Install-Runtime([string]$kind){
    $url,$digest=$packages[$kind]
    $file=[IO.Path]::GetFileName($url)
    $dest=Join-Path $runtime $kind
    if(Test-Path -LiteralPath $dest){throw "$dest 已存在且不可用。请换用新的安装目录。"}
    $stage=New-InstallStage $runtime
    try{
        $zip=Join-Path $stage $file
        $localArchive=if($CacheDirectory){Join-Path $CacheDirectory $file}
        if($localArchive -and [IO.File]::Exists($localArchive)){
            [IO.File]::Copy($localArchive,$zip,$false)
        }elseif($Offline){
            throw "离线缺少 $file。用 -CacheDirectory 指定安装包目录，或联网重试。"
        }else{
            Write-Host "正在下载 $file"
            $curl=Join-Path $env:SystemRoot 'System32\curl.exe'
            if([IO.File]::Exists($curl)){
                & $curl -q --fail --location --proto '=https' --retry 2 --connect-timeout 20 --max-time 900 --progress-bar --output $zip $url
                if($LASTEXITCODE -ne 0){throw "下载失败，请检查网络并重试。$url"}
            }else{
                Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $zip -TimeoutSec 900
            }
        }
        if((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $digest){throw "SHA-256 校验失败。$file"}
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $folder=Join-Path $stage 'unpack'
        [IO.Compression.ZipFile]::ExtractToDirectory($zip,$folder)
        if($kind -eq 'python'){
            # A private, relative module path works even if the app folder uses non-ASCII characters.
            [IO.File]::AppendAllText((Join-Path $folder 'python313._pth'),[Environment]::NewLine+'..\..'+[Environment]::NewLine)
        }else{
            $folder=Join-Path $folder 'jdk21.0.13_1'
        }
        [IO.Directory]::Move($folder,$dest)
        Write-Host "已校验并安装 $kind"
    }finally{
        Clear-InstallStage $stage $runtime
    }
}

function Test-FactoryPython([string]$exe,[string[]]$options){
    if(![IO.File]::Exists($exe)){return $false}
    & $exe @options -I -B -X utf8 -c 'import sys;sys.exit(sys.version_info < (3,11) or sys.maxsize < 2**32)'
    return $LASTEXITCODE -eq 0
}

function Select-FactoryPython {
    $private=Join-Path $runtime 'python\python.exe'
    Assert-LocalPath $private
    if(!$PrivateRuntime -and ![IO.File]::Exists($private)){
        foreach($label in 'python.exe','py.exe'){
            $exe=Get-Command -Name $label -CommandType Application -ErrorAction SilentlyContinue |
                Where-Object {$_.Source -notlike '*\WindowsApps\*'} | Select-Object -First 1
            if(!$exe){continue}
            $options=@()
            if($label -eq 'py.exe'){$options=@('-3')}
            if(Test-FactoryPython $exe.Source $options){return @{exe=$exe.Source;options=$options}}
        }
    }
    if(![IO.File]::Exists($private)){Install-Runtime 'python'}
    if(!(Test-FactoryPython $private @())){throw '私有 Python 无法启动，请检查 x64 系统运行库。'}
    return @{exe=$private;options=@()}
}

function Test-FactoryJdk([string]$homePath){
    if(!$homePath -or ![IO.Path]::IsPathRooted($homePath) -or ![IO.Directory]::Exists($homePath)){return $false}
    foreach($part in 'bin\javac.exe','bin\java.exe','release'){
        if(![IO.File]::Exists((Join-Path $homePath $part))){return $false}
    }
    $release=[IO.File]::ReadAllText((Join-Path $homePath 'release'))
    return $release -match '(?m)^JAVA_VERSION="21(\.|")' -and $release -match '(?m)^OS_ARCH="(amd64|x86_64)"'
}

function Select-FactoryJdk {
    $private=Join-Path $runtime 'jdk21'
    Assert-LocalPath $private
    if(Test-FactoryJdk $private){return $private}
    if(!$PrivateRuntime){
        $candidates=@($env:JAVA_HOME)
        if($savedWorkshop -and [IO.Directory]::Exists($savedWorkshop)){$candidates+=Join-Path $savedWorkshop 'jdk21'}
        $compiler=Get-Command -Name javac.exe -CommandType Application -ErrorAction SilentlyContinue
        if($compiler){$candidates+=[IO.Directory]::GetParent($compiler.Source).Parent.FullName}
        foreach($vendor in 'Eclipse Adoptium','Java','Microsoft','Amazon Corretto'){
            $dir=Join-Path $env:ProgramFiles $vendor
            if([IO.Directory]::Exists($dir)){$candidates+=[IO.Directory]::GetDirectories($dir,'jdk*')}
        }
        foreach($jdk in $candidates){
            if(Test-FactoryJdk $jdk){return $jdk}
        }
    }
    Install-Runtime 'jdk21'
    if(!(Test-FactoryJdk $private)){throw 'JDK 21 校验失败。'}
    return $private
}

function Initialize-Factory {
    $exe=$python.exe
    $opt=$python.options
    Write-Host "[2/3] $exe"
    & $exe @opt -B -X utf8 -c 'import workbench,pathlib;workbench.Studio();from core.native_lib import checked_binary;from core.toolchain import wrapper_files;wrapper_files();checked_binary(pathlib.Path.cwd())'
    if($LASTEXITCODE -ne 0){throw '工作台、Gradle Wrapper 或原生库检查失败。'}
    if($WorkbenchOnly){Write-Host '[3/3] 仅安装工作台，跳过 JDK 与游戏依赖。';return}

    $cfg=Join-Path $Destination 'local.json'
    Assert-LocalPath $cfg
    if(![IO.File]::Exists($cfg)){
        $jdk=Select-FactoryJdk
        $json=@{jdk=$jdk}|ConvertTo-Json -Compress
        $temp=Join-Path $runtime ('jdk-'+[guid]::NewGuid().ToString('N')+'.tmp')
        [IO.File]::WriteAllText($temp,$json)
        [IO.File]::Move($temp,$cfg)
    }else{
        $existing=[IO.File]::ReadAllText($cfg)|ConvertFrom-Json
        $private=Join-Path $runtime 'jdk21'
        if(!$existing.workshop -and $existing.jdk -eq $private){
            Assert-LocalPath $private
            if(![IO.Directory]::Exists($private)){Install-Runtime 'jdk21'}
        }elseif($PrivateRuntime){
            throw '已存在其他 JDK 配置。请换用新目录安装私有环境。'
        }
    }
    Write-Host '[3/3] 检查构建环境'
    & $exe @opt -B -X utf8 factory.py doctor
    if($LASTEXITCODE -ne 0){throw "环境检查失败，已保留原配置。请检查 $cfg"}
    if($SkipSetup -or $Offline){Write-Host '已跳过游戏依赖下载。构建前请在工作台执行联网初始化。';return}
    $receipt=Join-Path $runtime 'setup-complete'
    Assert-LocalPath $receipt
    if([IO.File]::Exists($receipt) -and [IO.File]::Exists((Join-Path $runtime 'items-1.21.1.txt'))){
        Write-Host '已完成过示例测试。需要重新验证时，请使用工作台的联网初始化。'
        return
    }
    Write-Host '正在下载游戏依赖并执行日光薄荷 GameTest。首次运行可能需要数分钟。'
    & $exe @opt -B -X utf8 factory.py setup --online
    if($LASTEXITCODE -ne 0){throw '游戏依赖或构建测试失败。再次运行安装器可继续，也可以先用 -WorkbenchOnly 打开工作台。'}
    [IO.File]::WriteAllText($receipt,$version)
}

$savedWorkshop=$env:FACTORY_WORKSHOP
$savedCache=$env:GRADLE_USER_HOME
try{
    if(![Environment]::Is64BitOperatingSystem){throw '请使用 Windows x64。'}
    if(!$Destination){
        if([IO.File]::Exists((Join-Path $source $marker))){$Destination=$source}
        else{$Destination=Join-Path $env:LOCALAPPDATA "MC-ModFactory\$version"}
    }
    $Destination=[IO.Path]::GetFullPath($Destination).TrimEnd('\')
    if($Destination -notmatch '^[A-Za-z]:\\.+$' -or $Destination.StartsWith($source+'\',[StringComparison]::OrdinalIgnoreCase)){
        throw '请将目标设为工作台源码之外的独立本地目录。'
    }
    if($CacheDirectory){$CacheDirectory=[IO.Path]::GetFullPath($CacheDirectory)}
    Write-Host "[1/3] MC-ModFactory $version  $Destination"
    Install-Workbench
    $runtime=Join-Path $Destination '.local'
    $env:GRADLE_USER_HOME=Join-Path $runtime 'gradle'
    $env:FACTORY_WORKSHOP=$null
    $lock=Join-Path $runtime 'install.lock'
    Assert-LocalPath $lock
    Assert-LocalPath $env:GRADLE_USER_HOME
    Assert-LocalPath (Join-Path $Destination 'projects\sunmint\project.json')
    Assert-LocalPath (Join-Path $runtime 'items-1.21.1.txt')
    Push-Location -LiteralPath $Destination
    try{
        $handle=[IO.File]::Open($lock,'OpenOrCreate','ReadWrite','None')
        try{
            $python=Select-FactoryPython
            Initialize-Factory
        }finally{$handle.Dispose()}
        Write-Host "安装完成。下次可双击 $Destination\启动 MC-ModFactory.cmd"
        if(!$NoLaunch){
            $exe=$python.exe
            $opt=$python.options
            & $exe @opt -B -X utf8 workbench.py
            if($LASTEXITCODE -ne 0){throw '工作台运行失败。'}
        }
    }finally{Pop-Location}
} catch {
    [Console]::Error.WriteLine("安装未完成。$($_.Exception.Message)")
    exit 1
} finally {
    $env:FACTORY_WORKSHOP=$savedWorkshop
    $env:GRADLE_USER_HOME=$savedCache
}
