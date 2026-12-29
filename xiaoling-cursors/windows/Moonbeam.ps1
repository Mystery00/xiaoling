#Requires -Version 5.1
param(
    [ValidateSet(32, 48, 64, 96)][int]$Size = 64,
    [switch]$Restore
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$theme = '小零 · 月光信号'
$root = Join-Path $env:LOCALAPPDATA 'ZeroCursors\Xiaoling-Moonbeam'
$backup = Join-Path $root 'Previous.json'
$roles = @(
    'Arrow', 'Help', 'AppStarting', 'Wait', 'Crosshair', 'IBeam', 'NWPen', 'No',
    'SizeNS', 'SizeWE', 'SizeNWSE', 'SizeNESW', 'SizeAll', 'UpArrow', 'Hand', 'Pin', 'Person'
)
$names = $roles + @('', 'Scheme Source', 'CursorBaseSize', $theme)

Add-Type -Namespace Xiaoling -Name Desktop -MemberDefinition @'
[System.Runtime.InteropServices.DllImport("user32.dll", SetLastError=true)]
public static extern bool SystemParametersInfoW(uint action, uint param, System.IntPtr value, uint flags);
'@

function Update-DesktopCursors {
    if (-not [Xiaoling.Desktop]::SystemParametersInfoW(0x57, 0, [IntPtr]::Zero, 2)) {
        throw 'Windows could not reload the cursor scheme.'
    }
}

function Copy-MoonbeamFiles {
    # 目录名由这套文件的校验清单决定。换大小时复用，升级时不覆盖旧版。
    $manifest = Join-Path $PSScriptRoot 'SHA256SUMS'
    $id = (Get-FileHash -LiteralPath $manifest -Algorithm SHA256).Hash.Substring(0, 16)
    $folder = Join-Path $root $id
    $lines = @(Get-Content -LiteralPath $manifest -Encoding ASCII)
    [void][IO.Directory]::CreateDirectory($folder)
    foreach ($role in $roles) {
        $name = "$role.ani"
        $source = Join-Path $PSScriptRoot "Cursors\$name"
        $file = Join-Path $folder $name
        $hash = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash
        if ($lines -notcontains "$hash  $name") { throw "Checksum error: $name" }
        if (-not [IO.File]::Exists($file)) {
            [IO.File]::Copy($source, $file)
        }
        if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $hash) {
            throw "Checksum error: $file"
        }
        $file
    }
}

function Get-CursorSnapshot {
    # 记录值原本是否存在、类型及未展开的环境变量，包含方案列表中的同名条目。
    foreach ($name in $names) {
        $key = if ($name -eq $theme) { $schemes } else { $cursors }
        $kind = 'Absent'
        $value = $key.GetValue($name, $null, 'DoNotExpandEnvironmentNames')
        if ($null -ne $value) {
            $kind = $key.GetValueKind($name).ToString()
            if ($kind -notin @('String', 'ExpandString', 'DWord')) {
                throw "Unsupported registry value type: $name"
            }
        }
        [pscustomobject]@{ Name = $name; Kind = $kind; Value = $value }
    }
}

function Read-CursorSnapshot {
    $saved = Get-Content -LiteralPath $backup -Encoding UTF8 -Raw | ConvertFrom-Json
    if ($saved.Count -ne $names.Count) { throw 'Incomplete cursor backup.' }
    for ($i = 0; $i -lt $names.Count; $i++) {
        if ($saved[$i].Name -cne $names[$i] -or
            $saved[$i].Kind -notin @('Absent', 'String', 'ExpandString', 'DWord')) {
            throw 'Invalid cursor backup.'
        }
    }
    $saved
}

function Set-CursorSnapshot($Snapshot) {
    foreach ($item in $Snapshot) {
        $key = if ($item.Name -eq $theme) { $schemes } else { $cursors }
        if ($item.Kind -eq 'Absent') {
            $key.DeleteValue($item.Name, $false)
        } else {
            $key.SetValue($item.Name, $item.Value, $item.Kind)
        }
    }
}

if (-not $Restore) {
    $paths = @(Copy-MoonbeamFiles)
} elseif (-not [IO.File]::Exists($backup)) {
    throw 'No previous scheme was saved for this user.'
}
$cursors = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Control Panel\Cursors', $true)
$schemes = $cursors.CreateSubKey('Schemes')
try {
    $before = @(Get-CursorSnapshot)
    $ours = ([string]$cursors.GetValue('Arrow')).StartsWith("$root\", [StringComparison]::OrdinalIgnoreCase)
    if (-not $Restore -and (-not [IO.File]::Exists($backup) -or -not $ours)) {
        $before | ConvertTo-Json | Set-Content -LiteralPath $backup -Encoding UTF8
    }
    $saved = @(Read-CursorSnapshot)
    try {
        if ($Restore) {
            Set-CursorSnapshot $saved
        } else {
            $schemes.SetValue($theme, ($paths -join ','), 'ExpandString')
            for ($i = 0; $i -lt $roles.Count; $i++) {
                $cursors.SetValue($roles[$i], $paths[$i], 'ExpandString')
            }
            $cursors.SetValue('', $theme, 'String')
            $cursors.SetValue('Scheme Source', 1, 'DWord')
            $cursors.SetValue('CursorBaseSize', $Size, 'DWord')
        }
        Update-DesktopCursors
    } catch {
        Set-CursorSnapshot $before
        Update-DesktopCursors
        throw
    }
    if ($Restore) {
        Write-Host 'Previous cursor settings restored.'
    } else {
        Write-Host "Xiaoling Moonbeam installed for the current user ($Size px)."
    }
} finally {
    $schemes.Dispose()
    $cursors.Dispose()
}
