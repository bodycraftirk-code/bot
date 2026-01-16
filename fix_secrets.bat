@echo off
chcp 65001 >nul
echo Удаляем .env из git индекса...
git rm --cached .env

echo.
echo Добавляем .gitignore и исправленный generate_different.py...
git add .gitignore generate_different.py

echo.
echo Создаем коммит с исправлениями...
git commit -m "Remove secrets: add .gitignore and fix generate_different.py"

echo.
echo Переписываем историю для удаления секретов из предыдущих коммитов...
git filter-branch --force --index-filter "git rm --cached --ignore-unmatch .env" --prune-empty --tag-name-filter cat -- --all

echo.
echo Очищаем временные файлы git...
git for-each-ref --format="delete %(refname)" refs/original | git update-ref --stdin
git reflog expire --expire=now --all
git gc --prune=now --aggressive

echo.
echo Отправляем изменения в GitHub (force push)...
echo ВНИМАНИЕ: Используется force push, что перезапишет удаленную ветку!
git push -u origin main --force

echo.
echo Готово! Секреты удалены из истории.
pause
