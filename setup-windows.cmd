@echo off
setlocal EnableExtensions
REM ================================================================
REM  Dinamic Docs - bootstrap + build en Windows (cmd, sin git previo)
REM  Idempotente: se puede re-ejecutar. Requiere Windows 10/11 con winget.
REM  Descargar este archivo y ejecutarlo:  setup-windows.cmd
REM ================================================================

where winget >nul 2>nul
if errorlevel 1 (
  echo [ERROR] No se encontro winget. Actualiza Windows o instala App Installer desde Microsoft Store.
  exit /b 1
)

REM ---- 1. Herramientas via winget (solo instala lo que falta) ----
call :ensure_pkg Git.Git git
if errorlevel 1 exit /b 1
call :ensure_pkg Rustlang.Rustup cargo
if errorlevel 1 exit /b 1
call :ensure_pkg OpenJS.NodeJS.LTS node
if errorlevel 1 exit /b 1
call :ensure_pkg Python.Python.3.13 python
if errorlevel 1 exit /b 1
call :ensure_pkg TheDocumentFoundation.LibreOffice soffice
if errorlevel 1 exit /b 1

REM ---- 1b. Refrescar PATH en esta sesion (lo instalado por winget) ----
for /f "tokens=2*" %%A in ('reg query "HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Environment" /v Path 2^>nul') do set "SYS_PATH=%%B"
for /f "tokens=2*" %%A in ('reg query HKCU\Environment /v Path 2^>nul') do set "USER_PATH=%%B"
if defined SYS_PATH set "PATH=%SYS_PATH%;%USER_PATH%"
for %%T in (git cargo node python) do (
  where %%T >nul 2>nul
  if errorlevel 1 (
    echo [AVISO] %%T se instalo pero aun no se ve en esta ventana.
    echo Cerra esta ventana, abri otra cmd y volve a ejecutar setup-windows.cmd ^(retoma donde quedo^).
    exit /b 1
  )
)

REM ---- 2. Toolchain Rust + Tauri CLI ----
set "PATH=%USERPROFILE%\.cargo\bin;%PATH%"
where rustup >nul 2>nul
if errorlevel 1 (
  echo [ERROR] rustup no quedo en PATH. Cerra esta ventana, abri otra cmd y volve a ejecutar este script.
  exit /b 1
)
rustup toolchain install stable --profile default --no-self-update
if errorlevel 1 exit /b 1
rustup default stable
cargo tauri --version >nul 2>nul
if errorlevel 1 (
  echo Instalando Tauri CLI ^(tarda unos minutos^)...
  cargo install tauri-cli
  if errorlevel 1 exit /b 1
)
cargo tauri --version
if errorlevel 1 exit /b 1

REM ---- 3. LibreOffice en PATH (persistente) ----
where soffice >nul 2>nul
if errorlevel 1 (
  if exist "C:\Program Files\LibreOffice\program\soffice.exe" (
    setx PATH "%PATH%;C:\Program Files\LibreOffice\program" >nul
    set "PATH=%PATH%;C:\Program Files\LibreOffice\program"
  )
)
where soffice >nul 2>nul
if errorlevel 1 (
  echo [ERROR] No se encontro soffice.exe. Instalalo o agrega su carpeta program al PATH y re-ejecuta.
  exit /b 1
)
python --version
node --version
git --version

REM ---- 4. Clonar o actualizar el repo ----
if not exist dinamic-docs (
  git clone https://github.com/FerEnoch/dinamic-docs.git
  if errorlevel 1 exit /b 1
) else (
  echo Actualizando repo existente...
  git -C dinamic-docs pull --ff-only
  if errorlevel 1 exit /b 1
)

REM ---- 5. Build ----
cd dinamic-docs\app
if errorlevel 1 exit /b 1
cargo tauri build
if errorlevel 1 (
  echo [ERROR] Fallo el build. Revisa el mensaje de arriba.
  exit /b 1
)

echo.
echo ================================================================
echo  BUILD OK. Instaladores generados en:
echo    src-tauri\target\release\bundle\nsis\dinamic-docs_0.1.0_x64-setup.exe
echo    src-tauri\target\release\bundle\msi\dinamic-docs_0.1.0_x64_en-US.msi
echo  Acordate: llevar a esta PC la carpeta de plantillas y plantillas-piloto.json.
echo ================================================================
exit /b 0

:ensure_pkg
REM Uso: call :ensure_pkg <winget-id> <comando-para-verificar>
where %2 >nul 2>nul
if not errorlevel 1 (
  echo [OK] %2 ya instalado.
  exit /b 0
)
echo Instalando %1 ^(puede pedir confirmacion o admin^)...
winget install --exact --silent --accept-source-agreements --accept-package-agreements --id %1
if errorlevel 1 (
  echo [ERROR] No se pudo instalar %1 con winget. Instalalo manual y re-ejecuta este script.
  exit /b 1
)
exit /b 0
