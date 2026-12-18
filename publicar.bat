@echo off
REM ---------------------------------------------------------------------------
REM  Actualiza el proyecto en Vercel (produccion) con el codigo de esta carpeta.
REM
REM  Hace, en un solo paso:
REM    1) control de calidad (python -m pytest)
REM    2) deploy en produccion (vercel --prod --yes)
REM    3) verificacion de la app publicada (/health, el panel y /medico)
REM
REM  No toca Git: no commitea ni hace push. Si ademas queres respaldar el codigo
REM  en GitHub (que tambien dispara un deploy automatico), usa:
REM      python -m scripts.publicar
REM
REM  Codigos de salida: 0 todo bien, 1 se aborto (no se actualizo nada) y 2 se
REM  actualizo Vercel pero el chequeo final de la app marco fallas.
REM
REM  Uso:
REM    Doble clic sobre este archivo, o desde la consola:
REM      publicar.bat
REM      publicar.bat --sin-tests
REM      publicar.bat --sin-verificar
REM      publicar.bat --simulacro        (muestra que haria, sin desplegar)
REM    Todas las opciones:  python -m scripts.publicar --help
REM
REM  Con doble clic la ventana espera una tecla al final (para poder leer el
REM  resumen). Al llamarlo desde otra consola o desde un script conviene
REM  definir PUBLICAR_SIN_PAUSA=1 para que termine solo.
REM ---------------------------------------------------------------------------
setlocal
REM Guarda la pagina de codigos de la consola para devolverla al terminar.
set "CP_ANTERIOR="
for /f "tokens=2 delims=:" %%C in ('chcp') do set "CP_ANTERIOR=%%C"
chcp 65001 >nul
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
cd /d "%~dp0"

REM --- Pausa final: no se fuerza cuando lo pide el entorno -------------------
set "PAUSA=pause"
if defined PUBLICAR_SIN_PAUSA set "PAUSA="

REM --- Interprete: primero el entorno virtual, despues el del PATH -----------
set "PY="
set "PY_ARGS="
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if not defined PY for %%P in (python.exe) do if not "%%~$PATH:P"=="" set "PY=%%~$PATH:P"

REM Sin python.exe se usa el lanzador "py" que instala Python en Windows.
if not defined PY (
    py -3 -c "import sys" >nul 2>nul
    if not errorlevel 1 (
        set "PY=py"
        set "PY_ARGS=-3"
    )
)

if not defined PY (
    echo.
    echo [ERROR] No se encontro Python en esta computadora.
    echo         Crea el entorno del proyecto con:
    echo             py -m venv .venv
    echo             .venv\Scripts\python -m pip install -r requirements.txt
    echo         y volve a intentar.
    echo.
    set "CODIGO=1"
    goto fin
)

"%PY%" %PY_ARGS% -c "import sys" >nul 2>nul
if errorlevel 1 (
    echo.
    echo [ERROR] El interprete "%PY% %PY_ARGS%" no responde.
    echo         Borra la carpeta .venv y volve a crearla: mira el README.
    echo.
    set "CODIGO=1"
    goto fin
)

echo Actualizando Vercel con: %PY% %PY_ARGS%
echo.

REM --solo-deploy: solo Vercel (no commitea ni hace push). Los argumentos que
REM recibe este .bat (--sin-tests, --sin-verificar, --simulacro...) se suman.
"%PY%" %PY_ARGS% -m scripts.publicar --solo-deploy %*
set "CODIGO=%ERRORLEVEL%"

echo.
if "%CODIGO%"=="0" goto todo_listo
if "%CODIGO%"=="2" goto actualizado_con_fallas
echo La actualizacion no termino bien ^(codigo %CODIGO%^): Vercel sigue con la
echo version anterior. Revisa el detalle de arriba ^(pruebas en rojo, CLI de
echo Vercel sin instalar o sin sesion, o proyecto no enlazado^). La ayuda esta en:
echo     "%PY%" %PY_ARGS% -m scripts.publicar --help
goto fin

:todo_listo
echo Listo: el proyecto quedo actualizado en Vercel ^(revisa arriba la URL y la
echo verificacion^). Si esas lineas no aparecen ^(por ejemplo con --help o
echo --simulacro^) es porque no se desplego nada.
goto fin

:actualizado_con_fallas
echo Ojo: Vercel quedo actualizado, pero el chequeo final de la app marco fallas
echo ^(las lineas de error del resumen^). Para reintentar el deploy y la
echo verificacion:
echo     publicar.bat
goto fin

:fin
%PAUSA%
if defined CP_ANTERIOR chcp %CP_ANTERIOR% >nul 2>nul
exit /b %CODIGO%