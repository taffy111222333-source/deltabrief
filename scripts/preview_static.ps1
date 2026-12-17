# 本地预览已构建的纯静态只读站（无需启动 Python 后端，监听 http://127.0.0.1:4173）
$RootDir = Split-Path -Parent $PSScriptRoot
$FrontendDir = Join-Path $RootDir 'src\frontend'
$env:npm_config_cache = Join-Path $RootDir '.cache\npm'
$NpmCmd = if (Test-Path 'E:\nodejs\npm.cmd') { $env:PATH = 'E:\nodejs;' + $env:PATH; 'E:\nodejs\npm.cmd' } else { 'npm.cmd' }
Set-Location $FrontendDir
Write-Host 'Previewing static DeltaBrief at http://127.0.0.1:4173 (NO backend required) ...' -ForegroundColor Cyan
& $NpmCmd run preview
