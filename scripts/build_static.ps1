# 一键导出脱敏公开数据并构建纯静态只读站（输出目录：src\frontend\dist）
$ErrorActionPreference = 'Stop'
$RootDir = Split-Path -Parent $PSScriptRoot
$PythonExe = Join-Path $RootDir 'src\backend\.venv\python.exe'
$ExportScript = Join-Path $RootDir 'scripts\export_static.py'
$FrontendDir = Join-Path $RootDir 'src\frontend'

Write-Host '[1/2] 正在从本地 SQLite 导出脱敏公开快照...' -ForegroundColor Green
& $PythonExe $ExportScript
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host '[2/2] 正在构建前端静态只读版 (VITE_DATA_MODE=static)...' -ForegroundColor Cyan
$env:npm_config_cache = Join-Path $RootDir '.cache\npm'
$NpmCmd = if (Test-Path 'E:\nodejs\npm.cmd') { $env:PATH = 'E:\nodejs;' + $env:PATH; 'E:\nodejs\npm.cmd' } else { 'npm.cmd' }
Set-Location $FrontendDir
& $NpmCmd run build:static
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$DistDir = Join-Path $FrontendDir 'dist'
Write-Host ''
Write-Host "完成！可直接把以下整个文件夹拖拽上传到 Cloudflare Pages（Direct Upload）或部署到 GitHub Pages：" -ForegroundColor Green
Write-Host "  $DistDir" -ForegroundColor Yellow
Write-Host '本地预览静态版（无需启动 Python 后端）：' -ForegroundColor Gray
Write-Host "  powershell -ExecutionPolicy Bypass -File '$RootDir\scripts\preview_static.ps1'" -ForegroundColor Gray
