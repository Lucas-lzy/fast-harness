# build.ps1 —— fast-harness 打包脚本
# 前端构建 → PyInstaller onedir → Inno Setup 安装包
# 用法：powershell -ExecutionPolicy Bypass -File build.ps1
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

# 读取应用版本号（单一来源 backend/app/version.py），注入安装包 AppVersion
$Version = (Select-String -Path "backend\app\version.py" -Pattern '__version__\s*=\s*"([^"]+)"').Matches[0].Groups[1].Value
Write-Host "      应用版本：$Version" -ForegroundColor DarkGray

# ---------- 1. 构建前端 ----------
Write-Host "[1/4] 构建前端 ..." -ForegroundColor Cyan
Push-Location frontend
if (-not (Test-Path node_modules)) {
    Write-Host "      安装前端依赖 ..." -ForegroundColor DarkGray
    npm install
    if ($LASTEXITCODE -ne 0) { throw "npm install 失败" }
}
npm run build
if ($LASTEXITCODE -ne 0) { throw "npm run build 失败" }
Pop-Location

if (-not (Test-Path "frontend\dist\index.html")) {
    throw "前端构建失败：frontend\dist\index.html 不存在"
}
Write-Host "      前端产物：frontend/dist" -ForegroundColor DarkGray

# ---------- 2. 清理旧产物 ----------
Write-Host "[2/4] 清理旧产物 ..." -ForegroundColor Cyan
foreach ($d in @("build", "dist")) {
    if (Test-Path $d) { Remove-Item -Recurse -Force $d }
}

# ---------- 3. PyInstaller 打包 ----------
Write-Host "[3/4] PyInstaller 打包 ..." -ForegroundColor Cyan
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    throw "缺少 .venv\Scripts\python.exe，请先执行 poetry install --with dev"
}
.venv\Scripts\python.exe -m PyInstaller fast_harness.spec --noconfirm --clean
if ($LASTEXITCODE -ne 0) { throw "PyInstaller 打包失败" }

# ---------- 4. Inno Setup 生成安装包 ----------
Write-Host "[4/4] Inno Setup 生成安装包 ..." -ForegroundColor Cyan
$ISCC = $null
$candidates = @(
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
)
foreach ($c in $candidates) {
    if (Test-Path $c) { $ISCC = $c; break }
}
if (-not $ISCC) {
    throw "未找到 Inno Setup 的 ISCC.exe，请先安装（winget install JRSoftware.InnoSetup）"
}
& $ISCC /DMyAppVersion="$Version" installer.iss
if ($LASTEXITCODE -ne 0) { throw "Inno Setup 编译失败" }

Write-Host ""
Write-Host "打包完成：dist\fast-harness-setup.exe" -ForegroundColor Green
