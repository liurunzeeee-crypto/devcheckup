# fallback-windows.ps1 - 无 Python 时的 Windows 快速体检（Windows PowerShell 5.1+）
#
# 由 run-windows.cmd 在找不到 Python 3.8+ 时自动调用。
# 只读检测，不安装软件；不执行版本命令、不做网络探测。
# 生成 env-report.json / env-report.md / env-report.html 的简化版。
# 注意：本文件需以 UTF-8 with BOM 保存，Windows PowerShell 5.1 才能正确读取中文。

$ErrorActionPreference = 'Stop'
$script:FallbackVersion = '1.2.0-fallback'
$script:ShowIdentity = $false
$script:Lang = 'zh'
$script:Label = ''
$script:OutputDirArg = ''
$script:FailOnUnready = $false
$script:Verbose = $false
$script:IgnoredArgs = @()

# 脚本不声明 param()，这样 --no-network 这类 GNU 风格参数会进入 $args，而不会被
# PowerShell 当成未知命名参数而报错。
for ($i = 0; $i -lt $args.Count; $i++) {
    $arg = [string]$args[$i]
    if ($arg -eq '--output-dir' -and ($i + 1) -lt $args.Count) {
        $i++
        $script:OutputDirArg = [string]$args[$i]
    }
    elseif ($arg -eq '--label' -and ($i + 1) -lt $args.Count) {
        $i++
        $script:Label = [string]$args[$i]
    }
    elseif ($arg -eq '--show-identity') {
        $script:ShowIdentity = $true
    }
    elseif ($arg -eq '--fail-on-unready') {
        $script:FailOnUnready = $true
    }
    elseif ($arg -eq '--verbose' -or $arg -eq '-v') {
        $script:Verbose = $true
    }
    elseif ($arg -eq '--lang' -and ($i + 1) -lt $args.Count) {
        $i++
        if ([string]$args[$i] -eq 'en') { $script:Lang = 'en' } else { $script:Lang = 'zh' }
    }
    elseif ($arg.StartsWith('--lang=')) {
        if ($arg.Substring(7) -eq 'en') { $script:Lang = 'en' } else { $script:Lang = 'zh' }
    }
    elseif ($arg -eq '--no-network') {
        # 快速版本就不做外网探测，此参数自然兼容。
    }
    else {
        $script:IgnoredArgs += $arg
    }
}

function ConvertTo-SafeText {
    param([object]$Value, [int]$Limit = 200)
    if ($null -eq $Value) { return '' }
    $s = [string]$Value
    $s = [regex]::Replace($s, '\x1B\[[0-?]*[ -/]*[@-~]', '')
    $s = $s -replace '[\r\n\t]+', ' '
    $s = [regex]::Replace($s, '[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '')
    $s = ($s -replace '\s+', ' ').Trim()
    if ($s.Length -gt $Limit) {
        if ($Limit -le 1) { return $s.Substring(0, [Math]::Max(0, $Limit)) }
        $s = $s.Substring(0, $Limit - 1) + '…'
    }
    return $s
}

function ConvertTo-ShortPath {
    param([string]$Path)
    if ([string]::IsNullOrWhiteSpace($Path)) { return '' }
    $p = $Path
    $homePath = [Environment]::GetFolderPath('UserProfile')
    if ($homePath -and $homePath.Length -gt 1 -and $p.StartsWith($homePath, [StringComparison]::OrdinalIgnoreCase)) {
        if ($p.Length -eq $homePath.Length) { return '~' }
        $next = $p.Substring($homePath.Length, 1)
        if ($next -eq '\' -or $next -eq '/') { return '~' + $p.Substring($homePath.Length) }
    }
    return [regex]::Replace($p, '^([A-Za-z]:\\Users\\)[^\\]+', '$1~')
}

function ConvertTo-HtmlText {
    param([object]$Value)
    $s = if ($null -eq $Value) { '' } else { [string]$Value }
    return $s.Replace('&', '&amp;').Replace('<', '&lt;').Replace('>', '&gt;').Replace('"', '&quot;').Replace("'", '&#39;')
}

function ConvertTo-MarkdownCell {
    param([object]$Value)
    $s = if ($null -eq $Value) { '' } else { [string]$Value }
    return ($s -replace '[\r\n]+', ' ').Replace('|', '\|').Trim()
}

function Get-CommandPath {
    param([string]$Name)
    try {
        $cmd = Get-Command -Name $Name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($cmd -and $cmd.Source) { return [string]$cmd.Source }
    }
    catch { }
    return $null
}

function Test-IsAdmin {
    try {
        $principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
        return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    }
    catch { return $false }
}

function Get-CimSafe {
    param([string]$ClassName)
    try { return @(Get-CimInstance -ClassName $ClassName -ErrorAction Stop) }
    catch { return @() }
}

function Get-StatusLabel {
    param([string]$Status)
    switch ($Status) {
        'ready' { return '已就绪' }
        'attention' { return '基本就绪' }
        'not_ready' { return '待补齐' }
        'ok' { return '就绪' }
        'warn' { return '需确认' }
        'missing' { return '未检测到' }
        default { return $Status }
    }
}

function New-Requirement {
    param(
        [string]$Label,
        [string]$Status,
        [string]$Detail,
        [string]$Hint,
        [string]$Purpose,
        [bool]$Required = $true
    )
    return [PSCustomObject]@{
        label = $Label; required = $Required; status = $Status;
        detail = $Detail; hint = $Hint; purpose = $Purpose
    }
}

function Get-AppHits {
    param([object[]]$Apps, [string[]]$Categories)
    $hits = @()
    if (-not $Categories -or $Categories.Count -eq 0) { return $hits }
    foreach ($app in $Apps) {
        $matched = $false
        foreach ($cat in $Categories) {
            if ($app.categories -contains $cat) { $matched = $true; break }
        }
        if ($matched) { $hits += $app }
    }
    return $hits
}

function Get-AnyRequirementResult {
    param(
        [string]$Label,
        [string[]]$AnyTools,
        [string[]]$AnyApps,
        [object[]]$Tools,
        [object[]]$Apps,
        [bool]$Required,
        [string]$Purpose,
        [string]$Hint
    )
    $hits = @()
    if ($AnyTools) {
        foreach ($id in $AnyTools) {
            $found = @($Tools | Where-Object { $_.id -eq $id -and $_.present })
            if ($found.Count -gt 0) { $hits += $found[0] }
        }
    }
    if ($hits.Count -gt 0) {
        $names = @($hits | Select-Object -First 3 | ForEach-Object { $_.name })
        $detail = '已找到命令：' + ($names -join '、')
        return New-Requirement $Label 'ok' $detail $Hint $Purpose $Required
    }
    $appHits = @(Get-AppHits $Apps $AnyApps)
    if ($appHits.Count -gt 0) {
        $names = @($appHits | Select-Object -First 3 | ForEach-Object { $_.name })
        $detail = '已安装应用：' + ($names -join '、')
        return New-Requirement $Label 'ok' $detail $Hint $Purpose $Required
    }
    if ($AnyApps -and $AnyApps.Count -gt 0) {
        $detail = '未在 PATH 或已安装应用列表中找到'
    }
    else {
        $detail = '未在 PATH 中找到'
    }
    return New-Requirement $Label 'missing' $detail $Hint $Purpose $Required
}

function Get-AiAccessResult {
    param(
        [object[]]$ConfiguredKeys,
        [object[]]$Tools,
        [object[]]$Apps,
        [string]$Purpose,
        [string]$Hint
    )
    $hasClient = $false
    foreach ($tool in $Tools) {
        if ($tool.present -and $tool.category -eq 'AI 工具') { $hasClient = $true; break }
    }
    if (-not $hasClient) {
        foreach ($app in $Apps) {
            if ($app.categories -contains 'AI 工具') { $hasClient = $true; break }
        }
    }
    if ($ConfiguredKeys.Count -gt 0) {
        $names = @($ConfiguredKeys | Select-Object -First 4 | ForEach-Object { $_.name })
        $detail = '已配置环境变量：' + ($names -join '、')
        return New-Requirement '模型访问方式' 'ok' $detail $Hint $Purpose $true
    }
    if ($hasClient) {
        $detail = '已发现 AI 客户端，但登录状态无法自动验证；未检测到常见 API Key 环境变量'
        return New-Requirement '模型访问方式' 'warn' $detail $Hint $Purpose $true
    }
    $detail = '未检测到常见 API Key 环境变量，也未发现 AI 客户端'
    return New-Requirement '模型访问方式' 'missing' $detail $Hint $Purpose $true
}

function New-ProfileResult {
    param(
        [string]$Id, [string]$Title, [string]$Summary, [object[]]$Requirements
    )
    $requiredItems = @($Requirements | Where-Object { $_.required })
    $passed = @($requiredItems | Where-Object { $_.status -eq 'ok' }).Count
    $warn = @($requiredItems | Where-Object { $_.status -eq 'warn' }).Count
    $missing = @($requiredItems | Where-Object { $_.status -eq 'missing' }).Count
    if ($missing -gt 0) { $status = 'not_ready' }
    elseif ($warn -gt 0) { $status = 'attention' }
    else { $status = 'ready' }
    return [PSCustomObject]@{
        id = $Id; title = $Title; summary = $Summary; status = $status;
        required_total = $requiredItems.Count; required_passed = $passed;
        required_warn = $warn; required_missing = $missing;
        requirements = @($Requirements)
    }
}

try {
    $started = Get-Date
    $stopwatch = [Diagnostics.Stopwatch]::StartNew()
    $currentDir = (Get-Location).Path
    $cleanLabel = ConvertTo-SafeText $script:Label 60

    # ---- 系统信息 -----------------------------------------------------------
    $os = $null
    try { $os = Get-CimInstance -ClassName Win32_OperatingSystem -ErrorAction Stop } catch { }
    $cpu = $null
    try { $cpu = Get-CimInstance -ClassName Win32_Processor -ErrorAction Stop | Select-Object -First 1 } catch { }
    $gpuItems = @(Get-CimSafe 'Win32_VideoController')
    $osName = 'Microsoft Windows'
    $osVersion = ''
    $osBuild = ''
    $totalMb = $null
    $availableMb = $null
    if ($os) {
        $osName = ConvertTo-SafeText $os.Caption 100
        $osVersion = ConvertTo-SafeText ([string]$os.Version) 60
        $osBuild = ConvertTo-SafeText ([string]$os.BuildNumber) 30
        if ($os.TotalVisibleMemorySize) { $totalMb = [int]([double]$os.TotalVisibleMemorySize / 1024) }
        if ($os.FreePhysicalMemory) { $availableMb = [int]([double]$os.FreePhysicalMemory / 1024) }
    }
    $machine = [Environment]::MachineName
    $currentUser = [Environment]::UserName
    if ($script:ShowIdentity) {
        $identity = [PSCustomObject]@{ hostname = $machine; username = $currentUser; redacted = $false }
    }
    else {
        $identity = [PSCustomObject]@{ hostname = $null; username = $null; redacted = $true }
    }
    $cpuName = if ($cpu -and $cpu.Name) { ConvertTo-SafeText $cpu.Name 120 } else { [string]$env:PROCESSOR_IDENTIFIER }
    $logicalCores = if ($cpu -and $cpu.NumberOfLogicalProcessors) { [int]$cpu.NumberOfLogicalProcessors } else { [Environment]::ProcessorCount }
    $drives = @()
    $roots = @()
    if ($env:SystemDrive) { $roots += ($env:SystemDrive.TrimEnd('\') + '\') }
    try {
        $cwdRoot = [IO.Path]::GetPathRoot($currentDir)
        if ($cwdRoot -and ($roots -notcontains $cwdRoot)) { $roots += $cwdRoot }
    } catch { }
    $seenDrives = @{}
    foreach ($root in $roots) {
        if ($seenDrives.ContainsKey($root.ToLowerInvariant())) { continue }
        $seenDrives[$root.ToLowerInvariant()] = $true
        try {
            $driveInfo = New-Object System.IO.DriveInfo($root)
            if ($driveInfo.IsReady -and $driveInfo.TotalSize -gt 0) {
                $label = if ($root -eq ($env:SystemDrive.TrimEnd('\') + '\')) { '系统盘' } else { '当前目录' }
                $used = (1 - ($driveInfo.AvailableFreeSpace / $driveInfo.TotalSize)) * 100
                $drives += [PSCustomObject]@{
                    label = $label
                    total_mb = [int][Math]::Round($driveInfo.TotalSize / 1MB)
                    free_mb = [int][Math]::Round($driveInfo.AvailableFreeSpace / 1MB)
                    used_percent = [Math]::Round($used, 1)
                }
            }
        } catch { }
    }
    $gpus = @()
    foreach ($gpu in $gpuItems) {
        if ($gpu.Name) {
            $memMb = $null
            if ($gpu.AdapterRAM -and [double]$gpu.AdapterRAM -gt 0) { $memMb = [int][Math]::Round([double]$gpu.AdapterRAM / 1MB) }
            $gpus += [PSCustomObject]@{ name = ConvertTo-SafeText $gpu.Name 100; memory_mb = $memMb; driver = $null }
        }
    }
    $culture = ''
    try { $culture = [Globalization.CultureInfo]::CurrentCulture.Name } catch { $culture = '' }
    $encodingName = ''
    try { $encodingName = [Console]::OutputEncoding.WebName } catch { $encodingName = '' }
    $tzName = ''
    try { $tzName = [TimeZoneInfo]::Local.DisplayName } catch { $tzName = '' }
    $terminalName = '未识别'
    if ($env:WT_SESSION) { $terminalName = 'Windows Terminal' }
    elseif ($env:TERM_PROGRAM) { $terminalName = ConvertTo-SafeText $env:TERM_PROGRAM 50 }
    $psVersion = $PSVersionTable.PSVersion.ToString()
    $isAdmin = Test-IsAdmin
    $systemInfo = [ordered]@{
        os = [ordered]@{
            family = 'Windows'; name = $osName; version = $osVersion; build = $osBuild;
            kernel = $osVersion; architecture = [string]$env:PROCESSOR_ARCHITECTURE;
            bits = $(if ([Environment]::Is64BitOperatingSystem) { 64 } else { 32 })
        };
        identity = $identity; is_admin = $isAdmin; is_wsl = $false; is_container = $false;
        cpu = [ordered]@{ model = $cpuName; logical_cores = $logicalCores };
        memory = [ordered]@{ total_mb = $totalMb; available_mb = $availableMb };
        disks = @($drives); gpus = @($gpus);
        locale = $culture; encoding = $encodingName; fs_encoding = $encodingName;
        timezone = $tzName; shell = 'powershell.exe'; terminal = $terminalName;
        powershell = $psVersion
    }

    # ---- 工具检测（只定位命令，不执行 --version，避免卡住） -----------------
    $toolLines = @'
git|Git|版本控制|git|2.30
gh|GitHub CLI|版本控制|gh|
curl|curl|网络工具|curl|
ssh|OpenSSH 客户端|网络工具|ssh|
winget|WinGet|系统包管理器|winget|
choco|Chocolatey|系统包管理器|choco|
scoop|Scoop|系统包管理器|scoop|
python|Python（python）|Python 工具|python|3.10
python3|Python（python3）|Python 工具|python3|3.10
py|Python 启动器（py）|Python 工具|py|3.10
pip|pip|Python 工具|pip|23.0
pip3|pip3|Python 工具|pip3|23.0
uv|uv|Python 工具|uv|0.4
poetry|Poetry|Python 工具|poetry|
conda|Conda|Python 工具|conda|
node|Node.js|网页与 Node.js|node|20.0
npm|npm|网页与 Node.js|npm|9.0
pnpm|pnpm|网页与 Node.js|pnpm|8.0
yarn|Yarn|网页与 Node.js|yarn|1.22
bun|Bun|网页与 Node.js|bun|1.1
corepack|Corepack|网页与 Node.js|corepack|
java|Java|编程语言与运行时|java|17
javac|javac|编程语言与运行时|javac|
go|Go|编程语言与运行时|go|1.20
rustc|Rust 编译器|编程语言与运行时|rustc|1.70
cargo|Cargo|编程语言与运行时|cargo|
dotnet|.NET SDK|编程语言与运行时|dotnet|8.0
php|PHP|编程语言与运行时|php|
composer|Composer|编程语言与运行时|composer|
ruby|Ruby|编程语言与运行时|ruby|
gcc|GCC|构建与编译|gcc|
g++|G++|构建与编译|g++|
clang|Clang|构建与编译|clang|
make|Make|构建与编译|make|
cmake|CMake|构建与编译|cmake|
docker|Docker CLI|容器与虚拟化|docker|20.10
podman|Podman|容器与虚拟化|podman|
kubectl|kubectl|容器与虚拟化|kubectl|
code|VS Code CLI|编辑器|code
cursor|Cursor|编辑器|cursor
windsurf|Windsurf|编辑器|windsurf
zed|Zed|编辑器|zed
ollama|Ollama|AI 工具|ollama
claude|Claude Code|AI 工具|claude,claude.exe
codex|OpenAI Codex CLI|AI 工具|codex,codex.cmd
gemini|Gemini CLI|AI 工具|gemini,gemini.cmd
opencode|OpenCode|AI 工具|opencode,opencode.exe
aider|Aider|AI 工具|aider
dsh|DeepSeek Harness CLI|AI 工具|dsh,dsh.cmd
qwen|Qwen Code|AI 工具|qwen,qwen.cmd
cursor-agent|Cursor Agent|AI 工具|cursor-agent,cursor-agent.cmd
copilot|GitHub Copilot CLI|AI 工具|copilot
'@
    $tools = @()
    foreach ($line in ($toolLines -split "`r?`n")) {
        if (-not $line.Trim()) { continue }
        $parts = $line.Split('|')
        if ($parts.Count -lt 5) { continue }
        $id = $parts[0]; $name = $parts[1]; $category = $parts[2]; $commands = $parts[3].Split(','); $minVersion = $parts[4]
        $foundPath = $null
        foreach ($command in $commands) {
            $candidate = Get-CommandPath $command
            if (-not $candidate) { continue }
            # WindowsApps 里可能有 Microsoft Store 的 python/py 占位别名；快速版没有
            # 执行版本命令来验证，宁可当作未安装，避免把商店占位当成已装 Python。
            if ($command -match '^(python3?|py)(\.exe)?$' -and $candidate -match '\\WindowsApps\\') { continue }
            $foundPath = $candidate
            break
        }
        $present = [bool]$foundPath
        $note = if ($present) { '已定位命令；快速版未执行版本探测' } else { '未在 PATH 中找到' }
        $tools += [PSCustomObject]@{
            id = $id; name = $name; category = $category; present = $present;
            path = $(if ($present) { ConvertTo-ShortPath $foundPath } else { $null });
            version = $null; min_version = $(if ($minVersion) { $minVersion } else { $null });
            version_ok = $null; note = $note
        }
    }

    # ---- 相关已安装应用（只匹配开发相关名称） -------------------------------
    $appPatterns = [ordered]@{
        '浏览器' = 'google chrome|mozilla firefox|microsoft edge|brave browser|chromium|opera browser|vivaldi'
        '编辑器' = 'visual studio code|^cursor\b|windsurf|^zed\b|notepad\+\+|pycharm|intellij idea|webstorm|phpstorm|goland|rider\b|clion|datagrip|sublime text|neovim|\bemacs\b|microsoft visual studio'
        'AI 工具' = 'ollama|lm studio|claude|chatgpt|cherry studio|chatbox|^jan(\s|$)|github copilot|windsurf|^cursor\b|continue|cline|roo code|kilo code|codex|opencode|aider|dify|anythingllm|open webui|msty|gpt4all|kobold'
        '版本控制' = '^git(\s|$)|tortoisegit|github cli'
        '容器与虚拟化' = 'docker desktop|podman desktop|rancher desktop|virtualbox|vmware workstation|hyper-v'
        '运行时' = 'node\.js|^python\s|python \d|openjdk|^java\s|^php\b|^ruby\b|microsoft \.net|\.net (runtime|sdk|host)|dotnet sdk|go programming'
        '终端' = 'windows terminal|mobaxterm|putty|tabby|wezterm|alacritty|kitty terminal'
        '数据库' = 'mysql|postgresql|pgadmin|dbeaver|microsoft sql server|sqlite|mongodb compass|redis insight'
    }
    $appIgnorePattern = 'webview2|redistributable|language pack|hotfix|security update|^update for|microsoft edge update|visual studio installer|build tools|python launcher|microsoft visual c\+\+|sdk$|documentation'
    $uninstallPaths = @(
        'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*',
        'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
        'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*'
    )
    $appRows = @()
    $seenApps = @{}
    foreach ($regPath in $uninstallPaths) {
        $items = @()
        try { $items = @(Get-ItemProperty -Path $regPath -ErrorAction SilentlyContinue) } catch { $items = @() }
        foreach ($item in $items) {
            if (-not $item.DisplayName) { continue }
            $displayName = ConvertTo-SafeText $item.DisplayName 80
            if (-not $displayName) { continue }
            $key = $displayName.ToLowerInvariant()
            if ($seenApps.ContainsKey($key)) { continue }
            if ($item.SystemComponent -eq 1 -or $item.ParentKeyName) { continue }
            if ([string]$item.ReleaseType -match 'update|hotfix|security') { continue }
            if ($displayName -match $appIgnorePattern) { continue }
            $categories = @()
            foreach ($cat in $appPatterns.Keys) {
                if ($displayName -match $appPatterns[$cat]) { $categories += $cat }
            }
            if ($categories.Count -eq 0) { continue }
            $version = ''
            if ($item.DisplayVersion) { $version = ConvertTo-SafeText $item.DisplayVersion 40 }
            $seenApps[$key] = $true
            $appRows += [PSCustomObject]@{ name = $displayName; version = $version; categories = @($categories) }
        }
    }
    $appRows = @($appRows | Sort-Object @{ Expression = { $_.name.ToLowerInvariant() } })
    if ($appRows.Count -gt 80) { $appRows = @($appRows[0..79]) }

    # ---- 环境变量：只记录变量名是否存在，绝不读取进报告的值 -----------------
    $aiKeyDefs = @(
        @{ vendor = 'OpenAI'; name = 'OPENAI_API_KEY' },
        @{ vendor = 'Anthropic'; name = 'ANTHROPIC_API_KEY' },
        @{ vendor = 'Google Gemini'; name = 'GEMINI_API_KEY' },
        @{ vendor = 'Google（通用）'; name = 'GOOGLE_API_KEY' },
        @{ vendor = 'DeepSeek'; name = 'DEEPSEEK_API_KEY' },
        @{ vendor = 'OpenRouter'; name = 'OPENROUTER_API_KEY' },
        @{ vendor = 'xAI'; name = 'XAI_API_KEY' },
        @{ vendor = 'Groq'; name = 'GROQ_API_KEY' },
        @{ vendor = 'Mistral'; name = 'MISTRAL_API_KEY' },
        @{ vendor = 'Azure OpenAI'; name = 'AZURE_OPENAI_API_KEY' },
        @{ vendor = '阿里云百炼 / DashScope'; name = 'DASHSCOPE_API_KEY' },
        @{ vendor = '月之暗面 / Kimi'; name = 'MOONSHOT_API_KEY' },
        @{ vendor = '智谱 AI'; name = 'ZHIPU_API_KEY' },
        @{ vendor = '硅基流动'; name = 'SILICONFLOW_API_KEY' },
        @{ vendor = '火山方舟'; name = 'ARK_API_KEY' },
        @{ vendor = 'MiniMax'; name = 'MINIMAX_API_KEY' }
    )
    $configuredKeys = @()
    foreach ($keyDef in $aiKeyDefs) {
        $value = [Environment]::GetEnvironmentVariable($keyDef.name)
        if ($value -and $value.Trim().Length -gt 0) {
            $configuredKeys += [PSCustomObject]@{ vendor = $keyDef.vendor; name = $keyDef.name }
        }
    }
    $proxyEnvNames = @()
    foreach ($name in @('HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY', 'NO_PROXY')) {
        $value = [Environment]::GetEnvironmentVariable($name)
        if ($value -and $value.Trim().Length -gt 0) { $proxyEnvNames += $name }
    }
    $mirrorEnvNames = @()
    foreach ($name in @('NPM_CONFIG_REGISTRY', 'PIP_INDEX_URL', 'UV_INDEX_URL', 'GOPROXY')) {
        $value = [Environment]::GetEnvironmentVariable($name)
        if ($value -and $value.Trim().Length -gt 0) { $mirrorEnvNames += $name }
    }

    # ---- 适配判定（与完整体检的三个方向保持一致的精简必需项） ---------------
    $editorTools = @('code', 'cursor', 'windsurf', 'zed')
    $webReqs = @(
        (Get-AnyRequirementResult 'Node.js 运行时' @('node') @() $tools $appRows $true '运行前端工具链和开发服务器' '安装 Node.js LTS：https://nodejs.org/ 。'),
        (Get-AnyRequirementResult 'JavaScript 包管理器' @('npm', 'pnpm', 'yarn', 'bun') @() $tools $appRows $true '安装项目依赖' '安装 Node.js LTS 通常会附带 npm。'),
        (Get-AnyRequirementResult '现代浏览器' @() @('浏览器') $tools $appRows $true '验证页面并运行开发者工具' '安装 Chrome、Edge、Firefox 或 Brave 任一即可。'),
        (Get-AnyRequirementResult 'Git 版本控制' @('git') @() $tools $appRows $true '保存版本并配合 AI 编程' '安装 Git：https://git-scm.com/downloads 。'),
        (Get-AnyRequirementResult '代码编辑器或 IDE' $editorTools @('编辑器') $tools $appRows $false '日常编写与调试代码' '推荐 VS Code：https://code.visualstudio.com/ 。')
    )
    $pythonReqs = @(
        (Get-AnyRequirementResult 'Python 运行时（≥3.10）' @('python', 'python3', 'py') @() $tools $appRows $true '运行程序和工具脚本' '安装 Python 3.10+：https://www.python.org/downloads/ 。安装时勾选 Add python.exe to PATH。'),
        (Get-AnyRequirementResult 'Python 包管理工具' @('pip', 'pip3', 'uv', 'poetry', 'conda') @() $tools $appRows $true '安装与隔离第三方依赖' '确认 pip 可用；也可安装 uv：https://docs.astral.sh/uv/ 。'),
        (Get-AnyRequirementResult 'Git 版本控制' @('git') @() $tools $appRows $true '管理代码与回滚改动' '安装 Git：https://git-scm.com/downloads 。'),
        (Get-AnyRequirementResult '代码编辑器或 IDE' $editorTools @('编辑器') $tools $appRows $false '编写与调试程序' '推荐 VS Code 或 PyCharm。')
    )
    $aiReqs = @(
        (Get-AnyRequirementResult 'AI 助手客户端' @('ollama', 'claude', 'codex', 'gemini', 'opencode', 'aider', 'dsh', 'qwen', 'cursor-agent', 'copilot') @('AI 工具') $tools $appRows $true '与模型交互并让它协助项目' '安装任一 AI 助手 CLI 或桌面应用，例如 Claude Code、Codex CLI、DSH、Cursor。'),
        (Get-AiAccessResult $configuredKeys $tools $appRows '实际调用模型' '设置厂商 API Key 环境变量，或在 AI 工具中登录订阅账号。'),
        (Get-AnyRequirementResult 'Git（便于 AI 改动回滚）' @('git') @() $tools $appRows $false '查看差异、提交与回滚 AI 的改动' '安装 Git：https://git-scm.com/downloads 。'),
        (Get-AnyRequirementResult 'Node.js（很多 AI CLI 的依赖）' @('node') @() $tools $appRows $false '运行基于 Node.js 的 AI 工具' '安装 Node.js LTS：https://nodejs.org/ 。')
    )
    $profiles = @(
        (New-ProfileResult 'web' '网页前端' '编写、构建并调试现代网页项目' $webReqs),
        (New-ProfileResult 'python' 'Python 程序' '编写、运行并管理 Python 程序与依赖' $pythonReqs),
        (New-ProfileResult 'ai' 'AI 辅助' '让 AI 助手读写代码、解释项目并协助调试' $aiReqs)
    )

    $notes = @()
    $notes += [PSCustomObject]@{
        severity = 'info'
        text = '本报告由 Windows 无 Python 快速版生成：没有做网络探测、版本命令探测、Git/代理/Python 模块等细节检查。安装 Python 3.8+ 后重新运行 run-windows.cmd 可生成完整版。'
    }
    if ($null -ne $totalMb -and $totalMb -lt 8192) {
        $notes += [PSCustomObject]@{ severity = 'info'; text = '物理内存不足 8 GB；本地大模型、容器和大型前端构建可能受限。' }
    }
    if ($drives.Count -gt 0 -and $drives[0].free_mb -lt 2048) {
        $notes += [PSCustomObject]@{ severity = 'warn'; text = '当前磁盘剩余空间不足 2 GB，安装依赖或构建项目可能失败。' }
    }
    if ($isAdmin) {
        $notes += [PSCustomObject]@{ severity = 'info'; text = '当前以管理员权限运行；体检本身只读，日常开发建议使用普通用户。' }
    }

    $stopwatch.Stop()
    $report = [ordered]@{
        schema_version = 1
        meta = [ordered]@{
            tool = 'env-check'; tool_version = $script:FallbackVersion;
            generated_at = $started.ToString('yyyy-MM-ddTHH:mm:ssK');
            duration_ms = [int]$stopwatch.ElapsedMilliseconds;
            label = $(if ($cleanLabel) { $cleanLabel } else { $null });
            identity_redacted = (-not $script:ShowIdentity);
            read_only = $true; network_checked = $false; fallback = $true; lang = $script:Lang
        }
        system = $systemInfo
        tools = @($tools)
        applications = @($appRows)
        profiles = @($profiles)
        env = [ordered]@{
            ai_keys = [ordered]@{ configured = @($configuredKeys); checked_count = $aiKeyDefs.Count; note = '只检查环境变量是否存在且非空，不读取值，也不验证有效性。' };
            proxy_env_names = @($proxyEnvNames); package_mirror_env_names = @($mirrorEnvNames)
        }
        notes = @($notes)
        fallback = [ordered]@{
            active = $true; reason = 'Python 3.8+ not found';
            not_checked = @('工具版本号', '网络连通性', '代理详情与系统代理', 'Git 配置与 SSH 密钥', 'WSL 发行版', 'Python 模块与 CA', 'Windows 开发设置')
        }
    }

    # 下面两个函数负责把 $report 渲染成 Markdown / HTML（定义在此之前使用）。
    function ConvertTo-FallbackMarkdown {
        param([object]$Report)
        $sb = New-Object System.Text.StringBuilder
        $meta = $Report.meta; $sys = $Report.system
        [void]$sb.AppendLine('# 开发环境体检报告（Windows 无 Python 快速版）')
        [void]$sb.AppendLine('')
        $metaBits = @()
        if ($meta.label) { $metaBits += ('标签：' + (ConvertTo-MarkdownCell $meta.label)) }
        $metaBits += ('生成时间：' + $meta.generated_at)
        $metaBits += ('耗时：' + $meta.duration_ms + ' ms')
        $metaBits += ('env-check ' + $meta.tool_version)
        [void]$sb.AppendLine('> ' + ($metaBits -join ' · '))
        [void]$sb.AppendLine('> 本报告由 Windows PowerShell 快速版生成：默认隐藏机器名与用户名，不含 API Key 或代理值；未做网络探测与版本探测。')
        [void]$sb.AppendLine('')
        [void]$sb.AppendLine('## 总体结论')
        [void]$sb.AppendLine('')
        [void]$sb.AppendLine('| 适配方向 | 结论 | 必需项通过 | 需确认 | 缺失 |')
        [void]$sb.AppendLine('|---|---|---:|---:|---:|')
        foreach ($p in $Report.profiles) {
            [void]$sb.AppendLine(('| {0} | **{1}** | {2}/{3} | {4} | {5} |' -f (ConvertTo-MarkdownCell $p.title), (Get-StatusLabel $p.status), $p.required_passed, $p.required_total, $p.required_warn, $p.required_missing))
        }
        [void]$sb.AppendLine('')
        [void]$sb.AppendLine('## 本机概览')
        [void]$sb.AppendLine('')
        [void]$sb.AppendLine('| 项目 | 结果 |')
        [void]$sb.AppendLine('|---|---|')
        $osLine = (ConvertTo-MarkdownCell ($sys.os.name + ' · ' + $sys.os.version + ' · build ' + $sys.os.build + ' · ' + $sys.os.architecture + ' / ' + $sys.os.bits + ' 位'))
        [void]$sb.AppendLine('| 操作系统 | ' + $osLine + ' |')
        if ($sys.identity.redacted) {
            [void]$sb.AppendLine('| 主机名 / 用户名 | 已隐藏（使用 `--show-identity` 可显示） |')
        }
        else {
            [void]$sb.AppendLine('| 主机名 / 用户名 | ' + (ConvertTo-MarkdownCell ($sys.identity.hostname + ' / ' + $sys.identity.username)) + ' |')
        }
        $priv = if ($sys.is_admin) { '管理员' } else { '普通用户' }
        [void]$sb.AppendLine('| 权限 | ' + $priv + ' |')
        [void]$sb.AppendLine('| CPU | ' + (ConvertTo-MarkdownCell ($sys.cpu.model + '（' + $sys.cpu.logical_cores + ' 逻辑核心）')) + ' |')
        $memText = '未知'
        if ($null -ne $sys.memory.total_mb) { $memText = [string]$sys.memory.total_mb + ' MB' }
        if ($null -ne $sys.memory.available_mb) { $memText += '（可用 ' + [string]$sys.memory.available_mb + ' MB）' }
        [void]$sb.AppendLine('| 内存 | ' + $memText + ' |')
        foreach ($disk in $sys.disks) {
            [void]$sb.AppendLine('| ' + (ConvertTo-MarkdownCell $disk.label) + ' | 可用 ' + [string]$disk.free_mb + ' MB / ' + [string]$disk.total_mb + ' MB（已用 ' + [string]$disk.used_percent + '%） |')
        }
        if ($sys.gpus.Count -gt 0) {
            $gpuNames = @($sys.gpus | ForEach-Object { $_.name })
            [void]$sb.AppendLine('| GPU | ' + (ConvertTo-MarkdownCell ($gpuNames -join '；')) + ' |')
        }
        [void]$sb.AppendLine('| PowerShell | ' + (ConvertTo-MarkdownCell $sys.powershell) + ' |')
        [void]$sb.AppendLine('| 语言环境 / 编码 | ' + (ConvertTo-MarkdownCell ($sys.locale + ' / ' + $sys.encoding)) + ' |')
        [void]$sb.AppendLine('| 时区 | ' + (ConvertTo-MarkdownCell $sys.timezone) + ' |')
        [void]$sb.AppendLine('')
        [void]$sb.AppendLine('## 适配检查')
        [void]$sb.AppendLine('')
        foreach ($p in $Report.profiles) {
            [void]$sb.AppendLine('### ' + (ConvertTo-MarkdownCell $p.title) + ' — ' + (Get-StatusLabel $p.status))
            [void]$sb.AppendLine('')
            [void]$sb.AppendLine((ConvertTo-MarkdownCell $p.summary))
            [void]$sb.AppendLine('')
            [void]$sb.AppendLine('| 检查项 | 类型 | 结果 | 详情 |')
            [void]$sb.AppendLine('|---|---|---|---|')
            foreach ($req in $p.requirements) {
                $kind = if ($req.required) { '必需' } else { '可选' }
                [void]$sb.AppendLine('| ' + (ConvertTo-MarkdownCell $req.label) + ' | ' + $kind + ' | ' + (Get-StatusLabel $req.status) + ' | ' + (ConvertTo-MarkdownCell $req.detail) + ' |')
            }
            $hintReqs = @($p.requirements | Where-Object { $_.status -ne 'ok' -and $_.hint })
            if ($hintReqs.Count -gt 0) {
                [void]$sb.AppendLine('')
                [void]$sb.AppendLine('**处理建议**')
                [void]$sb.AppendLine('')
                foreach ($req in $hintReqs) {
                    [void]$sb.AppendLine('- **' + (ConvertTo-MarkdownCell $req.label) + '**：' + (ConvertTo-MarkdownCell $req.hint))
                }
            }
            [void]$sb.AppendLine('')
        }
        [void]$sb.AppendLine('## 已找到的工具')
        [void]$sb.AppendLine('')
        $foundTools = @($Report.tools | Where-Object { $_.present })
        if ($foundTools.Count -gt 0) {
            [void]$sb.AppendLine('| 工具 | 类别 | 位置 |')
            [void]$sb.AppendLine('|---|---|---|')
            foreach ($tool in $foundTools) {
                [void]$sb.AppendLine('| ' + (ConvertTo-MarkdownCell $tool.name) + ' (`' + $tool.id + '`) | ' + (ConvertTo-MarkdownCell $tool.category) + ' | ' + (ConvertTo-MarkdownCell $tool.path) + ' |')
            }
        }
        else {
            [void]$sb.AppendLine('没有在 PATH 中找到候选工具。')
        }
        [void]$sb.AppendLine('')
        [void]$sb.AppendLine('## 相关已安装应用')
        [void]$sb.AppendLine('')
        if ($Report.applications.Count -gt 0) {
            [void]$sb.AppendLine('| 应用 | 版本 | 相关类别 |')
            [void]$sb.AppendLine('|---|---|---|')
            foreach ($app in $Report.applications) {
                [void]$sb.AppendLine('| ' + (ConvertTo-MarkdownCell $app.name) + ' | ' + (ConvertTo-MarkdownCell $app.version) + ' | ' + (ConvertTo-MarkdownCell ($app.categories -join '、')) + ' |')
            }
        }
        else {
            [void]$sb.AppendLine('未发现匹配的已安装应用。')
        }
        [void]$sb.AppendLine('')
        [void]$sb.AppendLine('## AI 凭据环境变量')
        [void]$sb.AppendLine('')
        if ($Report.env.ai_keys.configured.Count -gt 0) {
            $keyParts = @($Report.env.ai_keys.configured | ForEach-Object { '`' + $_.name + '`（' + $_.vendor + '）' })
            [void]$sb.AppendLine('已配置：' + ($keyParts -join '、'))
        }
        else {
            [void]$sb.AppendLine('未检测到常见 AI API Key 环境变量。')
        }
        [void]$sb.AppendLine('')
        [void]$sb.AppendLine('只检查环境变量是否存在且非空，不读取、不记录值，也不验证有效性和额度。')
        [void]$sb.AppendLine('')
        [void]$sb.AppendLine('## 说明')
        [void]$sb.AppendLine('')
        foreach ($note in $Report.notes) {
            $label = if ($note.severity -eq 'warn') { '需注意' } else { '提示' }
            [void]$sb.AppendLine('- **' + $label + '**：' + $note.text)
        }
        [void]$sb.AppendLine('')
        [void]$sb.AppendLine('---')
        [void]$sb.AppendLine('')
        [void]$sb.AppendLine('由 ' + $meta.tool + ' ' + $meta.tool_version + ' 生成。Windows PowerShell 快速版不会访问网络；如需完整的版本、网络、代理与 Git 检查，请安装 Python 3.8+ 后再次运行 run-windows.cmd。')
        return $sb.ToString()
    }

    function ConvertTo-FallbackHtml {
        param([object]$Report)
        $meta = $Report.meta; $sys = $Report.system
        $css = @'
:root { color-scheme: light; --bg:#f3f5f8; --panel:#fff; --ink:#142033; --muted:#657186; --line:#e3e8ef; --brand:#1456d9; --ok:#0f7b52; --ok-bg:#e9f8f0; --warn:#9a5b00; --warn-bg:#fff4da; --bad:#b42318; --bad-bg:#fdecea; }
* { box-sizing:border-box; }
body { margin:0; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","Microsoft YaHei","PingFang SC",sans-serif; color:var(--ink); background:radial-gradient(1000px 420px at -10% -10%,#dce8ff 0,transparent 60%),var(--bg); line-height:1.65; font-size:15px; }
.page { max-width:1120px; margin:0 auto; padding:28px 20px 48px; }
.hero { border-radius:24px; padding:32px 34px; color:#fff; background:linear-gradient(130deg,#0b1f3e,#11376f 60%,#155e75); box-shadow:0 20px 45px rgba(15,42,83,.2); }
.kicker { font-family:Consolas,monospace; font-size:11px; letter-spacing:.14em; color:#a8c6ff; }
.hero h1 { margin:8px 0; font-size:34px; line-height:1.2; }
.hero p { margin:0; color:#d5e3fa; }
.chips { margin-top:18px; display:flex; flex-wrap:wrap; gap:8px; }
.chip { border:1px solid rgba(255,255,255,.18); background:rgba(255,255,255,.1); border-radius:999px; padding:4px 10px; font-size:12px; }
.profiles { display:grid; grid-template-columns:repeat(auto-fit,minmax(250px,1fr)); gap:14px; margin:18px 0; }
.card { background:#fff; border:1px solid var(--line); border-radius:18px; padding:20px; box-shadow:0 8px 24px rgba(25,50,84,.06); border-top:4px solid var(--ok); }
.card.attention { border-top-color:#b7791f; }
.card.not_ready { border-top-color:var(--bad); }
.card .top { display:flex; justify-content:space-between; gap:10px; align-items:center; }
.card h2 { margin:8px 0 4px; font-size:21px; }
.card p { margin:0; color:var(--muted); font-size:13px; }
.badge { display:inline-block; border-radius:999px; padding:2px 9px; font-size:12px; font-weight:700; white-space:nowrap; background:var(--ok-bg); color:var(--ok); }
.badge.warn { background:var(--warn-bg); color:var(--warn); }
.badge.bad { background:var(--bad-bg); color:var(--bad); }
.badge.muted { background:#eef2f7; color:#526174; }
.card .score { margin-top:12px; color:var(--ink); font-weight:700; }
.panel { background:var(--panel); border:1px solid var(--line); border-radius:20px; padding:24px; margin-top:18px; box-shadow:0 8px 24px rgba(25,50,84,.045); }
.panel h2 { margin:0 0 12px; font-size:20px; }
.panel h3 { margin:20px 0 8px; font-size:16px; }
.panel h3:first-of-type { margin-top:0; }
.facts { display:grid; grid-template-columns:repeat(auto-fit,minmax(230px,1fr)); gap:10px; }
.fact { background:#f8fafc; border:1px solid #edf1f6; border-radius:12px; padding:10px 13px; min-width:0; }
.fact span { display:block; font-family:Consolas,monospace; font-size:10px; color:var(--muted); letter-spacing:.06em; }
.fact strong { display:block; font-size:13px; overflow-wrap:anywhere; }
.table-wrap { overflow-x:auto; border:1px solid var(--line); border-radius:12px; margin-top:10px; }
table { border-collapse:collapse; width:100%; font-size:13px; }
th { text-align:left; background:#f7f9fc; color:#526174; padding:9px 12px; border-bottom:1px solid var(--line); white-space:nowrap; font-size:12px; }
td { padding:9px 12px; border-bottom:1px solid #eef2f6; vertical-align:top; overflow-wrap:anywhere; }
tbody tr:last-child td { border-bottom:none; }
.mono { font-family:Consolas,monospace; font-size:12px; }
.muted { color:var(--muted); font-size:12px; }
.pill { display:inline-block; font-family:Consolas,monospace; font-size:12px; background:#f2f5fa; border:1px solid #e4eaf2; border-radius:8px; padding:2px 8px; margin:3px 5px 3px 0; }
.key { background:var(--ok-bg); border-color:#ccebdc; color:#116341; }
.notice { padding:12px 14px; background:var(--ok-bg); color:#116341; border-radius:12px; margin-top:10px; font-weight:600; }
ul.notes { margin:8px 0 0; padding-left:22px; }
ul.notes li { margin:5px 0; }
footer { color:var(--muted); font-size:12px; margin-top:18px; padding:0 6px; }
@media(max-width:650px) { .page { padding:14px 10px 30px; } .hero { padding:24px 20px; border-radius:20px; } .hero h1 { font-size:27px; } .panel { padding:18px 14px; } }
'@
        $h = New-Object System.Text.StringBuilder
        [void]$h.Append('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>开发环境体检报告（Windows 无 Python 快速版）</title><style>')
        [void]$h.Append($css)
        [void]$h.Append('</style></head><body><main class="page">')
        [void]$h.Append('<header class="hero"><div class="kicker">ENVIRONMENT CHECKUP · WINDOWS FALLBACK</div><h1>开发环境体检报告</h1><p>这台机器暂时没有可用的 Python 3.8+，因此由 Windows PowerShell 生成了离线快速版。只读、默认脱敏、不含任何环境变量值。</p><div class="chips">')
        if ($meta.label) { [void]$h.Append('<span class="chip">标签 · ' + (ConvertTo-HtmlText $meta.label) + '</span>') }
        [void]$h.Append('<span class="chip">生成于 ' + (ConvertTo-HtmlText $meta.generated_at) + '</span><span class="chip">耗时 ' + $meta.duration_ms + ' ms</span><span class="chip">' + (ConvertTo-HtmlText $meta.tool_version) + '</span><span class="chip">未做网络探测</span></div></header>')
        [void]$h.Append('<section class="profiles">')
        foreach ($p in $Report.profiles) {
            $tone = switch ($p.status) { 'ready' { '' } 'attention' { ' attention' } default { ' not_ready' } }
            $badgeClass = switch ($p.status) { 'ready' { '' } 'attention' { ' warn' } default { ' bad' } }
            [void]$h.Append('<article class="card' + $tone + '"><div class="top"><span class="muted">适配方向</span><span class="badge' + $badgeClass + '">' + (Get-StatusLabel $p.status) + '</span></div><h2>' + (ConvertTo-HtmlText $p.title) + '</h2><p>' + (ConvertTo-HtmlText $p.summary) + '</p><div class="score">' + $p.required_passed + ' / ' + $p.required_total + ' 项必需检查通过</div><p>需确认 ' + $p.required_warn + ' 项 · 缺失 ' + $p.required_missing + ' 项</p></article>')
        }
        [void]$h.Append('</section>')
        [void]$h.Append('<section class="panel"><h2>本机概览</h2><div class="facts">')
        $osText = $sys.os.name + ' · ' + $sys.os.version + ' · build ' + $sys.os.build + ' · ' + $sys.os.bits + ' 位'
        $identityText = if ($sys.identity.redacted) { '已隐藏（--show-identity 可显示）' } else { $sys.identity.hostname + ' / ' + $sys.identity.username }
        $memText = '未知'
        if ($null -ne $sys.memory.total_mb) { $memText = [string]$sys.memory.total_mb + ' MB' }
        if ($null -ne $sys.memory.available_mb) { $memText += '（可用 ' + [string]$sys.memory.available_mb + ' MB）' }
        $priv = if ($sys.is_admin) { '管理员' } else { '普通用户' }
        $facts = @(
            @('操作系统', $osText), @('主机名 / 用户名', $identityText),
            @('权限 / Shell', $priv + ' · ' + $sys.shell),
            @('CPU', $sys.cpu.model + '（' + $sys.cpu.logical_cores + ' 逻辑核心）'),
            @('内存', $memText),
            @('PowerShell', $sys.powershell), @('语言 / 编码', $sys.locale + ' / ' + $sys.encoding), @('时区', $sys.timezone)
        )
        foreach ($fact in $facts) {
            [void]$h.Append('<div class="fact"><span>' + (ConvertTo-HtmlText $fact[0]) + '</span><strong>' + (ConvertTo-HtmlText $fact[1]) + '</strong></div>')
        }
        foreach ($disk in $sys.disks) {
            [void]$h.Append('<div class="fact"><span>' + (ConvertTo-HtmlText ($disk.label + '空间')) + '</span><strong>可用 ' + $disk.free_mb + ' MB / ' + $disk.total_mb + ' MB · 已用 ' + $disk.used_percent + '%</strong></div>')
        }
        if ($sys.gpus.Count -gt 0) {
            [void]$h.Append('<div class="fact"><span>GPU</span><strong>' + (ConvertTo-HtmlText ((@($sys.gpus | ForEach-Object { $_.name })) -join '；')) + '</strong></div>')
        }
        [void]$h.Append('</div></section>')
        [void]$h.Append('<section class="panel"><h2>适配检查</h2>')
        foreach ($p in $Report.profiles) {
            $badgeClass = switch ($p.status) { 'ready' { '' } 'attention' { ' warn' } default { ' bad' } }
            [void]$h.Append('<h3>' + (ConvertTo-HtmlText $p.title) + ' <span class="badge' + $badgeClass + '">' + (Get-StatusLabel $p.status) + '</span></h3>')
            [void]$h.Append('<div class="table-wrap"><table><thead><tr><th>检查项</th><th>类型</th><th>结果</th><th>详情</th></tr></thead><tbody>')
            foreach ($req in $p.requirements) {
                $kind = if ($req.required) { '必需' } else { '可选' }
                $badgeClass = switch ($req.status) { 'ok' { '' } 'warn' { ' warn' } default { ' bad' } }
                $detail = (ConvertTo-HtmlText $req.detail)
                if ($req.status -ne 'ok' -and $req.hint) { $detail += '<div class="muted">' + (ConvertTo-HtmlText $req.hint) + '</div>' }
                [void]$h.Append('<tr><td><strong>' + (ConvertTo-HtmlText $req.label) + '</strong><div class="muted">' + (ConvertTo-HtmlText $req.purpose) + '</div></td><td>' + $kind + '</td><td><span class="badge' + $badgeClass + '">' + (Get-StatusLabel $req.status) + '</span></td><td>' + $detail + '</td></tr>')
            }
            [void]$h.Append('</tbody></table></div>')
        }
        [void]$h.Append('</section>')
        [void]$h.Append('<section class="panel"><h2>已找到的工具</h2>')
        $foundTools = @($Report.tools | Where-Object { $_.present })
        if ($foundTools.Count -gt 0) {
            [void]$h.Append('<div class="table-wrap"><table><thead><tr><th>工具</th><th>类别</th><th>位置</th></tr></thead><tbody>')
            foreach ($tool in $foundTools) {
                [void]$h.Append('<tr><td><strong>' + (ConvertTo-HtmlText $tool.name) + '</strong><div class="muted mono">' + (ConvertTo-HtmlText $tool.id) + '</div></td><td>' + (ConvertTo-HtmlText $tool.category) + '</td><td class="mono">' + (ConvertTo-HtmlText $tool.path) + '</td></tr>')
            }
            [void]$h.Append('</tbody></table></div>')
        }
        else { [void]$h.Append('<div class="muted">没有在 PATH 中找到候选工具。</div>') }
        [void]$h.Append('</section>')
        [void]$h.Append('<section class="panel"><h2>相关已安装应用</h2>')
        if ($Report.applications.Count -gt 0) {
            [void]$h.Append('<div class="table-wrap"><table><thead><tr><th>应用</th><th>版本</th><th>相关类别</th></tr></thead><tbody>')
            foreach ($app in $Report.applications) {
                [void]$h.Append('<tr><td><strong>' + (ConvertTo-HtmlText $app.name) + '</strong></td><td>' + (ConvertTo-HtmlText $app.version) + '</td><td>' + (ConvertTo-HtmlText ($app.categories -join '、')) + '</td></tr>')
            }
            [void]$h.Append('</tbody></table></div>')
        }
        else { [void]$h.Append('<div class="muted">未发现匹配的已安装应用。</div>') }
        [void]$h.Append('</section>')
        [void]$h.Append('<section class="panel"><h2>AI 凭据环境变量</h2>')
        if ($Report.env.ai_keys.configured.Count -gt 0) {
            foreach ($key in $Report.env.ai_keys.configured) {
                [void]$h.Append('<span class="pill key">' + (ConvertTo-HtmlText ($key.vendor + ' · ' + $key.name)) + '</span>')
            }
        }
        else { [void]$h.Append('<div class="muted">未检测到常见 AI API Key 环境变量。</div>') }
        [void]$h.Append('<p class="muted">只检查环境变量是否存在且非空，不读取、不记录值，也不验证有效性和额度。</p></section>')
        [void]$h.Append('<section class="panel"><h2>说明</h2><ul class="notes">')
        foreach ($note in $Report.notes) { [void]$h.Append('<li>' + (ConvertTo-HtmlText $note.text) + '</li>') }
        [void]$h.Append('</ul></section>')
        [void]$h.Append('<footer>由 ' + (ConvertTo-HtmlText ($meta.tool + ' ' + $meta.tool_version)) + ' 生成。Windows PowerShell 快速版不会访问网络；要得到版本、网络、代理与 Git 的完整报告，请安装 Python 3.8+ 后再次运行 run-windows.cmd。</footer>')
        [void]$h.Append('</main></body></html>')
        return $h.ToString()
    }

$script:EnPhrases = [ordered]@{
    '未安装 Python，因此本次是精简版：没有网络探测、版本号、代理详情或 Git 检查。' = 'Running the compact PowerShell report: no network probes, version probes, proxy details or Git checks.'
    '本报告由 Windows PowerShell 快速版生成：没有做网络探测、版本命令探测、Git/代理/Python 模块等细节检查。安装 Python 3.8+ 后再次运行 run-windows.cmd 可生成完整版。' = 'This report was generated by the Windows PowerShell compact checker: network probes, version commands, Git/proxy/Python module details were not checked. Install Python 3.8+ and rerun run-windows.cmd for the full report.'
    '本报告由 Windows PowerShell 快速版生成：默认隐藏机器名与用户名，不含 API Key 或代理值；未做网络探测与版本探测。' = 'Generated by the Windows PowerShell compact checker. Hostnames and usernames are hidden by default; no API keys or proxy credentials included. Network and version probes were skipped.'
    '安装 Python 3.8+ 后重新运行 run-windows.cmd，可获得完整版报告：' = 'Install Python 3.8+ and rerun run-windows.cmd for the full report:'
    ' 生成。Windows PowerShell 快速版不会访问网络；如需完整的版本、网络、代理与 Git 检查，请安装 Python 3.8+ 后再次运行 run-windows.cmd。' = ' . The Windows PowerShell compact checker never accesses the network; install Python 3.8+ and rerun run-windows.cmd for full version, network, proxy and Git checks.'
    ' 生成。Windows PowerShell 快速版不会访问网络；要得到版本、网络、代理与 Git 的完整报告，请安装 Python 3.8+ 后再次运行 run-windows.cmd。</footer>' = '. Windows PowerShell compact mode never accesses the network; install Python 3.8+ and rerun run-windows.cmd for full version, network, proxy and Git checks.</footer>'
    '只检查环境变量是否存在且非空，不读取、不记录值，也不验证有效性和额度。' = 'Only checks whether env vars exist and are non-empty; values are never read or recorded, and validity or quotas are not verified.'
    '只检查环境变量是否存在且非空，不读取值，也不验证有效性。' = 'Only checks whether env vars exist and are non-empty; values are not read and validity is not verified.'
    '已发现 AI 客户端，但登录状态无法自动验证；未检测到常见 API Key 环境变量' = 'An AI client was found, but sign-in status cannot be verified automatically; common API Key env vars not detected'
    '未检测到常见 API Key 环境变量，也未发现 AI 客户端' = 'No common AI API Key env vars and no AI clients detected'
    '当前磁盘剩余空间不足 2 GB，安装依赖或构建项目可能失败。' = 'Free disk space is below 2 GB; dependency installs or builds may fail.'
    '当前以管理员权限运行；体检本身只读，日常开发建议使用普通用户。' = 'Running as administrator; checks are read-only, but standard user privileges are recommended for daily development.'
    '物理内存不足 8 GB；本地大模型、容器和大型前端构建可能受限。' = 'Physical memory below 8 GB; local LLMs, containers and large frontend builds may be constrained.'
    '安装 Python 3.10+：https://www.python.org/downloads/ 。安装时勾选 Add python.exe to PATH。' = 'Install Python 3.10+: https://www.python.org/downloads/ . Tick Add python.exe to PATH during setup.'
    '安装任一 AI 助手 CLI 或桌面应用，例如 Claude Code、Codex CLI、DSH、Cursor。' = 'Install any AI assistant CLI or desktop app, such as Claude Code, Codex CLI, DSH, or Cursor.'
    '设置厂商 API Key 环境变量，或在 AI 工具中登录订阅账号。' = 'Set a vendor API Key environment variable, or sign in to your subscription in an AI tool.'
    '安装 Chrome、Edge、Firefox 或 Brave 任一即可。' = 'Install any of Chrome, Edge, Firefox or Brave.'
    '安装 Node.js LTS 通常会附带 npm。' = 'Installing Node.js LTS usually includes npm.'
    '安装 Node.js LTS：https://nodejs.org/ 。' = 'Install Node.js LTS: https://nodejs.org/ .'
    '安装 Git：https://git-scm.com/downloads 。' = 'Install Git: https://git-scm.com/downloads .'
    '确认 pip 可用；也可安装 uv：https://docs.astral.sh/uv/ 。' = 'Confirm pip works, or install uv: https://docs.astral.sh/uv/ .'
    '推荐 VS Code：https://code.visualstudio.com/ 。' = 'Recommended: VS Code at https://code.visualstudio.com/ .'
    '推荐 VS Code 或 PyCharm。' = 'Recommended: VS Code or PyCharm.'
    '安装与隔离第三方依赖' = 'Install and isolate third-party dependencies'
    '安装项目依赖' = 'Install project dependencies'
    '与模型交互并让它协助项目' = 'Interact with models and let them assist your project'
    '让 AI 助手读写代码、解释项目并协助调试' = 'Let an AI assistant read/write code, explain projects and help debug'
    '验证页面并运行开发者工具' = 'Test pages and run developer tools'
    '保存版本并配合 AI 编程' = 'Save versions and code with AI assistance'
    '查看差异、提交与回滚 AI 的改动' = 'View diffs, commit and roll back AI changes'
    '管理代码与回滚改动' = 'Manage code and roll back changes'
    '运行前端工具链和开发服务器' = 'Run frontend toolchains and dev servers'
    '运行基于 Node.js 的 AI 工具' = 'Run Node.js-based AI tools'
    '运行程序和工具脚本' = 'Run programs and tool scripts'
    '编写、构建并调试现代网页项目' = 'Write, build and debug modern web projects'
    '编写、运行并管理 Python 程序与依赖' = 'Write, run and manage Python programs and dependencies'
    '编写与调试程序' = 'Write and debug programs'
    '日常编写与调试代码' = 'Daily coding and debugging'
    '实际调用模型' = 'Actually call models'
    '离线或本地推理' = 'Offline or local inference'
    '更快的依赖安装或 monorepo 支持' = 'Faster dependency installs or monorepo support'
    '未在 PATH 或已安装应用列表中找到' = 'Not found in PATH or installed apps'
    '未在 PATH 中找到' = 'Not found in PATH'
    '已安装应用：' = 'Installed app: '
    '已找到命令：' = 'Command found: '
    '已配置环境变量：' = 'Configured env vars: '
    '已定位命令；快速版未执行版本探测' = 'Command located; compact mode skipped version probes'
    '未检测到常见 AI API Key 环境变量。' = 'No common AI API Key environment variables detected.'
    '未检测到常见 AI API Key 环境变量' = 'Common AI API Key env vars not detected'
    '没有发现匹配的已安装应用' = 'No matching installed apps found'
    '未发现匹配的已安装应用。' = 'No matching installed apps found.'
    '没有在 PATH 中找到候选工具。' = 'No candidate tools found in PATH.'
    '必需项全部满足，可直接开始工作。' = 'All required items satisfied; ready to start.'
    '已隐藏（使用 `--show-identity` 可显示）' = 'Hidden (use --show-identity to show)'
    '已隐藏（--show-identity 可显示）' = 'Hidden (--show-identity to show)'
    'Python 运行时（≥3.10）' = 'Python runtime (>=3.10)'
    'Node.js（很多 AI CLI 的依赖）' = 'Node.js (required by many AI CLIs)'
    'Git（便于 AI 改动回滚）' = 'Git (for rolling back AI changes)'
    'JavaScript 包管理器' = 'JavaScript package manager'
    'Node.js 运行时' = 'Node.js runtime'
    'AI 助手客户端' = 'AI assistant client'
    '模型访问方式' = 'Model access'
    'Python 包管理工具' = 'Python package manager'
    '代码编辑器或 IDE' = 'Code editor or IDE'
    'Git 版本控制' = 'Git version control'
    '现代浏览器' = 'Modern browser'
    'AI 凭据环境变量' = 'AI Credential Environment Variables'
    '包管理镜像与自定义端点' = 'Package Mirrors & Custom Endpoints'
    'Windows 开发设置' = 'Windows Developer Settings'
    'Python 模块与 CA' = 'Python modules & CA'
    'Git 配置与 SSH 密钥' = 'Git config & SSH keys'
    '代理详情与系统代理' = 'Proxy details & system proxy'
    '工具版本号' = 'Tool versions'
    'WSL 发行版' = 'WSL distros'
    '网络连通性' = 'Network connectivity'
    'Windows 系统代理' = 'Windows system proxy'
    '# 开发环境体检报告（Windows 无 Python 快速版）' = '# Developer Environment Checkup Report (Windows Compact Mode)'
    '<title>开发环境体检报告（Windows 无 Python 快速版）</title>' = '<title>Developer Environment Checkup Report (Windows Compact Mode)</title>'
    '环境体检（Windows 无 Python 快速版）' = 'Environment Checkup (Windows Compact Mode)'
    '<span class="muted">适配方向</span>' = '<span class="muted">Profile</span>'
    '## 相关已安装应用' = '## Related Installed Apps'
    '<section class="panel"><h2>相关已安装应用</h2>' = '<section class="panel"><h2>Related Installed Apps</h2>'
    '## 已找到的工具' = '## Detected Tools'
    '<section class="panel"><h2>已找到的工具</h2>' = '<section class="panel"><h2>Detected Tools</h2>'
    '## 本机概览' = '## Machine Overview'
    '<section class="panel"><h2>本机概览</h2>' = '<section class="panel"><h2>Machine Overview</h2>'
    '## 总体结论' = '## Overall Conclusion'
    '## 适配检查' = '## Readiness Checks'
    '<section class="panel"><h2>适配检查</h2>' = '<section class="panel"><h2>Readiness Checks</h2>'
    '## 说明' = '## Notes'
    '<section class="panel"><h2>说明</h2>' = '<section class="panel"><h2>Notes</h2>'
    '<h2>AI 凭据环境变量</h2>' = '<h2>AI Credential Environment Variables</h2>'
    '**处理建议**' = '**Recommended actions**'
    '<div class="table-wrap"><table><thead><tr><th>工具</th><th>类别</th><th>位置</th></tr></thead><tbody>' = '<div class="table-wrap"><table><thead><tr><th>Tool</th><th>Category</th><th>Location</th></tr></thead><tbody>'
    '<div class="table-wrap"><table><thead><tr><th>应用</th><th>版本</th><th>相关类别</th></tr></thead><tbody>' = '<div class="table-wrap"><table><thead><tr><th>App</th><th>Version</th><th>Categories</th></tr></thead><tbody>'
    '<div class="table-wrap"><table><thead><tr><th>检查项</th><th>类型</th><th>结果</th><th>详情</th></tr></thead><tbody>' = '<div class="table-wrap"><table><thead><tr><th>Check</th><th>Type</th><th>Result</th><th>Details</th></tr></thead><tbody>'
    '| 检查项 | 类型 | 结果 | 详情 |' = '| Check | Type | Result | Details |'
    '| 适配方向 | 结论 | 必需项通过 | 需确认 | 缺失 |' = '| Profile | Status | Required passed | Need confirmation | Missing |'
    '| 主机名 / 用户名 | 已隐藏（使用 `--show-identity` 可显示） |' = '| Hostname / username | Hidden (use --show-identity to show) |'
    '| 主机名 / 用户名 | ' = '| Hostname / username | '
    '| 语言环境 / 编码 | ' = '| Locale / encoding | '
    '| 操作系统 | ' = '| OS | '
    '| 权限 | ' = '| Privileges | '
    '| 时区 | ' = '| Timezone | '
    '| 内存 | ' = '| Memory | '
    '| 项目 | 结果 |' = '| Item | Result |'
    '| 工具 | 类别 | 位置 |' = '| Tool | Category | Location |'
    '| 应用 | 版本 | 相关类别 |' = '| App | Version | Categories |'
    '> 本报告由 Windows PowerShell 快速版生成：默认隐藏机器名与用户名，不含 API Key 或代理值；未做网络探测与版本探测。' = '> Generated by the Windows PowerShell compact checker. Hostname and username hidden by default; no API keys or proxy values. Network and version probes skipped.'
    '</span><span class="chip">未做网络探测</span></div></header>' = '</span><span class="chip">No network probes</span></div></header>'
    '<span class="chip">标签 · ' = '<span class="chip">Label · '
    '<span class="chip">生成于 ' = '<span class="chip">Generated '
    '</span><span class="chip">耗时 ' = '</span><span class="chip">Duration '
    '</span><strong>可用 ' = '</span><strong>Free '
    ' 项必需检查通过</div><p>需确认 ' = ' required checks passed</div><p>Need confirmation '
    ' 项 · 缺失 ' = ' · missing '
    ' 项</p></article>' = ' missing</p></article>'
    ' 通过' = ' passed'
    '：必需项 ' = ': required items '
    ' 行）：' = ' line): '
    '[错误] 快速体检失败（第 ' = '[Error] Compact check failed (line '
    'MB · 已用 ' = ' MB · used '
    'MB（已用 ' = ' MB ('
    ' | 可用 ' = ' · free '
    ' 逻辑核心）' = ' logical cores)'
    ' 位' = '-bit'
    '标签：' = 'Label: '
    '生成时间：' = 'Generated: '
    '耗时：' = 'Duration: '
    '报告文件：' = 'Report files:'
    '本报告由 Windows PowerShell 快速版生成：没有做网络探测、版本命令探测、Git/代理/Python 模块等细节检查。安装 Python 3.8+ 后重新运行 run-windows.cmd 可生成完整版。' = 'Generated by the Windows PowerShell compact checker: network probes, version commands, and Git/proxy/Python module details were not checked. Install Python 3.8+ and rerun run-windows.cmd for the full report.'
    '这台机器暂时没有可用的 Python 3.8+，因此由 Windows PowerShell 生成了离线快速版。只读、默认脱敏、不含任何环境变量值。' = 'This machine does not currently have a usable Python 3.8+, so Windows PowerShell generated this offline compact report. Read-only, redacted by default, with no environment variable values included.'
    '<h1>开发环境体检报告</h1>' = '<h1>Developer Environment Checkup Report</h1>'
    'OpenSSH 客户端' = 'OpenSSH client'
    'Python 启动器（py）' = 'Python launcher (py)'
    'Rust 编译器' = 'Rust compiler'
    '北京，重庆，香港特别行政区，乌鲁木齐' = 'Beijing, Chongqing, Hong Kong SAR, Urumqi'
    '<footer>由 ' = '<footer>Generated by '
    '**info**：' = '**info**: '
    '**attention**：' = '**attention**: '
    '系统  ' = 'System  '
    '**：' = '**: '
    '由 env-check ' = 'Generated by env-check '
    '提示' = 'info'
    '需注意' = 'attention'
    '可选' = 'optional'
    '必需' = 'Required'
    '管理员' = 'Administrator'
    '普通用户' = 'Standard user'
    '当前目录' = 'Current directory'
    '系统盘' = 'System drive'
    '内存' = 'Memory'
    '操作系统' = 'OS'
    '时区' = 'Timezone'
    '权限 / Shell' = 'Privileges / Shell'
    '语言 / 编码' = 'Language / encoding'
    '主机名 / 用户名' = 'Hostname / username'
    '基本就绪' = 'Mostly ready'
    '待补齐' = 'Not ready'
    '已就绪' = 'Ready'
    '就绪' = 'ready'
    '需确认' = 'check needed'
    '未检测到' = 'not detected'
    '未识别' = 'not detected'
    '未知' = 'unknown'
    '未启用' = 'disabled'
    '已启用' = 'enabled'
    '已配置：' = 'Configured: '
    '可用 ' = 'Free '
    '空间' = ' space'
    '网页前端' = 'Web frontend'
    'Python 程序' = 'Python development'
    'AI 辅助' = 'AI-assisted coding'
    'Python 工具' = 'Python tools'
    '网页与 Node.js' = 'Web & Node.js'
    '编程语言与运行时' = 'Languages & runtimes'
    '版本控制' = 'Version control'
    '网络工具' = 'Network tools'
    'Shell 与终端' = 'Shell & terminal'
    '系统包管理器' = 'System package managers'
    '构建与编译' = 'Build & compilation'
    '数据库' = 'Databases'
    '容器与虚拟化' = 'Containers & virtualization'
    '云与部署' = 'Cloud & deployment'
    '编辑器' = 'Editors'
    '浏览器' = 'Browsers'
    'AI 工具' = 'AI tools'
    '运行时' = 'runtime'
    '终端' = 'Terminal'
    'Google（通用）' = 'Google (general)'
    '智谱 AI' = 'Zhipu AI'
    '月之暗面 / Kimi' = 'Moonshot / Kimi'
    '硅基流动' = 'SiliconFlow'
    '火山方舟' = 'Volcengine Ark'
    '阿里云百炼 / DashScope' = 'Alibaba Cloud Bailian / DashScope'
    '专业版' = 'Pro'
    '家庭版' = 'Home'
    '企业版' = 'Enterprise'
    '中国标准时间' = 'China Standard Time'
    '本报告由 Windows 无 Python 快速版生成：没有做网络探测、版本命令探测、Git/代理/Python 模块等细节检查。安装 Python 3.8+ 后重新运行 run-windows.cmd 可生成完整版。' = 'Generated by the Windows compact checker: network probes, version commands, and Git/proxy/Python module details were not checked. Install Python 3.8+ and rerun run-windows.cmd for the full report.'
}
$script:EnSortedKeys = @($script:EnPhrases.Keys | Sort-Object { $_.Length } -Descending)

function ConvertTo-EnglishText {
    param([string]$s)
    if ([string]::IsNullOrEmpty($s)) { return $s }
    foreach ($key in $script:EnSortedKeys) {
        if ($s.Contains($key)) { $s = $s.Replace($key, [string]$script:EnPhrases[$key]) }
    }
    return $s
}

function ConvertTo-EnglishObject {
    param([object]$obj)
    if ($null -eq $obj) { return $null }
    if ($obj -is [string]) { return (ConvertTo-EnglishText $obj) }
    if ($obj -is [System.Collections.IDictionary]) {
        foreach ($k in @($obj.Keys)) { $obj[$k] = ConvertTo-EnglishObject $obj[$k] }
        return $obj
    }
    if ($obj -is [pscustomobject]) {
        foreach ($prop in $obj.PSObject.Properties) {
            if ($prop.MemberType -eq 'NoteProperty') { $prop.Value = ConvertTo-EnglishObject $prop.Value }
        }
        return $obj
    }
    if ($obj -is [System.Collections.IEnumerable]) {
        $list = New-Object System.Collections.ArrayList
        foreach ($item in $obj) { [void]$list.Add((ConvertTo-EnglishObject $item)) }
        return ,$list.ToArray()
    }
    return $obj
}

if ($script:Lang -eq 'en') { $report = ConvertTo-EnglishObject $report }
    if ($script:Lang -eq 'en') {
        $jsonText = $report | ConvertTo-Json -Depth 10
        $mdText = ConvertTo-EnglishText (ConvertTo-FallbackMarkdown $report)
        $htmlText = (ConvertTo-EnglishText (ConvertTo-FallbackHtml $report)).Replace('lang="zh-CN"', 'lang="en"')
    } else {
        $jsonText = $report | ConvertTo-Json -Depth 10
        $mdText = ConvertTo-FallbackMarkdown $report
        $htmlText = ConvertTo-FallbackHtml $report
    }

    if ($script:OutputDirArg) {
        $outputDir = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($script:OutputDirArg)
    }
    else {
        $outputDir = Join-Path $currentDir 'env-check-report'
    }
    [void][IO.Directory]::CreateDirectory($outputDir)
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    $jsonPath = Join-Path $outputDir 'env-report.json'
    $mdPath = Join-Path $outputDir 'env-report.md'
    $htmlPath = Join-Path $outputDir 'env-report.html'
    [IO.File]::WriteAllText($jsonPath, $jsonText, $utf8NoBom)
    [IO.File]::WriteAllText($mdPath, $mdText, $utf8NoBom)
    [IO.File]::WriteAllText($htmlPath, $htmlText, $utf8NoBom)

function Write-FbLine {
    param([string]$Text)
    if ($script:Lang -eq 'en') { Write-Host (ConvertTo-EnglishText $Text) } else { Write-Host $Text }
}
    Write-FbLine ''
    Write-FbLine '=========================================================================='
    Write-FbLine ('   环境体检（Windows 无 Python 快速版）  ' + $script:FallbackVersion)
    Write-FbLine '=========================================================================='
    Write-FbLine ('系统  ' + $osName + ' · ' + $osVersion + ' · build ' + $osBuild + ' · ' + $systemInfo.os.bits + ' 位')
    foreach ($p in $profiles) {
        Write-FbLine ('  [' + (Get-StatusLabel $p.status) + '] ' + $p.title + '：必需项 ' + $p.required_passed + '/' + $p.required_total + ' 通过')
    }
    Write-FbLine ''
    Write-FbLine '未安装 Python，因此本次是精简版：没有网络探测、版本号、代理详情或 Git 检查。'
    Write-FbLine '报告文件：'
    foreach ($pair in @(@('HTML', $htmlPath), @('Markdown', $mdPath), @('JSON', $jsonPath))) {
        $full = $pair[1]
        $rel = ''
        try { $rel = Resolve-Path -LiteralPath $full -Relative -ErrorAction Stop } catch { $rel = '' }
        if (-not $rel -or $rel.StartsWith('..')) { $rel = ConvertTo-ShortPath $full }
        Write-FbLine ('  ' + $pair[0].PadRight(8) + ' ' + $rel)
    }
    Write-FbLine ''
    Write-FbLine '安装 Python 3.8+ 后重新运行 run-windows.cmd，可获得完整版报告：'
    Write-FbLine '  https://www.python.org/downloads/windows/'
    Write-FbLine '  winget install -e --id Python.Python.3.12'
    Write-FbLine ''
    $unready = @($profiles | Where-Object { $_.status -ne 'ready' }).Count -gt 0
    if ($script:FailOnUnready -and $unready) { exit 2 }
    exit 0
}
catch {
    $lineNo = $_.InvocationInfo.ScriptLineNumber
    Write-FbLine ('[错误] 快速体检失败（第 ' + $lineNo + ' 行）：' + $_.Exception.Message) -ForegroundColor Red
    exit 1
}
