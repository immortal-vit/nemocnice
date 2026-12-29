@echo off
chcp 65001 >nul
cd /d "%~dp0.."
set PROGRAM=
py -3 --version >nul 2>nul && set PROGRAM=py -3
if not defined PROGRAM python --version >nul 2>nul && set PROGRAM=python
if not defined PROGRAM if exist .venv\Scripts\python.exe set PROGRAM=.venv\Scripts\python.exe
if not defined PROGRAM echo Python nebyl nalezen. & pause & exit /b
%PROGRAM% src\main.py
pause
