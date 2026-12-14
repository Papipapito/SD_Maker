@echo off
rem construir_exe.bat - MSXsdmaker con PyInstaller en una CARPETA (--onedir): dist\MSXsdmaker\MSXsdmaker.exe y, a su lado,
rem _internal\ con Python y las librerias. Pide administrador al abrirse.
rem 1.9.2: antes era un solo .exe (--onefile) que al abrirse se descomprimia en %%TEMP%% y se relanzaba; Defender lo tomo por
rem Behavior:Win32/Persistence.A!ml (11/12/2026, falso positivo). Ahora no se descomprime nada y el .exe lleva sus datos de
rem version (herramientas\hacer_version.py).
rem Lleva dentro sd\ (base, Nextor 2.1.4, Nextor 3.0 final y beta 2, extras) y py7zr (lee el .7z del pack de KdL para el
rem MSXBOOK; el pack NO va dentro).
cd /d "%~dp0"
python herramientas\hacer_version.py || exit /b 1
python -m PyInstaller --noconfirm --clean --onedir --windowed --uac-admin --name MSXsdmaker ^
  --version-file "%~dp0build\version.txt" --exclude-module setuptools --exclude-module _distutils_hack ^
  --add-data "%~dp0sd\base;sd\base" --add-data "%~dp0sd\nextor-2.1.4;sd\nextor-2.1.4" ^
  --add-data "%~dp0sd\nextor-3.0.0;sd\nextor-3.0.0" ^
  --add-data "%~dp0sd\nextor-3.0.0-beta2;sd\nextor-3.0.0-beta2" ^
  --add-data "%~dp0sd\extras;sd\extras" --hidden-import py7zr ^
  --workpath build --specpath build MSXsdmaker.py
