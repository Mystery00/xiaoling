param(
    [string]$JdkHome = $env:JAVA_HOME,
    [string]$HostHome = $env:SPW_HOME,
    [switch]$Offline,
    [switch]$SkipHostCheck
)

$ErrorActionPreference = 'Stop'
$previousJava = $env:JAVA_HOME

# 优先用显式配置的 JDK。也支持复用相邻项目的本地工具链，不改系统环境变量。
if (-not $JdkHome) {
    $roots = @(
        "$PSScriptRoot\.tools\jdk25",
        "$PSScriptRoot\..\spw-navidrome-plugin\.tools\jdk25",
        "D:\IdeaProjects\spw-navidrome-plugin\.tools\jdk25",
        "$env:USERPROFILE\.jdks"
    )
    $JdkHome = Get-ChildItem -LiteralPath $roots -Directory -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match '25\.' -and (Test-Path -LiteralPath "$($_.FullName)\bin\javac.exe") } |
        Select-Object -First 1 -ExpandProperty FullName
}
if (-not $JdkHome -or -not (Test-Path -LiteralPath "$JdkHome\bin\javac.exe")) {
    throw 'Set JAVA_HOME or -JdkHome to a JDK 25 directory.'
}

if (-not $SkipHostCheck) {
    if (-not $HostHome) {
        $executable = Get-Process -Name 'Salt Player for Windows' -ErrorAction SilentlyContinue |
            Where-Object { $_.Path } | Select-Object -First 1 -ExpandProperty Path
        if ($executable) {
            $HostHome = Split-Path -Parent $executable
        }
    }
    # 播放器未运行时，按 Steam 登记的游戏库路径查找。
    if (-not $HostHome) {
        $steam = Get-ItemPropertyValue -LiteralPath 'HKCU:\Software\Valve\Steam' -Name SteamPath -ErrorAction SilentlyContinue
        $libraries = "$steam\steamapps\libraryfolders.vdf"
        if ($steam -and (Test-Path -LiteralPath $libraries)) {
            foreach ($line in Get-Content -LiteralPath $libraries -Encoding UTF8) {
                if ($line -match '^\s*"path"\s+"([^"]+)"') {
                    $library = $Matches[1].Replace('\\', '\')
                    $candidate = "$library\steamapps\common\Salt Player for Windows"
                    if (Test-Path -LiteralPath "$candidate\app\ffmpeg-x64.dll") {
                        $HostHome = $candidate
                        break
                    }
                }
            }
        }
    }
    if (-not $HostHome -or -not (Test-Path -LiteralPath "$HostHome\app\ffmpeg-x64.dll")) {
        throw 'Set SPW_HOME or -HostHome to an SPW installation, or use -SkipHostCheck for a standalone build.'
    }
    $HostHome = (Resolve-Path -LiteralPath $HostHome).Path
}

Push-Location -LiteralPath $PSScriptRoot
try {
    $env:JAVA_HOME = (Resolve-Path -LiteralPath $JdkHome).Path
    $buildArgs = @('--console=plain', 'check', 'plugin')
    if ($Offline) { $buildArgs += '--offline' }
    & .\gradlew.bat @buildArgs
    if ($LASTEXITCODE -ne 0) { throw "Gradle build failed: $LASTEXITCODE" }

    $verifyArgs = @('scripts/verify-package.py')
    if (-not $SkipHostCheck) { $verifyArgs += @('--host', $HostHome) }
    & python @verifyArgs
    if ($LASTEXITCODE -ne 0) { throw "Package verification failed: $LASTEXITCODE" }
} finally {
    $env:JAVA_HOME = $previousJava
    Pop-Location
}
