@echo off
set OUT=A:\RCRESULT.TXT
set TESTS=%~d0
set CMD=%SystemRoot%\system32\cmd.exe
if exist "%OUT%" goto run
ping -n 2 127.0.0.1 > nul
if exist "%OUT%" goto run
ping -n 2 127.0.0.1 > nul
if exist "%OUT%" goto run
ping -n 2 127.0.0.1 > nul
if exist "%OUT%" goto run
ping -n 2 127.0.0.1 > nul
if exist "%OUT%" goto run
ping -n 2 127.0.0.1 > nul
if exist "%OUT%" goto run
ping -n 2 127.0.0.1 > nul
if exist "%OUT%" goto run
ping -n 2 127.0.0.1 > nul
if exist "%OUT%" goto run
ping -n 2 127.0.0.1 > nul
if exist "%OUT%" goto run
ping -n 2 127.0.0.1 > nul
if exist "%OUT%" goto run
ping -n 2 127.0.0.1 > nul
if exist "%OUT%" goto run
ping -n 2 127.0.0.1 > nul
if exist "%OUT%" goto run
ping -n 2 127.0.0.1 > nul
if exist "%OUT%" goto run
ping -n 2 127.0.0.1 > nul
if exist "%OUT%" goto run
ping -n 2 127.0.0.1 > nul
if exist "%OUT%" goto run
ping -n 2 127.0.0.1 > nul
if exist "%OUT%" goto run
ping -n 2 127.0.0.1 > nul
if exist "%OUT%" goto run
ping -n 2 127.0.0.1 > nul
if exist "%OUT%" goto run
ping -n 2 127.0.0.1 > nul
if exist "%OUT%" goto run
ping -n 2 127.0.0.1 > nul
if exist "%OUT%" goto run
ping -n 2 127.0.0.1 > nul
exit /b 90
:run
echo results-start > "%OUT%"
%CMD% /d /c %TESTS%\EXITB.CMD
set RC=%errorlevel%
echo direct-exit-b=%RC% >> "%OUT%"
%CMD% /d /c %TESTS%\EXIT5.CMD
set RC=%errorlevel%
echo direct-exit=%RC% >> "%OUT%"
%CMD% /d /c %TESTS%\FAIL.CMD
set RC=%errorlevel%
echo direct-fail=%RC% >> "%OUT%"
%CMD% /d /c %TESTS%\OK.CMD
set RC=%errorlevel%
echo direct-ok=%RC% >> "%OUT%"
%CMD% /d /c call %TESTS%\EXITB.CMD
set RC=%errorlevel%
echo call-exit-b=%RC% >> "%OUT%"
echo results-end >> "%OUT%"
echo done-marker-%COMPUTERNAME% >> "%OUT%"
shutdown -s -t 0
