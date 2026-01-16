"""
Скрипт для проверки правильности API токена Todoist.
"""

import requests
import sys

# Читаем токен из config.py
try:
    from config import TODOIST_API_TOKEN
except ImportError:
    print("❌ Ошибка: не удалось импортировать config.py")
    sys.exit(1)

if not TODOIST_API_TOKEN:
    print("❌ Ошибка: TODOIST_API_TOKEN не установлен или пустой")
    print("\nЧтобы добавить токен:")
    print("1. Откройте config.py")
    print("2. Добавьте токен: TODOIST_API_TOKEN = 'ваш_токен'")
    sys.exit(1)

print("🔍 Проверка API токена Todoist...")
print(f"Токен: {TODOIST_API_TOKEN[:10]}...{TODOIST_API_TOKEN[-10:]}")
print()

# Проверяем формат токена
if "http" in TODOIST_API_TOKEN.lower() or "ical" in TODOIST_API_TOKEN.lower():
    print("❌ ОШИБКА: Похоже, что это iCal токен (для календаря), а не API токен!")
    print("\nAPI токен должен быть:")
    print("- Примерно 40 символов")
    print("- Только буквы и цифры")
    print("- БЕЗ 'http://' или 'ical'")
    print("\nКак получить API токен:")
    print("1. https://todoist.com/app/settings/integrations")
    print("2. Раздел 'Developer'")
    print("3. Скопируйте 'API token' (НЕ iCal token!)")
    sys.exit(1)

if len(TODOIST_API_TOKEN) < 30:
    print("⚠️  Предупреждение: токен слишком короткий. Обычно API токены Todoist около 40 символов.")
    print()

# Пробуем подключиться к API
TODOIST_API_URL = "https://api.todoist.com/rest/v2"
headers = {
    "Authorization": f"Bearer {TODOIST_API_TOKEN}",
    "Content-Type": "application/json"
}

print("📡 Попытка подключения к Todoist API...")
try:
    # Пробуем получить список проектов
    response = requests.get(
        f"{TODOIST_API_URL}/projects",
        headers=headers,
        timeout=10
    )
    
    print(f"Статус ответа: {response.status_code}")
    
    if response.status_code == 200:
        projects = response.json()
        print(f"\n✅ УСПЕХ! Токен правильный!")
        print(f"✅ Подключение к Todoist работает")
        print(f"\n📋 Найдено проектов: {len(projects)}")
        
        if projects:
            print("\nСписок проектов:")
            for i, project in enumerate(projects[:5], 1):  # Показываем первые 5
                print(f"  {i}. {project.get('name', 'Без названия')} (ID: {project.get('id', 'N/A')})")
            if len(projects) > 5:
                print(f"  ... и еще {len(projects) - 5} проектов")
        else:
            print("  (У вас пока нет проектов в Todoist)")
        
        print("\n🎉 Интеграция готова к работе!")
        print("\nМожно запускать бота. Команды:")
        print("  /todoist_test - проверить подключение")
        print("  /todoist_projects - показать проекты")
        print("  /todoist_tasks - показать задачи")
        
    elif response.status_code == 401:
        print("\n❌ ОШИБКА: Токен неверный или недействительный!")
        print("\nВозможные причины:")
        print("1. Токен истек или был отозван")
        print("2. Токен неправильно скопирован (пробелы, лишние символы)")
        print("3. Это не API токен, а другой тип токена")
        print("\nРешение:")
        print("1. Получите новый API токен: https://todoist.com/app/settings/integrations")
        print("2. Убедитесь, что копируете 'API token' из раздела 'Developer'")
        print("3. Проверьте, что в config.py токен в кавычках и без пробелов")
        sys.exit(1)
        
    elif response.status_code == 403:
        print("\n❌ ОШИБКА: Доступ запрещен!")
        print("Возможно, токен не имеет прав на чтение проектов.")
        sys.exit(1)
        
    else:
        print(f"\n❌ ОШИБКА: Неожиданный статус ответа: {response.status_code}")
        print(f"Ответ сервера: {response.text}")
        sys.exit(1)
        
except requests.exceptions.Timeout:
    print("\n❌ ОШИБКА: Превышено время ожидания ответа от Todoist API")
    print("Проверьте интернет-соединение")
    sys.exit(1)
    
except requests.exceptions.ConnectionError:
    print("\n❌ ОШИБКА: Не удалось подключиться к Todoist API")
    print("Проверьте интернет-соединение")
    sys.exit(1)
    
except Exception as e:
    print(f"\n❌ ОШИБКА: {type(e).__name__}: {str(e)}")
    print("\nДетали ошибки:")
    import traceback
    traceback.print_exc()
    sys.exit(1)
