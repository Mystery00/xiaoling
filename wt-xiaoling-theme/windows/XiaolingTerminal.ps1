#Requires -Version 5.1
<#
.SYNOPSIS
    安装、切换或无损还原「小零 · Windows Terminal 主题」。
.DESCRIPTION
    - 首次安装自动将原有 settings.json 完整备份至 %LOCALAPPDATA%\ZeroTerminal\Xiaoling\backup-settings.json；
    - 复制图片素材到 %LOCALAPPDATA%\ZeroTerminal\Xiaoling\images\，避免仓库路径变化导致终端丢图；
    - 保留用户原有的全部快捷键、字体（如 Maple Mono NF CN）、Profiles 与自定义配置；
    - 支持 -Mode auto|dark|light、-Style sticker|scene|clean、-StickerSize sm|md|lg、-Opacity、-DryRun 与 -Restore。
#>
param(
    [ValidateSet("auto", "dark", "light")]
    [string]$Mode = "auto",

    [ValidateSet("sticker", "scene", "clean")]
    [string]$Style = "sticker",

    [ValidateSet("sm", "md", "lg")]
    [string]$StickerSize = "md",

    [double]$Opacity = -1,

    [string]$SettingsPath = "",

    [switch]$Restore,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$distDir = Join-Path $root "dist"
$manifestPath = Join-Path $distDir "manifest.json"
$installRoot = Join-Path $env:LOCALAPPDATA "ZeroTerminal\Xiaoling"
$installImgDir = Join-Path $installRoot "images"
$backupPath = Join-Path $installRoot "backup-settings.json"

function Resolve-TerminalSettingsPath {
    param([string]$ExplicitPath)
    if ($ExplicitPath) {
        if (-not (Test-Path -LiteralPath $ExplicitPath)) {
            throw "Specified settings.json not found: $ExplicitPath"
        }
        return $ExplicitPath
    }
    $candidates = @(
        (Join-Path $env:LOCALAPPDATA "Packages\Microsoft.WindowsTerminal_8wekyb3d8bbwe\LocalState\settings.json"),
        (Join-Path $env:LOCALAPPDATA "Packages\Microsoft.WindowsTerminalPreview_8wekyb3d8bbwe\LocalState\settings.json"),
        (Join-Path $env:LOCALAPPDATA "Microsoft\Windows Terminal\settings.json")
    )
    foreach ($p in $candidates) {
        if (Test-Path -LiteralPath $p) { return $p }
    }
    throw "Could not find Windows Terminal settings.json. Launch Windows Terminal once or pass -SettingsPath."
}

function Set-JsonProp {
    param([PSCustomObject]$Obj, [string]$Name, $Value)
    if ($Obj.PSObject.Properties.Match($Name).Count -gt 0) {
        $Obj.$Name = $Value
    } else {
        $Obj | Add-Member -NotePropertyName $Name -NotePropertyValue $Value
    }
}

function Remove-JsonProp {
    param([PSCustomObject]$Obj, [string]$Name)
    if ($Obj.PSObject.Properties.Match($Name).Count -gt 0) {
        $Obj.PSObject.Properties.Remove($Name)
    }
}

$targetSettings = Resolve-TerminalSettingsPath -ExplicitPath $SettingsPath

if ($Restore) {
    if (-not (Test-Path -LiteralPath $backupPath)) {
        throw "Backup not found: $backupPath"
    }
    if ($DryRun) {
        Write-Host "[DryRun] Would restore $backupPath -> $targetSettings" -ForegroundColor Yellow
        return
    }
    Copy-Item -LiteralPath $backupPath -Destination $targetSettings -Force
    Write-Host "[OK] Restored Windows Terminal settings from backup: $backupPath" -ForegroundColor Green
    return
}

if (-not (Test-Path -LiteralPath $manifestPath)) {
    Write-Host "[build] Building Xiaoling Windows Terminal assets..." -ForegroundColor Cyan
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3 -B (Join-Path $root "tools\build.py")
    } else {
        & python -B (Join-Path $root "tools\build.py")
    }
    if ($LASTEXITCODE -ne 0) { throw "Failed to build assets via tools/build.py" }
}

$manifest = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
$rawJson = Get-Content -LiteralPath $targetSettings -Raw -Encoding UTF8
$settings = $rawJson | ConvertFrom-Json

# 1. 复制素材到稳定的用户本地目录
$srcImgDir = Join-Path $distDir "images"
if (-not $DryRun) {
    New-Item -ItemType Directory -Path $installImgDir -Force | Out-Null
    Copy-Item -Path (Join-Path $srcImgDir "*") -Destination $installImgDir -Force
    if (-not (Test-Path -LiteralPath $backupPath)) {
        Copy-Item -LiteralPath $targetSettings -Destination $backupPath -Force
        Write-Host "[OK] Saved original settings backup: $backupPath" -ForegroundColor Green
    }
}

# 2. 合并安装两套 schemes 与 themes（按 name 幂等更新，保留其他用户配置）
$xiaolingSchemeNames = @($manifest.schemes | ForEach-Object { $_.name })
$existingSchemes = @()
if ($settings.PSObject.Properties.Match("schemes").Count -gt 0 -and $null -ne $settings.schemes) {
    $existingSchemes = @($settings.schemes | Where-Object { $xiaolingSchemeNames -notcontains $_.name })
}
Set-JsonProp -Obj $settings -Name "schemes" -Value @($existingSchemes + $manifest.schemes)

$xiaolingThemeNames = @($manifest.themes | ForEach-Object { $_.name })
$existingThemes = @()
if ($settings.PSObject.Properties.Match("themes").Count -gt 0 -and $null -ne $settings.themes) {
    $existingThemes = @($settings.themes | Where-Object { $xiaolingThemeNames -notcontains $_.name })
}
Set-JsonProp -Obj $settings -Name "themes" -Value @($existingThemes + $manifest.themes)

# 3. 设置窗口主题与默认配色（auto 支持系统明暗自动切换）
$lightTheme = $manifest.themeNames.light
$darkTheme = $manifest.themeNames.dark
$lightScheme = $manifest.schemeNames.light
$darkScheme = $manifest.schemeNames.dark

if ($Mode -eq "auto") {
    Set-JsonProp -Obj $settings -Name "theme" -Value ([PSCustomObject]@{ light = $lightTheme; dark = $darkTheme })
    $schemeValue = [PSCustomObject]@{ light = $lightScheme; dark = $darkScheme }
} elseif ($Mode -eq "light") {
    Set-JsonProp -Obj $settings -Name "theme" -Value $lightTheme
    $schemeValue = $lightScheme
} else {
    Set-JsonProp -Obj $settings -Name "theme" -Value $darkTheme
    $schemeValue = $darkScheme
}

if ($settings.PSObject.Properties.Match("profiles").Count -eq 0 -or $null -eq $settings.profiles) {
    Set-JsonProp -Obj $settings -Name "profiles" -Value ([PSCustomObject]@{ defaults = [PSCustomObject]@{}; list = @() })
}
if ($settings.profiles.PSObject.Properties.Match("defaults").Count -eq 0 -or $null -eq $settings.profiles.defaults) {
    Set-JsonProp -Obj $settings.profiles -Name "defaults" -Value ([PSCustomObject]@{})
}
$defaults = $settings.profiles.defaults
Set-JsonProp -Obj $defaults -Name "colorScheme" -Value $schemeValue

# 4. 配置背景图模式（右下角透明小零 / 全屏淡化场景 / 纯净配色）
if ($Style -eq "sticker") {
    $imgFile = Join-Path $installImgDir $manifest.images.stickers.$StickerSize
    $effOpacity = if ($Opacity -ge 0) { $Opacity } else { [double]$manifest.presets.sticker.opacity }
    Set-JsonProp -Obj $defaults -Name "backgroundImage" -Value $imgFile
    Set-JsonProp -Obj $defaults -Name "backgroundImageAlignment" -Value "bottomRight"
    Set-JsonProp -Obj $defaults -Name "backgroundImageStretchMode" -Value "none"
    Set-JsonProp -Obj $defaults -Name "backgroundImageOpacity" -Value ([math]::Round($effOpacity, 2))
} elseif ($Style -eq "scene") {
    $sceneKey = if ($Mode -eq "light") { "light" } else { "dark" }
    $imgFile = Join-Path $installImgDir $manifest.images.scenes.$sceneKey
    $defaultOp = if ($sceneKey -eq "light") { [double]$manifest.presets.scene.opacity_light } else { [double]$manifest.presets.scene.opacity_dark }
    $effOpacity = if ($Opacity -ge 0) { $Opacity } else { $defaultOp }
    Set-JsonProp -Obj $defaults -Name "backgroundImage" -Value $imgFile
    Set-JsonProp -Obj $defaults -Name "backgroundImageAlignment" -Value "right"
    Set-JsonProp -Obj $defaults -Name "backgroundImageStretchMode" -Value "uniformToFill"
    Set-JsonProp -Obj $defaults -Name "backgroundImageOpacity" -Value ([math]::Round($effOpacity, 2))
} else {
    Remove-JsonProp -Obj $defaults -Name "backgroundImage"
    Remove-JsonProp -Obj $defaults -Name "backgroundImageAlignment"
    Remove-JsonProp -Obj $defaults -Name "backgroundImageStretchMode"
    Remove-JsonProp -Obj $defaults -Name "backgroundImageOpacity"
}

# 5. 若某内置 Profile 存在仅覆盖亮色为 "One Half Dark" 的旧残余配置，则移除以便继承 defaults
if ($settings.profiles.PSObject.Properties.Match("list").Count -gt 0 -and $null -ne $settings.profiles.list) {
    foreach ($prof in $settings.profiles.list) {
        if ($prof.PSObject.Properties.Match("colorScheme").Count -gt 0 -and $prof.colorScheme -is [PSCustomObject]) {
            $props = @($prof.colorScheme.PSObject.Properties.Name)
            if ($props.Count -eq 1 -and $props[0] -eq "light" -and $prof.colorScheme.light -eq "One Half Dark") {
                Remove-JsonProp -Obj $prof -Name "colorScheme"
            }
        }
    }
}

$outputJson = $settings | ConvertTo-Json -Depth 16
# 验证生成的 JSON 可无损回读
$null = $outputJson | ConvertFrom-Json

if ($DryRun) {
    Write-Host "[DryRun] Target: $targetSettings" -ForegroundColor Yellow
    Write-Host "[DryRun] Mode=$Mode, Style=$Style, StickerSize=$StickerSize" -ForegroundColor Yellow
    Write-Host "[DryRun] Verified valid JSON ($($outputJson.Length) chars), no files modified." -ForegroundColor Green
    return
}

$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText($targetSettings, $outputJson + "`n", $utf8NoBom)

Write-Host ""
Write-Host "[OK] Installed Xiaoling Windows Terminal theme!" -ForegroundColor Green
Write-Host ("     Mode   : " + $Mode)
Write-Host ("     Style  : " + $Style + $(if ($Style -eq "sticker") { " ($StickerSize)" } else { "" }))
Write-Host ("     Config : " + $targetSettings)
Write-Host ("     Backup : " + $backupPath)
Write-Host "Windows Terminal will hot-reload automatically." -ForegroundColor Cyan
