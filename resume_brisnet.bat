@echo off
REM ============================================================
REM  Resume Brisnet automated logins after the safety breaker
REM  paused them. Deletes the pause flag in THIS folder so the
REM  next scheduled run will try to log in again.
REM  Run this on the machine that is paused (desktop or laptop),
REM  AFTER confirming you can log in at brisnet.com and that
REM  BRISNET_PASS in .env is correct.
REM ============================================================
setlocal
cd /d "%~dp0"
if exist "brisnet_login_PAUSED.flag" (
    del /q "brisnet_login_PAUSED.flag"
    echo Brisnet logins RESUMED - pause flag cleared.
) else (
    echo Nothing to do - Brisnet logins are not paused.
)
if exist "brisnet_login_state.json" del /q "brisnet_login_state.json"
echo Done.
pause
