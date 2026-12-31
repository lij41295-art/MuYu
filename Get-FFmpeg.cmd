@echo off
setlocal EnableExtensions DisableDelayedExpansion
title MuYu - FFmpeg for Windows x64
set "bin=%SystemRoot%\System32"
set "target=%~dp0tools\ffmpeg"
set "package=ffmpeg-9.1-essentials_build"
set "url=https://www.gyan.dev/ffmpeg/builds/packages/%package%.zip"
set "hash=b9bbbb3acece000cbeec994f856649354e52c773807841e78908374b24d658fd"
set "result=1"
for %%F in (curl.exe certutil.exe tar.exe choice.exe findstr.exe) do if not exist "%bin%\%%F" goto powershell
if exist "%target%\ffmpeg.exe" if exist "%target%\ffprobe.exe" goto ready
if exist "%target%\ffmpeg.exe" goto partial
if exist "%target%\ffprobe.exe" goto partial
echo MuYu - Video tools for Windows x64
echo Download Gyan FFmpeg 9.1 Essentials ZIP, about 114 MiB.
echo %url%
echo SHA-256 %hash%
echo Extract only ffmpeg.exe and ffprobe.exe into:
echo "%target%"
echo No media uploads, system changes, or programs launched from the download.
echo If both tools are on your PATH, you can skip this step.
"%bin%\choice.exe" /C YN /M "Download and extract"
if not "%ERRORLEVEL%"=="1" goto cancel
if not exist "%target%\" mkdir "%target%"
if not exist "%target%\" goto finish
set "stage=%~dp0tools\muyu-download-%RANDOM%-%RANDOM%-%RANDOM%"
mkdir "%stage%" || goto finish
"%bin%\curl.exe" -q --proto "=https" --fail --connect-timeout 30 --max-time 600 --output "%stage%\video.zip" "%url%"
if errorlevel 1 goto cleanup
"%bin%\certutil.exe" -hashfile "%stage%\video.zip" SHA256 > "%stage%\checksum.txt"
if errorlevel 1 goto cleanup
"%bin%\findstr.exe" /i /x /l /c:"%hash%" "%stage%\checksum.txt" >nul
if errorlevel 1 (
    echo SHA-256 verification failed. No programs extracted.
    goto cleanup
)
echo SHA-256 verified.
"%bin%\tar.exe" -xkf "%stage%\video.zip" -C "%target%" --strip-components 2 "%package%/bin/ffmpeg.exe" "%package%/bin/ffprobe.exe"
if errorlevel 1 goto cleanup
if exist "%target%\ffmpeg.exe" if exist "%target%\ffprobe.exe" set "result=0"
:cleanup
if exist "%stage%\video.zip" del "%stage%\video.zip"
if exist "%stage%\checksum.txt" del "%stage%\checksum.txt"
rmdir "%stage%"
if "%result%"=="0" goto ready
goto finish
:ready
echo Both tools are present. Restart MuYu.
set "result=0"
goto finish
:partial
echo One tool already exists. No files were replaced.
goto finish
:cancel
echo Cancelled.
set "result=0"
goto finish
:powershell
"%bin%\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -File "%~dp0Get-FFmpeg.ps1"
set "result=%ERRORLEVEL%"
:finish
if not "%result%"=="0" (
    echo.
    echo Manual setup instructions are in README.md.
    echo Windows x64 Essentials ZIP: https://www.gyan.dev/ffmpeg/builds/
    echo Copy bin\ffmpeg.exe and bin\ffprobe.exe into tools\ffmpeg next to MuYu.exe.
    echo Restart MuYu. No changes to Windows policy are needed.
)
echo.
pause
exit /b %result%
