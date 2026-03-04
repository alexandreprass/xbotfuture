Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

# Ativa o Chrome/Grok
$wshell = New-Object -ComObject wscript.shell
$wshell.AppActivate('Grok')
Start-Sleep -Milliseconds 1500

# Move mouse para area da resposta do Grok e tenta clicar no botao copiar
# Botao copiar no Grok geralmente fica no canto inferior direito da resposta
# Tenta coordenadas aproximadas
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class Mouse {
    [DllImport("user32.dll")]
    public static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll")]
    public static extern void mouse_event(int dwFlags, int dx, int dy, int cButtons, int dwExtraInfo);
    public const int MOUSEEVENTF_LEFTDOWN = 0x02;
    public const int MOUSEEVENTF_LEFTUP = 0x04;
    public static void Click(int x, int y) {
        SetCursorPos(x, y);
        mouse_event(MOUSEEVENTF_LEFTDOWN, x, y, 0, 0);
        System.Threading.Thread.Sleep(100);
        mouse_event(MOUSEEVENTF_LEFTUP, x, y, 0, 0);
    }
}
"@

# Clica no botao copiar (posicao aproximada no Grok - canto inferior da resposta)
[Mouse]::Click(150, 600)
Start-Sleep -Milliseconds 500

# Le o clipboard
$texto = [System.Windows.Forms.Clipboard]::GetText()
Write-Host "CLIPBOARD: $texto"
