# 启动 DeltaBrief 后端（FastAPI，监听 http://127.0.0.1:8000）
$BackendDir = Split-Path -Parent $PSScriptRoot | Join-Path -ChildPath 'src\backend'
$PythonExe = Join-Path $BackendDir '.venv\python.exe'
Set-Location $BackendDir
Write-Host 'Starting DeltaBrief Backend at http://127.0.0.1:8000 (Swagger: /docs) ...' -ForegroundColor Green
& $PythonExe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
