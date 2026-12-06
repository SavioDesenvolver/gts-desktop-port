param(
  [string]$Out = "lot.png",
  [int]$Wait = 42,
  [int]$Key = 0x26,
  [int]$DriveMs = 9000,
  [switch]$NoDrive
)

$ErrorActionPreference = "SilentlyContinue"
$game = "C:\Users\savio\Desktop\codigos\jogos\gts-port\game"

Get-Process -Name GTS | Stop-Process -Force
Start-Sleep -Seconds 1
Remove-Item "$game\player.log" -ErrorAction SilentlyContinue
$proc = Start-Process "$game\GTS.exe" -ArgumentList "-logFile", "$game\player.log", "-screen-width", "1366", "-screen-height", "768", "-screen-fullscreen", "0" -WorkingDirectory $game -PassThru
Start-Sleep -Seconds $Wait

Add-Type @'
using System;
using System.Text;
using System.Runtime.InteropServices;
public class LT {
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr l);
  [DllImport("user32.dll")] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out R r);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint f);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x,int y,int cx,int cy,uint flags);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(int f, int dx, int dy, uint d, IntPtr e);
  [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte sc, int f, IntPtr e);
  public struct R { public int L, T, Ri, B; }
  public static IntPtr Find(uint pid){ IntPtr found=IntPtr.Zero; EnumWindows(delegate(IntPtr h, IntPtr l){ uint p; GetWindowThreadProcessId(h,out p);
    if(p==pid){ var t=new StringBuilder(300); GetWindowText(h,t,300); if(t.ToString().Contains("Grand Truck")) found=h; } return true; }, IntPtr.Zero); return found; }
  public static string Rect(IntPtr h){ R r; GetWindowRect(h,out r); return (r.Ri-r.L)+"x"+(r.B-r.T); }
  public static void PKeyDown(int vk){ keybd_event((byte)vk,0,0,IntPtr.Zero); }
  public static void PKeyUp(int vk){ keybd_event((byte)vk,0,2,IntPtr.Zero); }
  public static void PKey(int vk){ PKeyDown(vk); System.Threading.Thread.Sleep(140); PKeyUp(vk); }
  public static void PClick(int x, int y){ SetCursorPos(x,y); System.Threading.Thread.Sleep(180);
    mouse_event(2,0,0,0,IntPtr.Zero); System.Threading.Thread.Sleep(140); mouse_event(4,0,0,0,IntPtr.Zero); }
  public static void Shot(IntPtr h, string path){ R r; GetWindowRect(h,out r); int w=r.Ri-r.L, hh=r.B-r.T;
    if (w < 320) return;
    var bmp=new System.Drawing.Bitmap(w,hh); var g=System.Drawing.Graphics.FromImage(bmp); IntPtr hdc=g.GetHdc();
    PrintWindow(h,hdc,2); g.ReleaseHdc(hdc); g.Dispose(); bmp.Save(path, System.Drawing.Imaging.ImageFormat.Png); bmp.Dispose(); }
}
'@ -ReferencedAssemblies System.Drawing

$p = Get-Process -Id $proc.Id
$h = [LT]::Find([uint32]$p.Id)
[LT]::ShowWindow($h, 9) | Out-Null
[LT]::SetWindowPos($h, [IntPtr](-1), 0, 0, 1366, 768, 0x0040) | Out-Null
[LT]::SetForegroundWindow($h) | Out-Null
Start-Sleep -Seconds 1
Write-Host "rect=$([LT]::Rect($h))"

[LT]::PKey(0x0D)                       # Enter: disclaimer
Start-Sleep -Seconds 7
[LT]::Shot($h, "$env:TEMP\${Out}-1showroom.png")

[LT]::PClick(150, 520)                 # Jobs
Start-Sleep -Seconds 3
[LT]::Shot($h, "$env:TEMP\${Out}-2jobs.png")

[LT]::PClick(895, 690)                 # Select
Start-Sleep -Seconds 3
[LT]::Shot($h, "$env:TEMP\${Out}-3selected.png")

[LT]::PKey(0x0D)                       # confirma
Start-Sleep -Seconds 10
[LT]::Shot($h, "$env:TEMP\${Out}-4accepted.png")

[LT]::PClick(895, 690)                 # Drive
Start-Sleep -Seconds 10
[LT]::Shot($h, "$env:TEMP\${Out}-5cabin.png")

[LT]::PKey(0x43)                       # C: camera externa
Start-Sleep -Seconds 2

if (-not $NoDrive) {
  $vk = [int]$Key
  [LT]::PKey(0x45)                     # E: motor
  Start-Sleep -Milliseconds 900
  [LT]::PKeyDown($vk)
  Start-Sleep -Milliseconds $DriveMs
  [LT]::PKeyUp($vk)
  Start-Sleep -Milliseconds 800
  [LT]::PKeyDown(0x28)                 # freia
  Start-Sleep -Milliseconds 1800
  [LT]::PKeyUp(0x28)
  Start-Sleep -Seconds 2
}

[LT]::Shot($h, "$env:TEMP\$Out.png")
[LT]::SetWindowPos($h, [IntPtr](-2), 0, 0, 1366, 768, 0x0040) | Out-Null
Write-Host "rect final $([LT]::Rect($h)) -> $env:TEMP\$Out.png"
Get-Content "$game\player.log" -Tail 4
