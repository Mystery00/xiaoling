# 只转换文件格式，保留生成的完整取景与分辨率。使用全新位图，避免带入元数据。
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$root = Split-Path -Parent $PSScriptRoot
$dest = Join-Path $root 'release/壁纸'
New-Item -ItemType Directory -Path $dest -Force | Out-Null
$jpeg = [System.Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() |
    Where-Object { $_.MimeType -eq 'image/jpeg' }
$quality = [System.Drawing.Imaging.EncoderParameters]::new(1)
$quality.Param[0] = [System.Drawing.Imaging.EncoderParameter]::new([System.Drawing.Imaging.Encoder]::Quality, [long]96)
try {
    foreach ($file in Get-ChildItem -LiteralPath (Join-Path $root 'art') -Filter '*.png' -File) {
        $photo = [System.Drawing.Image]::FromFile($file.FullName)
        try {
            $target = Join-Path $dest ($file.BaseName + '.jpg')
            $raster = [System.Drawing.Bitmap]::new($photo.Width, $photo.Height, [System.Drawing.Imaging.PixelFormat]::Format24bppRgb)
            try {
                $g = [System.Drawing.Graphics]::FromImage($raster)
                try { $g.DrawImageUnscaled($photo, 0, 0) } finally { $g.Dispose() }
                $raster.Save($target, $jpeg, $quality)
                Write-Output ("Encoded JPEG {0}x{1}" -f $raster.Width, $raster.Height)
            } finally { $raster.Dispose() }
        } finally { $photo.Dispose() }
    }
} finally { $quality.Dispose() }
