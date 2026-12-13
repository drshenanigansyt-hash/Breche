# Contact sheet of the Unreal test captures (build/screens/unreal) into build/blender/ue_phase1.png.
#	powershell -File unreal/Tools/contact_sheet.ps1
Add-Type -AssemblyName System.Drawing
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$shots = Join-Path $root "build\screens\unreal"
$out = Join-Path $root "build\blender\ue_phase1.png"
$names = @("spawn", "door_open", "overview", "bot", "ragdoll")
$labels = @{ spawn = "Apparition (vue subjective)"; door_open = "Porte ouverte avec F"; overview = "Pavillon, vue d'ensemble"; bot = "Bots : modele, arme, teinte"; ragdoll = "Poupee de chiffon" }
$w = 640; $h = 360; $cols = 3; $pad = 8; $title = 28
$files = $names | Where-Object { Test-Path (Join-Path $shots "$_.png") }
$rows = [math]::Ceiling($files.Count / $cols)
$sheet = New-Object System.Drawing.Bitmap ($cols * ($w + $pad) + $pad), ($rows * ($h + $title + $pad) + $pad)
$g = [System.Drawing.Graphics]::FromImage($sheet)
$g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
$g.Clear([System.Drawing.Color]::FromArgb(24, 24, 26))
$font = New-Object System.Drawing.Font "Segoe UI", 12
$brush = [System.Drawing.Brushes]::White
$i = 0
foreach ($n in $files) {
	$img = [System.Drawing.Image]::FromFile((Join-Path $shots "$n.png"))
	$x = $pad + ($i % $cols) * ($w + $pad)
	$y = $pad + [math]::Floor($i / $cols) * ($h + $title + $pad)
	$g.DrawString($labels[$n], $font, $brush, $x, $y + 2)
	$g.DrawImage($img, $x, $y + $title, $w, $h)
	$img.Dispose()
	$i++
}
$sheet.Save($out, [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $sheet.Dispose()
Write-Output "sheet $out ($i images)"
