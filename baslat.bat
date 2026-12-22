@echo off
cd /d "%~dp0"
python -c "import importlib.util as u,sys; sys.exit(any(u.find_spec(m) is None for m in ('PyQt5','cv2','numpy','PIL','rawpy','onnxruntime')))"
if errorlevel 1 python -m pip install -r requirements.txt
if errorlevel 1 (echo Kurulum basarisiz. Python kurulu mu? & pause & exit /b 1)
start "" pythonw uygulama.py %1
