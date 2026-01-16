"""Диагностика проблемы с Todoist интеграцией."""
import sys
import os

print("=" * 60)
print("ДИАГНОСТИКА TODOIST ИНТЕГРАЦИИ")
print("=" * 60)

# 1. Проверка библиотеки requests
print("\n1. Проверка библиотеки 'requests':")
try:
    import requests
    print(f"   ✅ requests установлена (версия: {requests.__version__})")
except ImportError:
    print("   ❌ requests НЕ установлена!")
    print("   Решение: pip install requests")
    sys.exit(1)

# 2. Проверка файла todoist_client.py
print("\n2. Проверка файла todoist_client.py:")
if os.path.exists("todoist_client.py"):
    print("   ✅ Файл todoist_client.py найден")
else:
    print("   ❌ Файл todoist_client.py НЕ найден!")
    sys.exit(1)

# 3. Проверка импорта todoist_client
print("\n3. Проверка импорта todoist_client:")
try:
    from todoist_client import TodoistClient
    print("   ✅ Модуль todoist_client успешно импортирован")
except ImportError as e:
    print(f"   ❌ Ошибка импорта: {e}")
    sys.exit(1)
except Exception as e:
    print(f"   ❌ Ошибка: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# 4. Проверка токена в config.py
print("\n4. Проверка токена в config.py:")
try:
    from config import TODOIST_API_TOKEN
    if TODOIST_API_TOKEN:
        token_preview = f"{TODOIST_API_TOKEN[:10]}...{TODOIST_API_TOKEN[-10:]}"
        print(f"   ✅ Токен найден: {token_preview}")
        print(f"   Длина токена: {len(TODOIST_API_TOKEN)} символов")
    else:
        print("   ❌ Токен пустой или не установлен!")
        sys.exit(1)
except ImportError as e:
    print(f"   ❌ Ошибка импорта config: {e}")
    sys.exit(1)

# 5. Проверка инициализации клиента
print("\n5. Проверка инициализации TodoistClient:")
try:
    client = TodoistClient(TODOIST_API_TOKEN)
    if client.is_enabled:
        print("   ✅ TodoistClient инициализирован и включен")
    else:
        print("   ⚠️  TodoistClient инициализирован, но отключен")
        print("   (Возможно, токен пустой или невалидный)")
except Exception as e:
    print(f"   ❌ Ошибка инициализации: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# 6. Проверка подключения к API
print("\n6. Проверка подключения к Todoist API:")
try:
    projects = client.get_projects()
    if projects is not None:
        print(f"   ✅ Подключение работает! Найдено проектов: {len(projects)}")
        if projects:
            print("   Первые проекты:")
            for i, p in enumerate(projects[:3], 1):
                print(f"      {i}. {p.get('name', 'Без названия')}")
    else:
        print("   ❌ Не удалось получить проекты (возвращен None)")
except Exception as e:
    print(f"   ❌ Ошибка подключения: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "=" * 60)
print("ДИАГНОСТИКА ЗАВЕРШЕНА")
print("=" * 60)
