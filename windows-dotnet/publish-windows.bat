@echo off
setlocal
cd /d "%~dp0"
dotnet publish -c Release -r win-x64 --self-contained false -o ..\dist\windows-dotnet
echo Published to ..\dist\windows-dotnet
