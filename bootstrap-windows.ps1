# bootstrap-windows.ps1 - 没有 Python 3.8+ 时自动准备便携运行时
#
# 由 run-windows.cmd 在找不到任何 Python 时调用。
# 行为：
#   1. 如果 env-check\.runtime\python 已可用，直接复用它；
#   2. 否则从 python.org（失败时用 npmmirror）下载官方 embeddable Python；
#   3. 校验 python.exe 的 Authenticode 签名（Python Software Foundation）；
#   4. 解压到 env-check\.runtime\python，并从 PyPI 镜像安装 pip；
#   5. 只在这个进程及子进程里把便携 Python 放到 PATH 前面，运行完整版 env_check.py。
#
# 不写系统目录、不改系统 PATH、不写注册表；退出码 42 表示“未能自动准备好 Python”，
# 由 run-windows.cmd 回退到无 Python 的 PowerShell 快速版。
# 本文件需保存为 UTF-8 with BOM，Windows PowerShell 5.1 才能正确读取中文。

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
} catch { }

$scriptDir = $PSScriptRoot
$runtimeRoot = Join-Path $scriptDir '.runtime'
$pythonDir = Join-Path $runtimeRoot 'python'
$downloadsDir = Join-Path $runtimeRoot 'downloads'
$pythonExe = Join-Path $pythonDir 'python.exe'
$pythonVersion = '3.12.10'
$noNetwork = $args -contains '--no-network'
$autoInstallDisabled = -not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable('ENV_CHECK_NO_AUTO_INSTALL'))

function Test-PythonExe {
    param([string]$Exe)
    if (-not (Test-Path -LiteralPath $Exe)) { return $false }
    try {
        & $Exe -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)" *> $null
        return ($LASTEXITCODE -eq 0)
    }
    catch { return $false }
}

function Test-Signature {
    param([string]$Exe)
    try {
        $sig = Get-AuthenticodeSignature -LiteralPath $Exe
        return ($sig.Status -eq 'Valid' -and [string]$sig.SignerCertificate.Subject -match 'Python Software Foundation')
    }
    catch { return $false }
}

function Invoke-Download {
    param([string[]]$Urls, [string]$Destination, [int]$TimeoutSec = 180, [switch]$SkipHeadProbe)
    $parent = Split-Path -Parent $Destination
    if ($parent) { [void][IO.Directory]::CreateDirectory($parent) }
    foreach ($url in $Urls) {
        $part = $Destination + '.part'
        try {
            # 先做短超时 HEAD，跳过不可达的源，避免在坏网络上等几分钟。
            # 已经成功访问过同一镜像的 pip 索引时，可以直接下载 wheel。
            $reachable = [bool]$SkipHeadProbe
            if (-not $reachable) {
                try {
                    $head = Invoke-WebRequest -Uri $url -Method Head -UseBasicParsing -TimeoutSec 8
                    if ($head.StatusCode -ge 200 -and $head.StatusCode -lt 400) { $reachable = $true }
                } catch { $reachable = $false }
            }
            if (-not $reachable) { continue }
            Write-Host ('  下载：' + $url)
            Invoke-WebRequest -Uri $url -OutFile $part -UseBasicParsing -TimeoutSec $TimeoutSec
            if ((Test-Path -LiteralPath $part) -and ((Get-Item -LiteralPath $part).Length -gt 0)) {
                Move-Item -LiteralPath $part -Destination $Destination -Force
                return $true
            }
        }
        catch {
            Write-Host ('  下载失败：' + $_.Exception.Message)
        }
        finally {
            if (Test-Path -LiteralPath $part) { Remove-Item -LiteralPath $part -Force -ErrorAction SilentlyContinue }
        }
    }
    return $false
}

function Get-PipWheel {
    $indexes = @(
        'https://pypi.tuna.tsinghua.edu.cn/simple/pip/',
        'https://mirrors.aliyun.com/pypi/simple/pip/',
        'https://pypi.org/simple/pip/'
    )
    foreach ($index in $indexes) {
        try {
            Write-Host ('  读取 pip 包索引：' + $index)
            $page = Invoke-WebRequest -Uri $index -UseBasicParsing -TimeoutSec 20
            $links = [regex]::Matches($page.Content, 'href="([^"]*?pip-(\d+(?:\.\d+)*)-py3-none-any\.whl)([^"]*)"')
            $candidates = @()
            foreach ($link in $links) {
                if ($link.Groups[2].Value -notmatch '(?i)(a|b|rc|dev)\d') { $candidates += $link }
            }
            if ($candidates.Count -eq 0) { continue }
            $best = $candidates | Sort-Object { [version]$_.Groups[2].Value } | Select-Object -Last 1
            $href = $best.Groups[1].Value
            $wheelUrl = [Uri]::new([Uri]$index, $href).AbsoluteUri
            $fileName = [IO.Path]::GetFileName([Uri]::UnescapeDataString(([Uri]$wheelUrl).AbsolutePath))
            $wheelPath = Join-Path $downloadsDir $fileName
            if (Test-Path -LiteralPath $wheelPath) { return $wheelPath }
            if (Invoke-Download -Urls @($wheelUrl) -Destination $wheelPath -TimeoutSec 120 -SkipHeadProbe) { return $wheelPath }
        }
        catch {
            Write-Host ('  pip 索引失败：' + $_.Exception.Message)
        }
    }
    return $null
}

function Install-Pip {
    # 只依赖 python -m pip：便携运行时迁移位置后 Scripts\pip.exe 内嵌的旧绝对路径会失效。
    if (Test-PythonExe $pythonExe) {
        try {
            & $pythonExe -m pip --version *> $null
            if ($LASTEXITCODE -eq 0) { return $true }
        } catch { }
    }
    Write-Host '  正在把 pip 安装到便携 Python（不写入系统目录）...'
    [void][IO.Directory]::CreateDirectory((Join-Path $pythonDir 'Lib\site-packages'))
    $wheel = Get-PipWheel
    if (-not $wheel) { return $false }
    try {
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $sitePackages = Join-Path $pythonDir 'Lib\site-packages'
        $archive = [IO.Compression.ZipFile]::OpenRead($wheel)
        try {
            foreach ($entry in $archive.Entries) {
                $dest = Join-Path $sitePackages $entry.FullName
                if ($entry.FullName.EndsWith('/')) {
                    [void][IO.Directory]::CreateDirectory($dest)
                }
                else {
                    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dest))
                    [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $dest, $true)
                }
            }
        }
        finally { $archive.Dispose() }
        & $pythonExe -m pip --version *> $null
        if ($LASTEXITCODE -ne 0) { return $false }
        & $pythonExe -m pip install --no-index --no-deps --force-reinstall $wheel --no-warn-script-location --disable-pip-version-check *> $null
        & $pythonExe -m pip --version *> $null
        if ($LASTEXITCODE -eq 0) { return $true }
    }
    catch {
        Write-Host ('  pip 安装失败：' + $_.Exception.Message)
    }
    return $false
}

$cachedRuntimeReady = (Test-Path -LiteralPath $pythonExe) -and (Test-Signature $pythonExe) -and (Test-PythonExe $pythonExe)
if ($cachedRuntimeReady) {
    Write-Host ('使用已缓存的便携 Python：' + $pythonDir)
}
else {
    if ($noNetwork) {
        Write-Host '未找到 Python 3.8+，且指定了 --no-network，无法下载便携运行时。'
        exit 42
    }
    if ($autoInstallDisabled) {
        Write-Host '未找到 Python 3.8+；已通过 ENV_CHECK_NO_AUTO_INSTALL 禁用自动下载。'
        exit 42
    }
    $archRaw = [string]$env:PROCESSOR_ARCHITECTURE
    if ($env:PROCESSOR_ARCHITEW6432) { $archRaw = [string]$env:PROCESSOR_ARCHITEW6432 }
    $arch = switch ($archRaw.ToUpperInvariant()) {
        'AMD64' { 'amd64' }
        'ARM64' { 'arm64' }
        'X86' { 'win32' }
        default { 'amd64' }
    }
    $zipName = 'python-' + $pythonVersion + '-embed-' + $arch + '.zip'
    $urls = @(
        ('https://www.python.org/ftp/python/' + $pythonVersion + '/' + $zipName),
        ('https://registry.npmmirror.com/-/binary/python/' + $pythonVersion + '/' + $zipName),
        ('https://mirrors.huaweicloud.com/python/' + $pythonVersion + '/' + $zipName)
    )
    Write-Host ''
    Write-Host '未找到 Python 3.8+，正在把便携运行时下载到工具目录：'
    Write-Host ('  ' + $pythonDir)
    Write-Host '（不会写系统目录、不会修改系统 PATH；失败时会改用无 Python 快速版。）'
    [void][IO.Directory]::CreateDirectory($downloadsDir)
    $zipPath = Join-Path $downloadsDir $zipName
    if (-not (Test-Path -LiteralPath $zipPath)) {
        if (-not (Invoke-Download -Urls $urls -Destination $zipPath -TimeoutSec 240)) {
            Write-Host 'Python 便携运行时下载失败：python.org 和镜像均不可达。'
            exit 42
        }
    }
    $stagingDir = $pythonDir + '.staging'
    if (Test-Path -LiteralPath $stagingDir) { Remove-Item -LiteralPath $stagingDir -Recurse -Force }
    try {
        Expand-Archive -LiteralPath $zipPath -DestinationPath $stagingDir -Force
    }
    catch {
        Write-Host ('无法解压 Python 运行时：' + $_.Exception.Message)
        if (Test-Path -LiteralPath $zipPath) { Remove-Item -LiteralPath $zipPath -Force -ErrorAction SilentlyContinue }
        exit 42
    }
    if (Test-Path -LiteralPath $pythonDir) { Remove-Item -LiteralPath $pythonDir -Recurse -Force }
    Move-Item -LiteralPath $stagingDir -Destination $pythonDir
    # embeddable 包默认不导入 site、不创建 site-packages；打开后才能安装 pip。
    $pth = Get-ChildItem -LiteralPath $pythonDir -Filter 'python*._pth' | Select-Object -First 1
    if ($pth) {
        $pthContent = Get-Content -LiteralPath $pth.FullName -Raw
        $pthContent = $pthContent -replace '(?m)^#\s*import site\s*$', 'import site'
        if ($pthContent -notmatch '(?m)^import site\s*$') { $pthContent += "`r`nimport site`r`n" }
        Set-Content -LiteralPath $pth.FullName -Value $pthContent -Encoding ascii -NoNewline
    }
    [void][IO.Directory]::CreateDirectory((Join-Path $pythonDir 'Lib\site-packages'))
    if (-not (Test-Signature $pythonExe)) {
        Write-Host '便携 Python 的 Authenticode 签名校验失败，拒绝运行。'
        exit 42
    }
    if (-not (Test-PythonExe $pythonExe)) {
        Write-Host '下载的 Python 无法运行或版本低于 3.8，将改用无 Python 快速版。'
        exit 42
    }
    Write-Host ('便携 Python 已就绪（官方 embeddable Python ' + $pythonVersion + '）。')
}

if (-not $noNetwork -and -not $autoInstallDisabled) {
    if (-not (Install-Pip)) {
        Write-Host '提示：pip 自动安装未成功；Python 本体已验证，将先输出完整版体检报告。'
    }
}

$env:PATH = $pythonDir + ';' + (Join-Path $pythonDir 'Scripts') + ';' + $env:PATH
$env:PYTHONUTF8 = '1'
Write-Host '使用便携 Python 运行完整版环境体检...'
Write-Host ''
try {
    & $pythonExe (Join-Path $scriptDir 'env_check.py') @args
    exit $LASTEXITCODE
}
catch {
    Write-Host ('完整版体检启动失败：' + $_.Exception.Message)
    exit 42
}
