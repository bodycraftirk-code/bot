# Скрипт для установки Node.js LTS на Windows
# Запустите этот файл от имени администратора: правой кнопкой -> "Запуск с PowerShell"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Установка Node.js LTS" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Проверяем, запущен ли скрипт от администратора
$isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-Host "ОШИБКА: Скрипт должен быть запущен от имени администратора!" -ForegroundColor Red
    Write-Host "Правой кнопкой мыши на файле -> 'Запуск с PowerShell'" -ForegroundColor Yellow
    pause
    exit 1
}

# Проверяем, установлен ли уже Node.js
Write-Host "Проверка установленного Node.js..." -ForegroundColor Yellow
try {
    $nodeVersion = node --version 2>$null
    if ($nodeVersion) {
        Write-Host "Node.js уже установлен: $nodeVersion" -ForegroundColor Green
        Write-Host ""
        Write-Host "Хотите переустановить? (y/n): " -ForegroundColor Yellow -NoNewline
        $response = Read-Host
        if ($response -ne "y" -and $response -ne "Y") {
            Write-Host "Установка отменена." -ForegroundColor Yellow
            pause
            exit 0
        }
    }
} catch {
    Write-Host "Node.js не найден. Продолжаем установку..." -ForegroundColor Yellow
}

Write-Host ""
Write-Host "Выберите способ установки:" -ForegroundColor Cyan
Write-Host "1. Через winget (рекомендуется, если доступен)" -ForegroundColor White
Write-Host "2. Открыть страницу скачивания в браузере" -ForegroundColor White
Write-Host ""
Write-Host "Ваш выбор (1 или 2): " -ForegroundColor Yellow -NoNewline
$choice = Read-Host

if ($choice -eq "1") {
    # Пробуем установить через winget
    Write-Host ""
    Write-Host "Попытка установки через winget..." -ForegroundColor Yellow
    
    try {
        winget install OpenJS.NodeJS.LTS --accept-package-agreements --accept-source-agreements
        Write-Host ""
        Write-Host "✅ Node.js LTS успешно установлен через winget!" -ForegroundColor Green
    } catch {
        Write-Host ""
        Write-Host "❌ Ошибка при установке через winget. Пробуем альтернативный способ..." -ForegroundColor Red
        $choice = "2"
    }
}

if ($choice -eq "2") {
    Write-Host ""
    Write-Host "Открываю страницу скачивания Node.js LTS..." -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Инструкция:" -ForegroundColor Cyan
    Write-Host "1. На странице нажмите 'Download Node.js (LTS)'" -ForegroundColor White
    Write-Host "2. Скачайте Windows Installer (.msi)" -ForegroundColor White
    Write-Host "3. Запустите установщик" -ForegroundColor White
    Write-Host "4. Убедитесь, что галочка 'Add to PATH' установлена" -ForegroundColor White
    Write-Host "5. После установки перезапустите Cursor" -ForegroundColor White
    Write-Host ""
    
    Start-Process "https://nodejs.org/"
    
    Write-Host "Нажмите Enter после завершения установки..." -ForegroundColor Yellow
    Read-Host
}

# Проверяем установку
Write-Host ""
Write-Host "Проверка установки..." -ForegroundColor Yellow
Write-Host ""

$env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")

try {
    $nodeVersion = node --version 2>$null
    $npmVersion = npm --version 2>$null
    $npxVersion = npx --version 2>$null
    
    if ($nodeVersion -and $npmVersion -and $npxVersion) {
        Write-Host "✅ Установка успешна!" -ForegroundColor Green
        Write-Host ""
        Write-Host "Версии:" -ForegroundColor Cyan
        Write-Host "  Node.js: $nodeVersion" -ForegroundColor White
        Write-Host "  npm:     $npmVersion" -ForegroundColor White
        Write-Host "  npx:     $npxVersion" -ForegroundColor White
        Write-Host ""
        Write-Host "⚠️  ВАЖНО: Перезапустите Cursor, чтобы изменения PATH вступили в силу!" -ForegroundColor Yellow
    } else {
        Write-Host "⚠️  Node.js установлен, но команды пока не доступны." -ForegroundColor Yellow
        Write-Host "Перезапустите Cursor или компьютер, чтобы обновить PATH." -ForegroundColor Yellow
    }
} catch {
    Write-Host "❌ Node.js не найден после установки." -ForegroundColor Red
    Write-Host "Попробуйте перезапустить Cursor или компьютер." -ForegroundColor Yellow
}

Write-Host ""
Write-Host "Нажмите Enter для выхода..." -ForegroundColor Yellow
Read-Host
