"""Простой скрипт для проверки токена Todoist."""
import requests

token = "a612386c43c8fbc40e960add701347045a293d9c"
headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

print("Проверка токена...")
try:
    r = requests.get("https://api.todoist.com/rest/v2/projects", headers=headers, timeout=10)
    print(f"Статус: {r.status_code}")
    if r.status_code == 200:
        projects = r.json()
        print(f"✅ Токен правильный! Найдено проектов: {len(projects)}")
        if projects:
            print("Проекты:")
            for p in projects[:3]:
                print(f"  - {p.get('name')}")
    elif r.status_code == 401:
        print("❌ Токен неверный или недействительный")
    else:
        print(f"❌ Ошибка: {r.status_code}")
        print(r.text[:200])
except Exception as e:
    print(f"❌ Ошибка: {e}")
