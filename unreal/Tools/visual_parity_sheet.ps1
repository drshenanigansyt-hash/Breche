param(
  [Parameter(Mandatory=$true)][string]$Before,
  [Parameter(Mandatory=$true)][string]$After,
  [Parameter(Mandatory=$true)][string]$Out,
  [string[]]$Views = @("hall_escalier","cuisine","salon","exterieur_rue")
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$godot = Join-Path $repo 'build\screens'
$Before = (Resolve-Path -LiteralPath $Before).Path
$After = (Resolve-Path -LiteralPath $After).Path
$w=480; $h=270; $title=29
$sheet = [System.Drawing.Bitmap]::new(3*$w,$title+$Views.Count*$h)
$g = [System.Drawing.Graphics]::FromImage($sheet)
$font = [System.Drawing.Font]::new('Segoe UI',11,[System.Drawing.FontStyle]::Bold)
try {
  $g.Clear([System.Drawing.Color]::FromArgb(26,27,30))
  $labels=@('Godot reference','Unreal before','Unreal after')
  for($j=0;$j -lt $labels.Count;$j++) { $g.DrawString($labels[$j],$font,[System.Drawing.Brushes]::White,$j*$w+12,4) }
  $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
  for($i=0;$i -lt $Views.Count;$i++){
    $v=$Views[$i]
    if($v -notmatch '^[a-z_]+$'){throw "Invalid view: $v"}
    $names=@((Join-Path $godot "map_$v.png"),(Join-Path $Before "ue_$v.png"),(Join-Path $After "ue_$v.png"))
    for($j=0;$j -lt $names.Count;$j++){
      $bmp=[System.Drawing.Bitmap]::new($names[$j])
      try {
        if($bmp.Width -ne 1600 -or $bmp.Height -ne 900){throw "Expected same 1600x900 output: $($names[$j])"}
        $g.DrawImage($bmp,$j*$w,$i*$h+$title,$w,$h)
      } finally {$bmp.Dispose()}
    }
  }
  $sheet.Save($Out,[System.Drawing.Imaging.ImageFormat]::Png)
} finally {$font.Dispose();$g.Dispose();$sheet.Dispose()}
