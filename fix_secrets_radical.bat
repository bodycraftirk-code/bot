@echo off
chcp 65001 >nul
echo ========================================
echo РАДИКАЛЬНОЕ УДАЛЕНИЕ СЕКРЕТОВ ИЗ ИСТОРИИ
echo ========================================
echo.
echo Этот скрипт создаст новую ветку без истории коммитов
echo с секретами. Все файлы будут перенесены в новый первый коммит.
echo.
pause

echo.
echo 1. Удаляем .env из git индекса (если еще не удален)...
git rm --cached .env 2>nul

echo.
echo 2. Добавляем все исправленные файлы...
git add .gitignore generate_different.py

echo.
echo 3. Проверяем статус...
git status --short

echo.
echo 4. Создаем новую orphan ветку (без истории)...
git checkout --orphan clean-main

echo.
echo 5. Добавляем все файлы (кроме .env)...
git add -A
git reset HEAD .env 2>nul

echo.
echo 6. Создаем новый первый коммит без секретов...
git commit -m "Initial commit - secrets removed"

echo.
echo 7. Удаляем старую ветку main...
git branch -D main 2>nul

echo.
echo 8. Переименовываем текущую ветку в main...
git branch -m main

echo.
echo 9. Отправляем новую ветку (force push - перезапишет удаленную)...
echo ВНИМАНИЕ: Это перезапишет удаленную ветку main!
pause
git push -u origin main --force

echo.
echo ========================================
echo ГОТОВО! История переписана без секретов
echo ========================================
pause
