@echo off
echo [1/4] Creating Python 3.10 virtual environment...
py -3.10 -m venv venv_smartface

echo [2/4] Upgrading pip...
venv_smartface\Scripts\python.exe -m pip install --upgrade pip

echo [3/4] Installing dependencies...
venv_smartface\Scripts\pip install mediapipe==0.10.14 opencv-python numpy keyboard winrt-Windows.Media.Control winrt-Windows.Foundation

echo [4/4] Done! Run "run.bat" to start.
pause