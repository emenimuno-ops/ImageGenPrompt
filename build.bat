@echo off
REM ==================================================================
REM  ImageGenPrompt — build ONE self-contained Windows .exe
REM
REM  Bundles PyTorch + Transformers (+ CUDA DLLs) + llama.cpp so the
REM  client just runs the .exe: no Python, no pip, no CUDA toolkit.
REM  The file is large (several GB) and that is expected.
REM ==================================================================
setlocal enabledelayedexpansion
cd /d "%~dp0"

set "PY=C:\Users\eddy\AppData\Local\Programs\Python\Python312\python.exe"
if not exist "%PY%" set "PY=python"

echo ==============================================================
echo  ImageGenPrompt one-file build
echo  Python: %PY%
echo ==============================================================

echo.
echo [1/3] Ensuring build tools are present...
"%PY%" -m pip install --upgrade pyinstaller pyinstaller-hooks-contrib
if errorlevel 1 goto :fail

echo.
echo [2/3] Verifying the ML stack is importable in this Python...
"%PY%" -c "import torch, torchvision, transformers, accelerate, huggingface_hub, safetensors, PIL, PySide6; print('  torch', torch.__version__, '| cuda build:', torch.version.cuda); import importlib.util as u; print('  llama_cpp:', 'yes' if u.find_spec('llama_cpp') else 'NO (GGUF backend will be missing)'); print('  qwen_vl_utils:', 'yes' if u.find_spec('qwen_vl_utils') else 'no'); print('  hf_xet:', 'yes' if u.find_spec('hf_xet') else 'NO (downloads will be slower/legacy, install with: pip install hf_xet)')"
if errorlevel 1 (
  echo   ^> Missing packages. Install them into %PY% first ^(see README^).
  goto :fail
)

echo.
echo [3/3] Running PyInstaller ^(this takes several minutes^)...
"%PY%" -m PyInstaller --noconfirm --clean --onefile --windowed --noupx ^
  --name ImageGenPrompt ^
  --icon "assets\icon.ico" ^
  --add-data "presets.json;." ^
  --add-data "models.json;." ^
  --add-data "ui\theme.qss;ui" ^
  --add-data "assets\icon.ico;assets" ^
  --add-data "assets\icon_256.png;assets" ^
  --collect-all torch ^
  --collect-all torchvision ^
  --collect-all numpy ^
  --collect-all transformers ^
  --collect-all tokenizers ^
  --collect-all safetensors ^
  --collect-all accelerate ^
  --collect-all huggingface_hub ^
  --collect-all hf_xet ^
  --collect-all qwen_vl_utils ^
  --collect-all llama_cpp ^
  --collect-all PySide6 ^
  --collect-all PIL ^
  --collect-submodules encodings ^
  --copy-metadata torch ^
  --copy-metadata torchvision ^
  --copy-metadata transformers ^
  --copy-metadata tokenizers ^
  --copy-metadata safetensors ^
  --copy-metadata accelerate ^
  --copy-metadata huggingface-hub ^
  --copy-metadata hf-xet ^
  --copy-metadata numpy ^
  --copy-metadata tqdm ^
  --copy-metadata regex ^
  --copy-metadata requests ^
  --copy-metadata packaging ^
  --copy-metadata filelock ^
  --copy-metadata pyyaml ^
  --copy-metadata pillow ^
  --hidden-import accelerate ^
  --hidden-import safetensors ^
  main.py
if errorlevel 1 goto :fail

echo.
if exist "dist\ImageGenPrompt.exe" (
  echo ==============================================================
  echo  DONE  -^>  dist\ImageGenPrompt.exe
  echo.
  echo  Ship the single .exe to your client. On first run it will
  echo  create a "models" folder next to itself and download the
  echo  selected model from Hugging Face.
  echo  ^(A GPU needs only the normal NVIDIA driver - no CUDA toolkit.^)
  echo ==============================================================
) else (
  echo Build finished but dist\ImageGenPrompt.exe was not found - check output above.
)
goto :end

:fail
echo.
echo *** BUILD FAILED - see the messages above. ***

:end
pause
endlocal
