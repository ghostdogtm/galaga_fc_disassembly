@echo off
rem assemble.bat      Galaga (J), game.nes
rem assemble.bat 32   the same with 32 KB PRG and free space, game32.nes
rem assemble.bat u    the U version, game_u.nes
cd /d "%~dp0"
set OUT=game
set CFG=config.cfg
set DEF=
if /i "%1"=="32" (set OUT=game32& set CFG=config32.cfg& set DEF=-D PRG32=1)
if /i "%1"=="u" (set OUT=game_u& set CFG=config_u.cfg& set DEF=-D VERSION_U=1)
del %OUT%.nes %OUT%.map %OUT%_labels.txt 2>nul
rem the graphics come from your own dump of the game
if not exist src\chr\chr_0.chr python tools/extract_graphics.py
if errorlevel 1 exit /b 1
if not exist src\chr\chr_1.chr python tools/extract_graphics.py
if errorlevel 1 exit /b 1
ca65 -g %DEF% src/main.asm -o src/%OUT%.o
if errorlevel 1 exit /b 1
ld65 -C %CFG% -Ln %OUT%_labels.txt -m %OUT%.map -o %OUT%.nes src/%OUT%.o
