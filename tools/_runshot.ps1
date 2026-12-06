param(
  [string]$Out = "shot.png",
  [int]$Wait = 40,
  [switch]$Drive,
  [switch]$Showroom,
  [int]$Forward = 3500,
  [int]$TurnLeft = 0,
  [int]$JobsX = -1,
  [int]$JobsY = -1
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
public class RS {
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr l);
  [DllImport("user32.dll")] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out R r);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint f);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x,int y,int cx,int cy,uint flags);
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint msg, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(int f, int dx, int dy, uint d, IntPtr e);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte sc, int f, IntPtr e);
  public struct R { public int L, T, Ri, B; }
  public static IntPtr Find(uint pid){ IntPtr found=IntPtr.Zero; EnumWindows(delegate(IntPtr h, IntPtr l){ uint p; GetWindowThreadProcessId(h,out p);
    if(p==pid){ var t=new StringBuilder(300); GetWindowText(h,t,300); if(t.ToString().Contains("Grand Truck")) found=h; } return true; }, IntPtr.Zero); return found; }
  public static string Rect(IntPtr h){ R r; GetWindowRect(h,out r); return (r.Ri-r.L)+"x"+(r.B-r.T); }
  public static void KeyDown(IntPtr h, int vk){ PostMessage(h, 0x100, (IntPtr)vk, (IntPtr)0); }
  public static void KeyUp(IntPtr h, int vk){ PostMessage(h, 0x101, (IntPtr)vk, (IntPtr)0); }
  public static void Key(IntPtr h, int vk){ KeyDown(h,vk); System.Threading.Thread.Sleep(120); KeyUp(h,vk); }
  public static void Click(IntPtr h, int x, int y){ IntPtr lp=(IntPtr)((y<<16)|(x & 0xFFFF));
    PostMessage(h, 0x200, (IntPtr)0, lp); System.Threading.Thread.Sleep(60);
    PostMessage(h, 0x201, (IntPtr)1, lp); System.Threading.Thread.Sleep(120);
    PostMessage(h, 0x202, (IntPtr)0, lp); }
  public static void PClick(int x, int y){ SetCursorPos(x,y); System.Threading.Thread.Sleep(200);
    mouse_event(2,0,0,0,IntPtr.Zero); System.Threading.Thread.Sleep(150);
    mouse_event(4,0,0,0,IntPtr.Zero); }
  public static void PKeyDown(int vk){ keybd_event((byte)vk,0,0,IntPtr.Zero); }
  public static void PKeyUp(int vk){ keybd_event((byte)vk,0,2,IntPtr.Zero); }
  public static void PKey(int vk){ PKeyDown(vk); System.Threading.Thread.Sleep(150); PKeyUp(vk); }
  public static void Shot(IntPtr h, string path){ R r; GetWindowRect(h,out r); int w=r.Ri-r.L, hh=r.B-r.T;
    if (w < 320) return;
    var bmp=new System.Drawing.Bitmap(w,hh); var g=System.Drawing.Graphics.FromImage(bmp); IntPtr hdc=g.GetHdc();
    PrintWindow(h,hdc,2); g.ReleaseHdc(hdc); g.Dispose(); bmp.Save(path, System.Drawing.Imaging.ImageFormat.Png); bmp.Dispose(); }
}
'@ -ReferencedAssemblies System.Drawing

$p = Get-Process -Id $proc.Id
$h = [RS]::Find([uint32]$p.Id)
[RS]::ShowWindow($h, 9) | Out-Null
[RS]::SetWindowPos($h, [IntPtr]::Zero, 0, 0, 1366, 768, 0x0040) | Out-Null
Start-Sleep -Seconds 1
Write-Host "rect=$([RS]::Rect($h))"
[RS]::Shot($h, "$env:TEMP\${Out}-a.png")
[RS]::Key($h, 13)                 # Enter dispensa disclaimer
Start-Sleep -Seconds 7
[RS]::Shot($h, "$env:TEMP\${Out}-b.png")

if ($Showroom) {
  Copy-Item "$env:TEMP\${Out}-b.png" "$env:TEMP\$Out.png" -Force
  if ($JobsX -ge 0 -and $JobsY -ge 0) {
    [RS]::SetWindowPos($h, [IntPtr](-1), 0, 0, 1366, 768, 0x0040) | Out-Null
    [RS]::SetForegroundWindow($h) | Out-Null
    Start-Sleep -Milliseconds 500
    [RS]::PClick($JobsX, $JobsY)
    Start-Sleep -Seconds 2
    [RS]::Shot($h, "$env:TEMP\$Out.png")
    [RS]::SetWindowPos($h, [IntPtr](-2), 0, 0, 1366, 768, 0x0040) | Out-Null
  }
  Write-Host "rect final $([RS]::Rect($h)) -> $env:TEMP\$Out.png"
  exit 0
}

[RS]::SetWindowPos($h, [IntPtr](-1), 0, 0, 1366, 768, 0x0040) | Out-Null
Start-Sleep -Milliseconds 500
[RS]::SetForegroundWindow($h) | Out-Null
Start-Sleep -Milliseconds 400
[RS]::PClick(895, 690)            # botao Drive
Start-Sleep -Milliseconds 300
[RS]::SetWindowPos($h, [IntPtr](-2), 0, 0, 1366, 768, 0x0040) | Out-Null
Start-Sleep -Seconds 12
[RS]::Shot($h, "$env:TEMP\${Out}-c.png")

[RS]::Key($h, 0x43)               # C: camera externa
Start-Sleep -Seconds 2
[RS]::Shot($h, "$env:TEMP\${Out}-ext.png")

if ($Drive) {
  [RS]::SetWindowPos($h, [IntPtr](-1), 0, 0, 1366, 768, 0x0040) | Out-Null
  [RS]::SetForegroundWindow($h) | Out-Null
  Start-Sleep -Milliseconds 600
  [RS]::PKey(0x45)                # E: liga o motor
  Start-Sleep -Milliseconds 1000
  [RS]::PKeyDown(0x57)            # W acelera (teclado fisico)
  if ($TurnLeft -gt 0) { [RS]::PKeyDown(0x41) }   # A esquerda
  Start-Sleep -Milliseconds $Forward
  if ($TurnLeft -gt 0) { [RS]::PKeyUp(0x41) }
  [RS]::PKeyUp(0x57)
  Start-Sleep -Seconds 2
  [RS]::Shot($h, "$env:TEMP\$Out.png")
  [RS]::SetWindowPos($h, [IntPtr](-2), 0, 0, 1366, 768, 0x0040) | Out-Null
} else {
  Copy-Item "$env:TEMP\${Out}-ext.png" "$env:TEMP\$Out.png" -Force
}
Write-Host "rect final $([RS]::Rect($h)) -> $env:TEMP\$Out.png"
Get-Content "$game\player.log" -Tail 3
