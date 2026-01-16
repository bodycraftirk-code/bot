"""Скрипт для установки библиотеки requests."""
import subprocess
import sys

print("=" * 60)
print("УСТАНОВКА БИБЛИОТЕКИ REQUESTS")
print("=" * 60)
print(f"\nВерсия Python: {sys.version}")
print(f"Путь к Python: {sys.executable}")
print(f"\nУстанавливаем requests...\n")

try:
    # Устанавливаем requests
    subprocess.check_call([sys.executable, "-m", "pip", "install", "requests==2.31.0"], 
                         stdout=sys.stdout, stderr=sys.stderr)
    print("\n✅ requests успешно установлена!")
    
    # Проверяем установку
    print("\nПроверяем установку...")
    import requests
    print(f"✅ requests установлена, версия: {requests.__version__}")
    
    print("\n" + "=" * 60)
    print("УСТАНОВКА ЗАВЕРШЕНА УСПЕШНО")
    print("=" * 60)
    print("\nТеперь перезапустите бота командой: python bot.py")
    
except subprocess.CalledProcessError as e:
    print(f"\n❌ Ошибка при установке: {e}")
    print("\nПопробуйте установить вручную:")
    print(f"  {sys.executable} -m pip install requests")
    sys.exit(1)
except ImportError as e:
    print(f"\n❌ Ошибка при проверке: {e}")
    print("Библиотека не установлена корректно")
    sys.exit(1)
