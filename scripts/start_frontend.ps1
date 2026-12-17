# 启动 DeltaBrief 前端（Vite 开发服务器，监听 http://127.0.0.1:5173）
$RootDir = Split-Path -Parent $PSScriptRoot
$FrontendDir = Join-Path $RootDir 'src\frontend'
$env:npm_config_cache = Join-Path $RootDir '.cache\npm'
$NpmCmd = if (Test-Path 'E:\nodejs\npm.cmd') { $env:PATH = 'E:\nodejs;' + $env:PATH; 'E:\nodejs\npm.cmd' } else { 'npm.cmd' }
Set-Location $FrontendDir
Write-Host 'Starting DeltaBrief Frontend at http://127.0.0.1:5173 ...' -ForegroundColor Cyan
& $NpmCmd run dev
