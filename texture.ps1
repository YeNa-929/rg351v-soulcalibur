# Compile a renderer-ready RGBA8 texture using Windows WIC area sampling.
Add-Type -AssemblyName PresentationCore
$src = [Windows.Media.Imaging.BitmapFrame]::Create([uri](Resolve-Path "$PSScriptRoot/pilastube/rosa.png").Path)
$scale = [Windows.Media.ScaleTransform]::new(44.0/$src.PixelWidth,44.0/$src.PixelHeight)
$premul = [Windows.Media.Imaging.FormatConvertedBitmap]::new($src,[Windows.Media.PixelFormats]::Pbgra32,$null,0)
$scaled = [Windows.Media.Imaging.TransformedBitmap]::new($premul,$scale)
$tex = [Windows.Media.Imaging.FormatConvertedBitmap]::new($scaled,[Windows.Media.PixelFormats]::Bgra32,$null,0)
$bytes = [byte[]]::new(44*44*4)
$tex.CopyPixels($bytes,176,0)
[IO.File]::WriteAllBytes("$PSScriptRoot/pilastube/rosa.bgra",$bytes)
