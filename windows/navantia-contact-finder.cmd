@echo off
rem Lanzador Windows para Navantia Contact Finder / Buscador de contactos Navantia (delega en el .ps1 de esta carpeta)
setlocal
powershell -ExecutionPolicy Bypass -File "%~dp0navantia-contact-finder.ps1" %*
exit /b %ERRORLEVEL%
