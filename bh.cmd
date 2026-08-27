@echo off
setlocal
set "HERE=%~dp0"
where py >nul 2>&1
if %ERRORLEVEL%==0 (
  py -3 "%HERE%airgap.py" %*
  exit /b %ERRORLEVEL%
)
echo airgap: Python 3.11+ required. Install it, then: py -3.12 airgap.py install
exit /b 1
