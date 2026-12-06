param(
  [int]$ClickX = -1,
  [int]$ClickY = -1,
  [string]$Key = "",
  [string]$Combo = "",
  [int]$HoldMs = 0,
  [string]$Shot = "ctl.png",
  [switch]$Top
)

$ErrorActionPreference = "SilentlyContinue"
Add-Type @'
using System;
using System.Text;
using System.Runtime.InteropServices;
public class CT {
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr l);
  [DllImport("user32.dll")] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out R r);
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x,int y,int cx,int cy,uint flags);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint f);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(int f, int dx, int dy, uint d, IntPtr e);
  [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte sc, int f, IntPtr e);
  public struct R { public int L, T, Ri, B; }
  public static IntPtr Find(uint pid){ IntPtr found=IntPtr.Zero; EnumWindows(delegate(IntPtr h, IntPtr l){ uint p; GetWindowThreadProcessId(h,out p);
    if(p==pid){ var t=new StringBuilder(300); GetWindowText(h,t,300); if(t.ToString().Contains("Grand Truck")) found=h; } return true; }, IntPtr.Zero); return found; }
  public static void PClick(int x, int y){ SetCursorPos(x,y); System.Threading.Thread.Sleep(200);
    mouse_event(2,0,0,0,IntPtr.Zero); System.Threading.Thread.Sleep(150); mouse_event(4,0,0,0,IntPtr.Zero); }
  public static void PKeyDown(int vk){ keybd_event((byte)vk,0,0,IntPtr.Zero); }
  public static void PKeyUp(int vk){ keybd_event((byte)vk,0,2,IntPtr.Zero); }
  public static void Shot(IntPtr h, string path){ R r; GetWindowRect(h,out r); int w=r.Ri-r.L, hh=r.B-r.T;
    if (w < 320) return;
    var bmp=new System.Drawing.Bitmap(w,hh); var g=System.Drawing.Graphics.FromImage(bmp); IntPtr hdc=g.GetHdc();
    PrintWindow(h,hdc,2); g.ReleaseHdc(hdc); g.Dispose(); bmp.Save(path, System.Drawing.Imaging.ImageFormat.Png); bmp.Dispose(); }
}
'@ -ReferencedAssemblies System.Drawing

$p = Get-Process -Name GTS -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $p) { Write-Host "GTS nao esta rodando"; exit 1 }
$h = [CT]::Find([uint32]$p.Id)
[CT]::SetWindowPos($h, [IntPtr](-1), 0, 0, 1366, 768, 0x0040) | Out-Null
[CT]::SetForegroundWindow($h) | Out-Null
Start-Sleep -Milliseconds 500

if ($ClickX -ge 0 -and $ClickY -ge 0) {
  [CT]::PClick($ClickX, $ClickY)
  Write-Host "clique $ClickX,$ClickY"
  Start-Sleep -Milliseconds 900
}

if ($Combo -ne "") {
  $vks = $Combo.Split(",") | ForEach-Object { [Convert]::ToInt32($_.Trim(), 16) }
  foreach ($v in $vks) { [CT]::PKeyDown($v) }
  Start-Sleep -Milliseconds ([Math]::Max(200, $HoldMs))
  foreach ($v in $vks) { [CT]::PKeyUp($v) }
  Write-Host "combo $Combo por ${HoldMs}ms"
  Start-Sleep -Milliseconds 700
}

if ($Key -ne "") {
  $vk = [Convert]::ToInt32($Key, 16)
  if ($HoldMs -gt 0) {
    [CT]::PKeyDown($vk); Start-Sleep -Milliseconds $HoldMs; [CT]::PKeyUp($vk)
    Write-Host "segurou $Key por ${HoldMs}ms"
  } else {
    [CT]::PKeyDown($vk); Start-Sleep -Milliseconds 140; [CT]::PKeyUp($vk)
    Write-Host "tecla $Key"
  }
  Start-Sleep -Milliseconds 700
}

if (-not $Top) { [CT]::SetWindowPos($h, [IntPtr](-2), 0, 0, 1366, 768, 0x0040) | Out-Null }
[CT]::Shot($h, "$env:TEMP\$Shot.png")
Write-Host "salvo $env:TEMP\$Shot.png"
