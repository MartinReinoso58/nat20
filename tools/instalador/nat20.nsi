; Instalador de Nat20 para Windows. Lo arma construir.py; no pide permisos de
; administrador y no toca los personajes (están en %USERPROFILE%\.nat20-bridge).
Unicode true
!include "MUI2.nsh"
!include "x64.nsh"
!include "LogicLib.nsh"
!include "FileFunc.nsh"

!define CLAVE "Software\Microsoft\Windows\CurrentVersion\Uninstall\Nat20"

Name "Nat20"
OutFile "${SALIDA}"
InstallDir "$LOCALAPPDATA\Programs\Nat20"
RequestExecutionLevel user
SetCompressor /SOLID lzma
BrandingText "Nat20 ${VERSION}"

VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "Nat20"
VIAddVersionKey "FileDescription" "Instalador de Nat20"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "MIT / CC-BY-4.0"

!define MUI_ICON "${ORIGEN}\nat20.ico"
!define MUI_UNICON "${ORIGEN}\nat20.ico"
!define MUI_WELCOMEPAGE_TITLE "Instalar Nat20"
!define MUI_WELCOMEPAGE_TEXT "Nat20 sirve para armar y probar personajes de rol con las reglas 2014 y 2024.$\r$\n$\r$\nSe instala solo para tu usuario, sin permisos de administrador, y crea un ícono en el escritorio. Si ya lo tenías, se actualiza y tus personajes quedan como están.$\r$\n$\r$\nEs un proyecto independiente, sin relación con Wizards of the Coast."
!define MUI_FINISHPAGE_TITLE "Listo"
!define MUI_FINISHPAGE_TEXT "Para abrir Nat20, usá el ícono del escritorio. Se abre en tu navegador, y queda una ventana minimizada: cerrala cuando termines."
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_TEXT "Abrir Nat20 ahora"
!define MUI_FINISHPAGE_RUN_FUNCTION Abrir

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Spanish"

; Si Nat20 está abierto, Windows no deja borrar su python.exe.
!macro Cerrado
  ${Do}
    ClearErrors
    ${If} ${FileExists} "$INSTDIR\python\python.exe"
      Delete "$INSTDIR\python\python.exe"
    ${EndIf}
    ${IfNot} ${Errors}
      ${ExitDo}
    ${EndIf}
    MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "Nat20 está abierto. Cerrá su ventana (la minimizada que dice Nat20) y tocá Reintentar." /SD IDCANCEL IDRETRY +2
    Abort
  ${Loop}
!macroend

!macro BorrarPrograma
  RMDir /r "$INSTDIR\python"
  RMDir /r "$INSTDIR\nat20"
  RMDir /r "$INSTDIR\librerias"
  RMDir /r "$INSTDIR\licencias"
  Delete "$INSTDIR\lanzar.py"
  Delete "$INSTDIR\nat20.ico"
  Delete "$INSTDIR\LEEME.txt"
!macroend

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "Nat20 necesita Windows de 64 bits (10 u 11)." /SD IDOK
    Abort
  ${EndIf}
FunctionEnd

Function Abrir
  ExecShell "open" "$SMPROGRAMS\Nat20.lnk"
FunctionEnd

Section "Nat20"
  !insertmacro Cerrado
  !insertmacro BorrarPrograma
  SetOutPath "$INSTDIR"
  File /r "${ORIGEN}\*"
  WriteUninstaller "$INSTDIR\Desinstalar.exe"
  CreateShortcut "$SMPROGRAMS\Nat20.lnk" "$INSTDIR\python\python.exe" '-I "$INSTDIR\lanzar.py"' "$INSTDIR\nat20.ico" 0 SW_SHOWMINIMIZED "" "Abrir Nat20"
  CreateShortcut "$DESKTOP\Nat20.lnk" "$INSTDIR\python\python.exe" '-I "$INSTDIR\lanzar.py"' "$INSTDIR\nat20.ico" 0 SW_SHOWMINIMIZED "" "Abrir Nat20"
  WriteRegStr HKCU "${CLAVE}" "DisplayName" "Nat20"
  WriteRegStr HKCU "${CLAVE}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${CLAVE}" "DisplayIcon" "$INSTDIR\nat20.ico"
  WriteRegStr HKCU "${CLAVE}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${CLAVE}" "UninstallString" '"$INSTDIR\Desinstalar.exe"'
  WriteRegStr HKCU "${CLAVE}" "QuietUninstallString" '"$INSTDIR\Desinstalar.exe" /S'
  WriteRegDWORD HKCU "${CLAVE}" "NoModify" 1
  WriteRegDWORD HKCU "${CLAVE}" "NoRepair" 1
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  WriteRegDWORD HKCU "${CLAVE}" "EstimatedSize" $0
SectionEnd

Section "Uninstall"
  !insertmacro Cerrado
  !insertmacro BorrarPrograma
  Delete "$INSTDIR\Desinstalar.exe"
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\Nat20.lnk"
  Delete "$DESKTOP\Nat20.lnk"
  DeleteRegKey HKCU "${CLAVE}"
  MessageBox MB_ICONINFORMATION "Nat20 se desinstaló. Tus personajes quedaron guardados en la carpeta .nat20-bridge de tu usuario, por si lo volvés a instalar." /SD IDOK
SectionEnd
