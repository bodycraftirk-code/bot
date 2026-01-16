# Скрипт для удаления секретов из git и исправления проблемы

Write-Host "ВНИМАНИЕ: Этот скрипт перепишет историю git для удаления секретов" -ForegroundColor Red
Write-Host "Убедитесь, что у вас нет незакоммиченных изменений!" -ForegroundColor Red
Write-Host ""
$confirm = Read-Host "Продолжить? (yes/no)"
if ($confirm -ne "yes") {
    Write-Host "Отменено" -ForegroundColor Yellow
    exit
}

Write-Host "Удаляем .env из git индекса..." -ForegroundColor Yellow
git rm --cached .env

Write-Host "Добавляем .gitignore и исправленный generate_different.py..." -ForegroundColor Yellow
git add .gitignore generate_different.py

Write-Host "Создаем коммит с исправлениями..." -ForegroundColor Yellow
git commit -m "Remove secrets: add .gitignore and fix generate_different.py"

Write-Host "Переписываем историю для удаления секретов из предыдущих коммитов..." -ForegroundColor Yellow
Write-Host "Это может занять некоторое время..." -ForegroundColor Yellow

# Используем git filter-branch для удаления .env из истории
git filter-branch --force --index-filter "git rm --cached --ignore-unmatch .env" --prune-empty --tag-name-filter cat -- --all

Write-Host "Очищаем временные файлы git..." -ForegroundColor Yellow
git for-each-ref --format="delete %(refname)" refs/original | git update-ref --stdin
git reflog expire --expire=now --all
git gc --prune=now --aggressive

Write-Host "Отправляем изменения в GitHub (force push)..." -ForegroundColor Yellow
Write-Host "ВНИМАНИЕ: Используется force push, что перезапишет удаленную ветку!" -ForegroundColor Red
git push -u origin main --force

Write-Host "Готово! Секреты удалены из истории." -ForegroundColor Green
