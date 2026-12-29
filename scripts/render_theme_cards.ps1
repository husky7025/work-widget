# Render native Tk sprite sheets from the four approved design references.
param([Parameter(Mandatory=$true)][string]$References)
Add-Type -AssemblyName System.Drawing
$target = Join-Path $PSScriptRoot "../src/widget"
function Write-CardSheet($key,$prefix,$xs,$widths,$top,$height,$bottom,$rowHeight,$titleBox,$titleWidth,$titleHeight) {
    $file = Get-ChildItem -LiteralPath $References -Filter "exec-$prefix*.png" | Select-Object -First 1
    $src = [Drawing.Bitmap]::new($file.FullName)
    if($src.Width -ne 1774 -or $src.Height -ne 887){throw 'Unexpected reference size'}
    $sizes = @(42,51,60,72,75,90,120)
    $sheet = [Drawing.Bitmap]::new(12*120, ($sizes|Measure-Object -Sum).Sum)
    $g = [Drawing.Graphics]::FromImage($sheet)
    $g.InterpolationMode = [Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $g.PixelOffsetMode = [Drawing.Drawing2D.PixelOffsetMode]::HighQuality
    $row = 0
    foreach($n in $sizes){
        function Draw-Region($col,$dx,$dy,$dw,$dh,$sx,$sy,$sw,$sh){
            $dst=[Drawing.RectangleF]::new($n*($col+$dx/60),$row+$n*$dy/60,$n*$dw/60,$n*$dh/60)
            $from=[Drawing.RectangleF]::new($sx,$sy,$sw,$sh)
            $g.DrawImage($src,$dst,$from,[Drawing.GraphicsUnit]::Pixel)
        }
        for($j=0;$j -lt 5;$j++){
            $width=$widths[$j]
            Draw-Region $j 0 0 60 60 ($xs[$j]-4) ($bottom-4) ($width+8) ($rowHeight+8)
            # Live dropdown indicators are drawn by the canvas.
            if($j -in 1,2,4){
                Draw-Region $j 44 3 13 10 ($xs[0]-4+44*($widths[0]+8)/60) ($bottom-4+3*($rowHeight+8)/60) (13*($width+8)/60) (10*($rowHeight+8)/60)
            }
        }
        # Three-slice empty count card, with no baked-in digits or captions.
        $x=$xs[5]-4
        $y=$top-4
        $w=$widths[5]+8
        $h=$height+8
        Draw-Region 5 0 0 60 7 $x $y $w ($h*.116)
        Draw-Region 5 0 6 60 49 $x ($y+$h*.08) $w ($h*.025)
        Draw-Region 5 0 54 60 6 $x ($y+$h*.90) $w ($h*.10)
        Draw-Region 5 0 6 6 48 $x ($y+$h*.10) ($w*.10) ($h*.80)
        Draw-Region 5 54 6 6 48 ($x+$w*.90) ($y+$h*.10) ($w*.10) ($h*.80)
        # Native title, with the paper flower and washi tape in their own slots.
        Draw-Region 6 0 0 $titleWidth $titleHeight $titleBox[0] $titleBox[1] $titleBox[2] $titleBox[3]
        if($key -eq 'paper'){Draw-Region 8 0 0 100 15 662 25 472 53}
        $row += $n
    }
    $sheet.Save((Join-Path $target "icons-$key.png"),[Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose()
    $sheet.Dispose()
    $src.Dispose()
}
Write-CardSheet apple c66f81 @(100,374,635,896,1156,1417) @(259,246,246,245,245,260) 197 252 480 268 @(105,94,214,80) 53 19
Write-CardSheet toss 5405fa @(63,349,627,900,1174,1448) @(271,259,255,256,256,267) 197 273 499 293 @(67,79,260,84) 60 19
Write-CardSheet paper ef7a19 @(51,341,619,895,1172,1451) @(276,262,263,261,263,270) 192 268 496 296 @(88,67,375,85) 87 19
Write-CardSheet dark 3fafca @(77,359,629,897,1164,1435) @(267,255,253,252,255,265) 213 252 488 263 @(90,96,222,77) 54 19
