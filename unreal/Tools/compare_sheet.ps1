# Godot (left) and Unreal (right) from the same camera, one row per view of the Godot `map` test.
#	python tools\run_tests.py map --shots                       -> build/screens/map_<view>.png
#	UnrealEditor-Cmd ... -BrecheTest -BrecheShowcase -BrecheShots=build/screens/showcase -> ue_<view>.png
#	powershell -File unreal/Tools/compare_sheet.ps1 [-Views salon,cuisine] [-Out build/blender/ue_showcase.png]
param(
	[string[]]$Views = @("exterieur_rue", "exterieur_jardin", "salon", "cuisine", "cuisine_evier", "bureau",
		"hall_escalier", "chambre", "garage", "salle_de_bain", "chambre_rideaux"),
	[string]$Out = ""
)
Add-Type -AssemblyName System.Drawing
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
if ($Views.Count -eq 1) { $Views = $Views[0].Split(",") }  # -File passes "a,b" as one string
if ($Out -eq "") { $Out = Join-Path $root "build\blender\ue_showcase.png" }
elseif (-not [System.IO.Path]::IsPathRooted($Out)) { $Out = Join-Path $root $Out }
$godot = Join-Path $root "build\screens"
$ue = Join-Path $root "build\screens\showcase"
$w = 800; $h = 450; $pad = 8; $title = 26
$rows = @($Views | Where-Object { (Test-Path (Join-Path $godot "map_$_.png")) -and (Test-Path (Join-Path $ue "ue_$_.png")) })
$sheet = New-Object System.Drawing.Bitmap (2 * $w + 3 * $pad), ($rows.Count * ($h + $title + $pad) + $pad + $title)
$g = [System.Drawing.Graphics]::FromImage($sheet)
$g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
$g.Clear([System.Drawing.Color]::FromArgb(22, 22, 24))
$font = New-Object System.Drawing.Font "Segoe UI", 12
$bold = New-Object System.Drawing.Font "Segoe UI", 13, ([System.Drawing.FontStyle]::Bold)
$white = [System.Drawing.Brushes]::White
$g.DrawString("Godot 4.7", $bold, $white, $pad, 4)
$g.DrawString("Unreal 5.9", $bold, $white, 2 * $pad + $w, 4)
$i = 0
foreach ($v in $rows) {
	$y = $title + $pad + $i * ($h + $title + $pad)
	$g.DrawString($v, $font, $white, $pad, $y)
	foreach ($side in @(@(0, (Join-Path $godot "map_$v.png")), @(1, (Join-Path $ue "ue_$v.png")))) {
		$img = [System.Drawing.Image]::FromFile($side[1])
		$g.DrawImage($img, $pad + $side[0] * ($w + $pad), $y + $title - 4, $w, $h)
		$img.Dispose()
	}
	$i++
}
$sheet.Save($Out, [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $sheet.Dispose()
Write-Output "sheet $Out ($i views)"
