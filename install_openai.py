"""Скрипт для установки библиотеки openai."""
import subprocess
import sys

print("=" * 60)
print("УСТАНОВКА БИБЛИОТЕК OPENAI И PYTHON-DOTENV")
print("=" * 60)
print(f"\nВерсия Python: {sys.version}")
print(f"Путь к Python: {sys.executable}")
print(f"\nУстанавливаем openai и python-dotenv...\n")

try:
    # Устанавливаем библиотеки
    subprocess.check_call([sys.executable, "-m", "pip", "install", "openai>=1.0.0", "python-dotenv==1.0.0"], 
                         stdout=sys.stdout, stderr=sys.stderr)
    print("\n✅ openai и python-dotenv успешно установлены!")
    
    # Проверяем установку
    print("\nПроверяем установку...")
    import openai
    from dotenv import load_dotenv
    print(f"✅ openai установлена, версия: {openai.__version__ if hasattr(openai, '__version__') else 'установлена'}")
    print("✅ python-dotenv установлена")
    
    print("\n" + "=" * 60)
    print("УСТАНОВКА ЗАВЕРШЕНА УСПЕШНО")
    print("=" * 60)
    print("\nТеперь перезапустите бота командой: python bot.py")
    print("И убедитесь, что OPENAI_API_KEY настроен в config.py")
    
except subprocess.CalledProcessError as e:
    print(f"\n❌ Ошибка при установке: {e}")
    print("\nПопробуйте установить вручную:")
    print(f"  {sys.executable} -m pip install openai python-dotenv")
    sys.exit(1)
except ImportError as e:
    print(f"\n❌ Ошибка при проверке: {e}")
    print("Библиотека не установлена корректно")
    sys.exit(1)
