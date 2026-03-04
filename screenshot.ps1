Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.Windows.Forms

# Ativa o Chrome
$wshell = New-Object -ComObject wscript.shell
$wshell.AppActivate('Grok')
Start-Sleep -Milliseconds 1500

# Tira screenshot
$bounds = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$bitmap = New-Object System.Drawing.Bitmap($bounds.Width, $bounds.Height)
$graphics = [System.Drawing.Graphics]::FromImage($bitmap)
$graphics.CopyFromScreen($bounds.Location, [System.Drawing.Point]::Empty, $bounds.Size)
$bitmap.Save("C:\freqtrade-bot\screenshot.png", [System.Drawing.Imaging.ImageFormat]::Png)
Write-Host "Screenshot salvo! Resolucao: $($bounds.Width)x$($bounds.Height)"
