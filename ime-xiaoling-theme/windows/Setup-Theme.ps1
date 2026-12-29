#Requires -Version 5.1
<#
.SYNOPSIS
    小零 · Windows 11 微软拼音自定义主题配置助手（只读检查 + 设置引导 + 一键复制色值）。
.DESCRIPTION
    Windows 11 将自定义文本输入主题图片缓存在受保护的 MicrosoftWindows.Client.CBS AppX 容器中，
    本脚本不篡改系统受保护的二进制配置，而是：
    1. 校验微软拼音是否启用了现代候选窗界面（未误开旧版兼容性模式）；
    2. 如尚未生成 dist/ 交付图，则自动调用 tools/build.py 生成；
    3. 自动打开「设置 -> 个性化 -> 文本输入」并在资源管理器中定位目标 2736x1539 底图；
    4. 提供交互式快捷复制菜单，按数字键即可将各项精确 Hex 色值复制到剪贴板。
#>
param(
    [ValidateSet("light", "dark")]
    [string]$Mode = "light",
    [switch]$OpenPreview,
    [switch]$NoInteractive
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$distDir = Join-Path $root "dist"
$configPath = Join-Path $distDir "themes.json"

if (-not (Test-Path -LiteralPath $configPath)) {
    Write-Host "[build] Generating 2736x1539 theme assets and preview..." -ForegroundColor Cyan
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3 -B (Join-Path $root "tools\build.py")
    } else {
        & python -B (Join-Path $root "tools\build.py")
    }
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to run tools/build.py. Make sure Python 3.10+ and Pillow are installed."
    }
}

$data = Get-Content -LiteralPath $configPath -Raw -Encoding UTF8 | ConvertFrom-Json
$theme = $data.themes.$Mode
if ($null -eq $theme) { throw "Unknown theme mode: $Mode" }

$imgJpg = Join-Path $distDir ($theme.output_stem + ".jpg")
$previewHtml = Join-Path $distDir "预览与配置.html"
if (-not (Test-Path -LiteralPath $imgJpg)) {
    throw "Theme image not found: $imgJpg"
}

Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ("  " + $theme.name) -ForegroundColor Green
Write-Host "============================================================" -ForegroundColor Cyan

# 1. 只读检查微软拼音是否误开旧版兼容模式
$chsReg = "HKCU:\Software\Microsoft\InputMethod\Settings\CHS"
if (Test-Path $chsReg) {
    $props = Get-ItemProperty -Path $chsReg -ErrorAction SilentlyContinue
    $legacyFlag = $props.'Enable Old Version'
    if ($null -ne $legacyFlag -and $legacyFlag -ne 0) {
        Write-Host "[WARN] 检测到微软拼音可能启用了旧版兼容性模式，自定义主题可能不会生效。" -ForegroundColor Yellow
        Write-Host "       请先在「设置 -> 时间和语言 -> 语言和区域 -> 中文(简体) -> 微软拼音 -> 常规」中关闭「兼容性」。" -ForegroundColor Yellow
    } else {
        Write-Host "[OK]   微软拼音处于现代界面状态，支持 Windows 11 自定义主题。" -ForegroundColor Green
    }
}

$w = $theme.win11
$brightHint = if ($Mode -eq "light") { "滑块保持居中（或略向右）" } else { "滑块居中或略向左调暗" }
Write-Host ""
Write-Host "目标底图（2736 x 1539，对齐系统原生规格）：" -ForegroundColor White
Write-Host ("  " + $imgJpg) -ForegroundColor Cyan
Write-Host ""
Write-Host "Windows 11「个性化 -> 文本输入 -> 自定义主题」逐项对应参数：" -ForegroundColor White
Write-Host ("  [1] 背景色                    : " + $w.window_bg)
Write-Host ("  [2] 背景图片 -> 选择图片      : " + $imgJpg)
Write-Host ("      背景图片 -> 选择契合度    : " + $w.image_fit + "    |    图像亮度: " + $brightHint)
Write-Host ("  [3] 主题色                    : " + $w.accent)
Write-Host ("  [4] 文本颜色                  : " + $w.key_text)
Write-Host ("  [5] 触摸键盘(展开按需)按键底色 : " + $w.key_bg + "  (不透明度 " + $w.key_bg_opacity + "%)")
Write-Host ("  [*] 候选窗口(简体中文)        : 可展开按个人习惯调大候选字号")
Write-Host ""

if ($NoInteractive) {
    return
}

# 打开系统设置页与资源管理器（直接定位选中目标图片）
Start-Process "ms-settings:personalization-textinput"
Start-Process "explorer.exe" -ArgumentList ("/select,`"" + $imgJpg + "`"")
if ($OpenPreview -and (Test-Path -LiteralPath $previewHtml)) {
    Start-Process $previewHtml
}

Write-Host "已打开「个性化 -> 文本输入」设置页，并在资源管理器中选中了底图。" -ForegroundColor Green
Write-Host "按数字键 1-5 一键复制对应值（或路径），按 P 打开离线预览页，按 Q 退出：" -ForegroundColor Yellow

while ($true) {
    $key = Read-Host "选择 [1/2/3/4/5/P/Q]"
    switch ($key.Trim().ToUpperInvariant()) {
        "1" { Set-Clipboard -Value $w.window_bg; Write-Host "  已复制 背景色: $($w.window_bg)" -ForegroundColor Green }
        "2" { Set-Clipboard -Value $imgJpg; Write-Host "  已复制 背景图片路径: $imgJpg" -ForegroundColor Green }
        "3" { Set-Clipboard -Value $w.accent; Write-Host "  已复制 主题色: $($w.accent)" -ForegroundColor Green }
        "4" { Set-Clipboard -Value $w.key_text; Write-Host "  已复制 文本颜色: $($w.key_text)" -ForegroundColor Green }
        "5" { Set-Clipboard -Value $w.key_bg; Write-Host "  已复制 触摸键盘按键底色: $($w.key_bg)" -ForegroundColor Green }
        "P" { if (Test-Path -LiteralPath $previewHtml) { Start-Process $previewHtml; Write-Host "  已打开离线预览页。" -ForegroundColor Cyan } }
        "Q" { break }
        default { Write-Host "  请输入 1-5、P 或 Q。" -ForegroundColor DarkYellow }
    }
    if ($key.Trim().ToUpperInvariant() -eq "Q") { break }
}
