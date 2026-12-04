@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem This file is standalone. All PATH and toolchain changes are process-local.
set "NoDefaultCurrentDirectoryInExePath=1"
pushd "%~dp0" || (echo [ERROR] No se puede acceder a la carpeta del script. & pause & exit /b 1)
call :main
set "RESULT=%errorlevel%"
if not "%RESULT%"=="0" (
  echo.
  echo El script fallo. No cierres esta ventana: copia el mensaje de arriba si necesitas ayuda.
) else (
  echo.
  echo No cierres esta ventana todavia: copia las rutas de los instaladores de arriba.
)
pause
popd
endlocal & exit /b %RESULT%

:main
if /i not "%PROCESSOR_ARCHITECTURE%"=="AMD64" if /i not "%PROCESSOR_ARCHITEW6432%"=="AMD64" (
  echo [ERROR] Se requiere Windows 10/11 x64.
  exit /b 1
)
where winget.exe >nul 2>&1 || (echo [ERROR] Instala App Installer y winget: https://learn.microsoft.com/windows/package-manager/winget/install & exit /b 1)

set "PATH=%USERPROFILE%\.cargo\bin;%ProgramFiles%\Git\cmd;%LOCALAPPDATA%\Programs\Git\cmd;%PATH%"
if defined CARGO_HOME set "PATH=%CARGO_HOME%\bin;%PATH%"
git --version >nul 2>&1 || call :install Git.Git
if errorlevel 1 exit /b 1
git --version >nul 2>&1 || (echo [ERROR] Git no disponible. Abri una cmd nueva y reintenta. & exit /b 1)
rustup --version >nul 2>&1 || call :install Rustlang.Rustup
if errorlevel 1 exit /b 1
rustup --version >nul 2>&1 || (echo [ERROR] Rustup no disponible. Abri una cmd nueva y reintenta. & exit /b 1)
call :find_python
if errorlevel 1 call :install Python.Python.3.13
if errorlevel 1 exit /b 1
call :find_python
if errorlevel 1 (echo [ERROR] Python 3 no disponible o alias de Microsoft Store activo. Abri una cmd nueva, revisa PATH y reintenta. & exit /b 1)
call :find_soffice
if errorlevel 1 call :install TheDocumentFoundation.LibreOffice
if errorlevel 1 exit /b 1
call :find_soffice
if errorlevel 1 (echo [ERROR] No se encontro soffice.exe. Instala LibreOffice o agrega su carpeta program al PATH y reintenta. & exit /b 1)

call :msvc
if errorlevel 1 exit /b 1
set "BUILD_TARGET=x86_64-pc-windows-msvc"
set "RUSTUP_TOOLCHAIN=stable-%BUILD_TARGET%"
rustup run "%RUSTUP_TOOLCHAIN%" rustc --version >nul 2>&1 || rustup toolchain install "%RUSTUP_TOOLCHAIN%" --profile minimal --no-self-update
if errorlevel 1 (echo [ERROR] No se pudo instalar el toolchain Rust. Revisa la salida y reintenta. & exit /b 1)
set "CLI_ROOT=%LOCALAPPDATA%\DinamicDocs\tauri-cli-2.13.0"
call :check_cli
if errorlevel 1 cargo install tauri-cli --version 2.13.0 --locked --root "%CLI_ROOT%"
if errorlevel 1 (echo [ERROR] No se pudo instalar Tauri CLI 2.13.0. Revisa la salida y reintenta. & exit /b 1)
call :check_cli
if errorlevel 1 (echo [ERROR] Tauri CLI privado no disponible o version incorrecta. & exit /b 1)

rem A script inside the checkout builds it as-is, without updating user work.
if exist "%~dp0app\src-tauri\tauri.conf.json" if exist "%~dp0proof\run_adjudicacion.py" (
  set "REPO=%~dp0"
  echo Usando el checkout del script sin actualizarlo.
  goto build
)
set "REPO=%~dp0dinamic-docs"
if exist "%REPO%" goto existing_repo
echo Clonando el repositorio oficial...
git clone --branch master https://github.com/FerEnoch/dinamic-docs.git "%REPO%"
if errorlevel 1 (echo [ERROR] Fallo el clone. Revisa la carpeta destino antes de reintentar. & exit /b 1)
goto build

:existing_repo
if not exist "%REPO%\.git\HEAD" (echo [ERROR] El destino existe pero no es un clone normal. Movelo manualmente o usa otra carpeta. & exit /b 1)
set "ORIGIN_URL="
for /f "delims=" %%U in ('git -C "%REPO%" remote get-url origin 2^>nul') do set "ORIGIN_URL=%%U"
if not defined ORIGIN_URL for /f "delims=" %%U in ('git -C "%REPO%" config --get remote.origin.url 2^>nul') do set "ORIGIN_URL=%%U"
if /i "%ORIGIN_URL%"=="https://github.com/FerEnoch/dinamic-docs.git" goto origin_ok
if /i "%ORIGIN_URL%"=="https://github.com/FerEnoch/dinamic-docs" goto origin_ok
if /i "%ORIGIN_URL%"=="git@github.com:FerEnoch/dinamic-docs.git" goto origin_ok
if /i "%ORIGIN_URL%"=="git@github.com:FerEnoch/dinamic-docs" goto origin_ok
echo [ERROR] Origin no es el repositorio oficial. No se actualizara.
echo [INFO] Remotos actuales:
git -C "%REPO%" remote -v
exit /b 1
:origin_ok
set "HEAD_REF="
for /f "delims=" %%R in ('git -C "%REPO%" symbolic-ref --quiet HEAD 2^>nul') do set "HEAD_REF=%%R"
if not "%HEAD_REF%"=="refs/heads/master" (
  echo [ERROR] El clone debe estar en la rama master. Revisa el repositorio manualmente.
  echo [INFO] Rama actual:
  git -C "%REPO%" symbolic-ref HEAD 2>&1
  git -C "%REPO%" status -sb 2>&1 | findstr . >nul
  if not errorlevel 1 git -C "%REPO%" status -sb 2>&1
  exit /b 1
)
git -C "%REPO%" status --porcelain --untracked-files=all >nul 2>&1 || (echo [ERROR] No se pudo leer el estado del repositorio. & exit /b 1)
set "DIRTY="
for /f "delims=" %%G in ('git -C "%REPO%" status --porcelain --untracked-files=all') do set "DIRTY=1"
if defined DIRTY (echo [ERROR] Hay cambios o archivos sin seguimiento. Guardalos o usa otro destino antes de actualizar. & exit /b 1)
git -C "%REPO%" fetch origin refs/heads/master || (echo [ERROR] No se pudo descargar master. & exit /b 1)
git -C "%REPO%" merge --ff-only --no-overwrite-ignore FETCH_HEAD || (echo [ERROR] No se pudo actualizar sin pisar archivos locales. Revisa el repositorio manualmente. & exit /b 1)

:build
pushd "%REPO%\app" || (echo [ERROR] Falta la carpeta app del repositorio. & exit /b 1)
echo La primera compilacion tarda bastante. Las rutas reales apareceran en la salida de Tauri.
"%CLI_ROOT%\bin\cargo-tauri.exe" tauri build --target "%BUILD_TARGET%" --bundles nsis,msi -- --locked
set "BUILD_RESULT=%errorlevel%"
popd
if not "%BUILD_RESULT%"=="0" (echo [ERROR] Fallo el build. Revisa la salida; si falla light.exe revisa VBScript. & exit /b 1)
echo [OK] Build terminado. Consulta arriba las rutas de los instaladores NSIS y MSI indicadas por Tauri.
echo Para ejecutar la app, verifica Python 3 y soffice.exe en una cmd nueva. Si falta soffice.exe, agrega su carpeta program al Path del usuario.
exit /b 0

:check_cli
if not exist "%CLI_ROOT%\bin\cargo-tauri.exe" exit /b 1
"%CLI_ROOT%\bin\cargo-tauri.exe" tauri --version > "%TEMP%\dinamic-docs-cli-version.txt" 2>&1
if not "%errorlevel%"=="0" exit /b 1
findstr /l /x /c:"tauri-cli 2.13.0" "%TEMP%\dinamic-docs-cli-version.txt" >nul
if not errorlevel 1 exit /b 0
findstr /l /x /c:"cargo-tauri 2.13.0" "%TEMP%\dinamic-docs-cli-version.txt" >nul
exit /b %errorlevel%

:install
echo Instalando %~1 con winget. Puede pedir confirmacion o permisos de administrador.
if /i "%~1"=="Python.Python.3.13" goto install_python
winget install --id "%~1" --exact --source winget --accept-source-agreements --accept-package-agreements
goto install_result
:install_python
winget install --id "%~1" --exact --source winget --accept-source-agreements --accept-package-agreements --custom "PrependPath=1"
:install_result
if not "%errorlevel%"=="0" (echo [ERROR] WinGet fallo para %~1 ^(codigo %errorlevel%^). Revisa la salida o instala el paquete manualmente. & exit /b 1)
exit /b 0

:find_python
python.exe -c "import sys; sys.exit(sys.version_info.major != 3)" >nul 2>&1 && exit /b 0
if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" set "PATH=%LOCALAPPDATA%\Programs\Python\Python313;%PATH%"
if exist "%ProgramFiles%\Python313\python.exe" set "PATH=%ProgramFiles%\Python313;%PATH%"
python.exe -c "import sys; sys.exit(sys.version_info.major != 3)" >nul 2>&1
exit /b %errorlevel%

:find_soffice
where soffice.exe >nul 2>&1 && exit /b 0
call :try_soffice_dir "%ProgramFiles%\LibreOffice\program"
if not errorlevel 1 exit /b 0
call :try_soffice_dir "%ProgramFiles(x86)%\LibreOffice\program"
exit /b %errorlevel%

:try_soffice_dir
if not exist "%~1\soffice.exe" exit /b 1
set "PATH=%~1;%PATH%"
where soffice.exe >nul 2>&1
exit /b %errorlevel%

:msvc
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
if not exist "%VSWHERE%" (
  if exist "%ProgramFiles%\Microsoft Visual Studio\Installer\vswhere.exe" set "VSWHERE=%ProgramFiles%\Microsoft Visual Studio\Installer\vswhere.exe"
)
if not exist "%VSWHERE%" goto install_vs
call :query_vs_path
if defined VS_PATH goto activate_vs
rem An existing installation may be incomplete; do not force a reinstall.
"%VSWHERE%" -latest -products * -property installationPath >nul 2>&1
if not errorlevel 1 goto modify_vs
:install_vs
echo Instalando Visual Studio 2022 Build Tools. Puede pedir permisos de administrador.
winget install --id Microsoft.VisualStudio.2022.BuildTools --exact --source winget --accept-source-agreements --accept-package-agreements --override "--passive --wait --norestart --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"
if not "%errorlevel%"=="0" (echo [ERROR] WinGet fallo para Build Tools ^(codigo %errorlevel%^). Revisa la salida o instala el workload manualmente. & exit /b 1)
if not exist "%VSWHERE%" (echo [ERROR] No se encontro vswhere despues de instalar. Reinicia y reintenta. & exit /b 1)
call :query_vs_path
if not defined VS_PATH goto modify_vs
:activate_vs
if not exist "%VS_PATH%\VC\Auxiliary\Build\vcvars64.bat" goto modify_vs
rem vcvars puede imprimir un aviso interno de vswhere.exe por stderr; se oculta porque despues se verifica link.exe y rc.exe.
call "%VS_PATH%\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
if errorlevel 1 goto modify_vs
if not defined VCToolsInstallDir goto modify_vs
if not defined WindowsSdkDir goto modify_vs
where link.exe >nul 2>&1 || goto modify_vs
where rc.exe >nul 2>&1 || goto modify_vs
exit /b 0

:query_vs_path
set "VS_PATH="
set "VS_TMP=%TEMP%\dinamic-docs-vs-path.txt"
"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath > "%VS_TMP%" 2>nul
if errorlevel 1 exit /b 0
for /f "usebackq delims=" %%G in ("%VS_TMP%") do set "VS_PATH=%%G"
del "%VS_TMP%" >nul 2>&1
exit /b 0
:modify_vs
echo [ERROR] MSVC o Windows SDK incompleto. En Visual Studio Installer, elegi Modificar y agrega Desarrollo para escritorio con C++ y un Windows SDK. Reintenta.
exit /b 1
