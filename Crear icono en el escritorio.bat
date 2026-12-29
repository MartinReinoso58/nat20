@echo off
rem Crea en el escritorio un icono "Nat20" que abre Nat20 con doble clic.
rem Solo hace falta usarlo una vez.
chcp 65001 >nul
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy ByPass -Command ^
  "$d = [Environment]::GetFolderPath('Desktop');" ^
  "$s = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'Nat20.lnk'));" ^
  "$s.TargetPath = Join-Path '%~dp0' 'Abrir Nat20.bat';" ^
  "$s.WorkingDirectory = '%~dp0';" ^
  "$s.IconLocation = (Join-Path '%~dp0' 'packages\nat20-bridge\src\nat20_bridge\web\nat20.ico') + ',0';" ^
  "$s.WindowStyle = 7;" ^
  "$s.Description = 'Abrir Nat20';" ^
  "$s.Save()"
if errorlevel 1 (
  echo No pude crear el icono. Saca una foto de esta ventana y mandasela a Claude.
) else (
  echo Listo: ya tenes el icono "Nat20" en el escritorio.
)
pause
