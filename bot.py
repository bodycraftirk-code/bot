"""
Telegram-бот для принятия решений о задачах.
Использует aiogram для взаимодействия с пользователем.
"""

import asyncio
import re
import logging
import uuid
import os
from datetime import datetime
from pathlib import Path
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram import F
from dotenv import load_dotenv

# Загружаем переменные окружения из .env файла
load_dotenv()

from config import BOT_TOKEN
from logic import make_decision
from lists import DiaryListType
from chaos_analyzer import analyze_chaos_item_with_ai, ChaosItemType, UrgencyLevel, Repeatability
from chaos_suggestions import generate_suggestions_from_analysis, AISuggestion, SuggestionType
from db_manager import DatabaseManager


# Настройка логирования
def setup_logging():
    """Настройка логирования в файл и консоль."""
    # Создаём директорию для логов, если её нет
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    
    # Имя файла с датой и временем
    log_filename = log_dir / f"bot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    
    # Настройка формата логов
    log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    date_format = '%Y-%m-%d %H:%M:%S'
    
    # Настройка корневого логгера
    logging.basicConfig(
        level=logging.DEBUG,
        format=log_format,
        datefmt=date_format,
        handlers=[
            # Хэндлер для записи в файл
            logging.FileHandler(log_filename, encoding='utf-8'),
            # Хэндлер для вывода в консоль
            logging.StreamHandler()
        ]
    )
    
    logger_instance = logging.getLogger(__name__)
    logger_instance.info(f"Логирование настроено. Файл логов: {log_filename}")
    return logger_instance


# Инициализация логгера
logger = setup_logging()

# ============================================================================
# ОПЦИОНАЛЬНАЯ ИНТЕГРАЦИЯ С TODOIST
# ============================================================================
# Чтобы отключить интеграцию, просто закомментируйте блок ниже или
# оставьте TODOIST_API_TOKEN пустым в config.py
try:
    from config import TODOIST_API_TOKEN
    from todoist_client import TodoistClient
    # Инициализация Todoist клиента (будет None если токен не настроен)
    todoist = TodoistClient(TODOIST_API_TOKEN) if TODOIST_API_TOKEN else None
    if todoist and todoist.is_enabled:
        logger.info("Todoist интеграция включена")
    else:
        logger.debug("Todoist интеграция отключена (токен не настроен)")
except ImportError as e:
    # Если модуль todoist_client не найден, интеграция отключена
    todoist = None
    error_msg = str(e)
    logger.warning(f"Модуль todoist_client не может быть загружен: {error_msg}")
    if "No module named 'requests'" in error_msg:
        logger.error("Библиотека 'requests' не установлена!")
        logger.info("Установите зависимости: pip install -r requirements.txt")
    else:
        logger.debug(f"Детали ошибки: {error_msg}")
        logger.info("Убедитесь, что файл todoist_client.py существует в директории с bot.py")
    logger.warning("Интеграция с Todoist отключена из-за ошибки импорта.")
except Exception as e:
    # Если произошла ошибка при инициализации, отключаем интеграцию
    todoist = None
    logger.warning(f"Ошибка при инициализации Todoist: {e}. Интеграция отключена.")

# ============================================================================
# ОПЦИОНАЛЬНАЯ ИНТЕГРАЦИЯ С AI МОДЕЛЯМИ (GIGACHAT, GPT, YANDEX GPT)
# ============================================================================
# Глобальные клиенты для разных моделей
_gigachat_client = None
_gpt_client = None
_yandex_client = None

# Используем openai_client как имя переменной для обратной совместимости (по умолчанию GigaChat)
openai_client = None

try:
    from typing import List, Dict
    
    # Читаем API ключи из переменных окружения (.env файл)
    GIGACHAT_API_KEY = os.getenv("GIGACHAT_API_KEY", "").strip()
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
    OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.proxyapi.ru/openai/v1").strip()
    YANDEX_GPT_API_KEY = os.getenv("YANDEX_GPT_API_KEY", "").strip()
    YANDEX_FOLDER_ID = os.getenv("YANDEX_FOLDER_ID", "").strip()
    
    # Инициализация GigaChat клиента
    if GIGACHAT_API_KEY:
        try:
            from gigachat import GigaChat
            
            _gigachat_client = GigaChat(credentials=GIGACHAT_API_KEY, verify_ssl_certs=False)
            
            # Создаем обертку для совместимости с OpenAI API
            class GigaChatAdapter:
                """Адаптер GigaChat для совместимости с OpenAI API."""
                def __init__(self, client):
                    self.client = client
                
                class Completions:
                    def __init__(self, adapter):
                        self.adapter = adapter
                    
                    def create(self, model: str, messages: List[Dict[str, str]], temperature: float = 0.7, max_tokens: int = 300):
                        """Создает ответ на основе сообщений (совместимо с OpenAI API)."""
                        # Формируем сообщение для GigaChat
                        system_parts = []
                        user_parts = []
                        
                        for msg in messages:
                            role = msg.get("role", "")
                            content = msg.get("content", "")
                            if role == "system":
                                system_parts.append(content)
                            elif role == "user":
                                user_parts.append(content)
                        
                        # Объединяем системное сообщение и пользовательские
                        full_text = ""
                        if system_parts:
                            full_text = "\n\n".join(system_parts) + "\n\n"
                        full_text += "\n\n".join(user_parts)
                        
                        # Вызываем GigaChat API
                        response = self.adapter.client.chat(full_text)
                        
                        # Формируем ответ в формате OpenAI для совместимости
                        class Response:
                            class Choice:
                                class Message:
                                    def __init__(self, content):
                                        self.content = content
                                def __init__(self, content):
                                    self.message = self.Message(content)
                            def __init__(self, content):
                                self.choices = [self.Choice(content)]
                        
                        # Извлекаем текст из ответа GigaChat
                        if hasattr(response, 'choices') and len(response.choices) > 0:
                            answer = response.choices[0].message.content
                        else:
                            answer = str(response)
                        
                        return Response(answer)
                
                class Chat:
                    def __init__(self, adapter):
                        self.adapter = adapter
                    
                    @property
                    def completions(self):
                        return GigaChatAdapter.Completions(self.adapter)
                
                @property
                def chat(self):
                    return self.Chat(self)
            
            # Создаем адаптер для GigaChat
            if _gigachat_client:
                openai_client = GigaChatAdapter(_gigachat_client)  # По умолчанию
                logger.info("GigaChat интеграция включена")
        except ImportError:
            logger.warning("Библиотека 'gigachat' не установлена! Установите: pip install gigachat")
        except Exception as e:
            logger.warning(f"Ошибка при инициализации GigaChat: {e}")
    
    # Инициализация OpenAI (GPT) клиента
    if OPENAI_API_KEY:
        try:
            from openai import OpenAI
            
            _gpt_client = OpenAI(
                api_key=OPENAI_API_KEY,
                base_url=OPENAI_BASE_URL
            )
            logger.info(f"OpenAI (GPT) интеграция включена (base_url: {OPENAI_BASE_URL})")
        except ImportError:
            logger.warning("Библиотека 'openai' не установлена! Установите: pip install openai")
        except Exception as e:
            logger.warning(f"Ошибка при инициализации OpenAI: {e}")
    
    # Инициализация Yandex GPT клиента
    if YANDEX_GPT_API_KEY and YANDEX_FOLDER_ID:
        try:
            from yandex_cloud_ml_sdk import YCloudML
            
            # Инициализируем SDK Yandex GPT
            yandex_sdk = YCloudML(
                folder_id=YANDEX_FOLDER_ID,
                auth=YANDEX_GPT_API_KEY
            )
            
            # Создаем обертку для совместимости с OpenAI API
            class YandexGPTAdapter:
                """Адаптер Yandex GPT для совместимости с OpenAI API."""
                def __init__(self, sdk, folder_id):
                    self.sdk = sdk
                    self.folder_id = folder_id
                    # Используем полный URI модели: gpt://{folder_id}/yandexgpt/latest
                    model_uri = f"gpt://{folder_id}/yandexgpt/latest"
                    self.model = sdk.models.completions(model_uri)
                
                class Completions:
                    def __init__(self, adapter):
                        self.adapter = adapter
                    
                    def create(self, model: str, messages: List[Dict[str, str]], temperature: float = 0.7, max_tokens: int = 300):
                        """Создает ответ на основе сообщений (совместимо с OpenAI API)."""
                        # Преобразуем сообщения OpenAI формата в формат Yandex GPT
                        yandex_messages = []
                        for msg in messages:
                            role = msg.get("role", "")
                            content = msg.get("content", "")
                            # Yandex GPT использует "text" вместо "content"
                            yandex_messages.append({
                                "role": role,
                                "text": content
                            })
                        
                        # Вызываем Yandex GPT API
                        try:
                            operation = self.adapter.model.configure(temperature=temperature).run_deferred(yandex_messages)
                            result = operation.wait()
                            
                            # Извлекаем текст из ответа
                            # Yandex GPT возвращает объект с alternatives, берем первую
                            if result and hasattr(result, 'alternatives') and result.alternatives and len(result.alternatives) > 0:
                                alternative = result.alternatives[0]
                                # Пробуем разные варианты доступа к тексту
                                if hasattr(alternative, 'text'):
                                    answer = alternative.text
                                elif hasattr(alternative, 'message') and hasattr(alternative.message, 'text'):
                                    answer = alternative.message.text
                                elif hasattr(alternative, 'message') and hasattr(alternative.message, 'content'):
                                    answer = alternative.message.content
                                else:
                                    # Если структура неожиданная, пробуем преобразовать в строку
                                    answer = str(alternative)
                            else:
                                answer = "Извините, не удалось получить ответ от Yandex GPT."
                            
                            # Формируем ответ в формате OpenAI для совместимости
                            class Response:
                                class Choice:
                                    class Message:
                                        def __init__(self, content):
                                            self.content = content
                                    def __init__(self, content):
                                        self.message = self.Message(content)
                                def __init__(self, content):
                                    self.choices = [self.Choice(content)]
                            
                            return Response(answer)
                        except Exception as e:
                            logger.error(f"Ошибка при запросе к Yandex GPT: {e}")
                            # Возвращаем ошибку в формате OpenAI
                            class Response:
                                class Choice:
                                    class Message:
                                        def __init__(self, content):
                                            self.content = content
                                    def __init__(self, content):
                                        self.message = self.Message(content)
                                def __init__(self, content):
                                    self.choices = [self.Choice(content)]
                            return Response(f"Ошибка: {str(e)}")
                
                class Chat:
                    def __init__(self, adapter):
                        self.adapter = adapter
                    
                    @property
                    def completions(self):
                        return YandexGPTAdapter.Completions(self.adapter)
                
                @property
                def chat(self):
                    return self.Chat(self)
            
            # Создаем адаптер для Yandex GPT
            _yandex_client = YandexGPTAdapter(yandex_sdk, YANDEX_FOLDER_ID)
            logger.info("Yandex GPT интеграция включена")
        except ImportError:
            logger.warning("Библиотека 'yandex-cloud-ml-sdk' не установлена! Установите: pip install yandex-cloud-ml-sdk")
            _yandex_client = None
        except Exception as e:
            logger.warning(f"Ошибка при инициализации Yandex GPT: {e}")
            _yandex_client = None
    elif YANDEX_GPT_API_KEY and not YANDEX_FOLDER_ID:
        logger.warning("Yandex GPT API ключ указан, но не указан YANDEX_FOLDER_ID в .env файле")
        _yandex_client = None
    else:
        _yandex_client = None
    
    if not openai_client:
        logger.warning("AI помощник отключен: ни один AI клиент не доступен")
        
except Exception as e:
    logger.warning(f"Ошибка при инициализации AI клиентов: {e}. AI помощник отключен.")


def get_ai_client(chat_id: int = None):
    """
    Возвращает правильный AI клиент на основе настроек пользователя.
    
    Args:
        chat_id: ID чата пользователя (опционально)
        
    Returns:
        AI клиент или None, если недоступен
    """
    if chat_id is None:
        # Если chat_id не указан, возвращаем клиент по умолчанию
        return openai_client
    
    # Получаем выбранную модель пользователя
    user_model = user_settings.get(chat_id, {}).get("ai_model", "gigachat")
    
    # Возвращаем соответствующий клиент
    if user_model == "gpt":
        if _gpt_client:
            return _gpt_client
        else:
            logger.warning(f"GPT клиент недоступен для chat_id={chat_id}, используем GigaChat")
            return openai_client  # Fallback на GigaChat
    elif user_model == "yandex_gpt":
        # Yandex GPT интеграция реализована
        if _yandex_client:
            return _yandex_client
        else:
            # Fallback: используем GigaChat (так как он лучше всего работает с русским языком)
            logger.debug(f"Yandex GPT клиент недоступен для chat_id={chat_id}, используем GigaChat как fallback")
            if openai_client:  # GigaChat
                return openai_client
            else:
                # Если GigaChat тоже недоступен, пробуем GPT
                logger.warning(f"GigaChat также недоступен, пробуем GPT")
                return _gpt_client if _gpt_client else None
    else:  # gigachat (по умолчанию)
        if openai_client:  # openai_client это GigaChatAdapter
            return openai_client
        else:
            logger.warning(f"GigaChat клиент недоступен для chat_id={chat_id}, пробуем GPT")
            return _gpt_client if _gpt_client else None  # Fallback на GPT, если доступен

# Системное сообщение для AI помощника
AI_SYSTEM_MESSAGE = "Ты вежливый и профессиональный личный помощник, работающий в Telegram."

# ============================================================================

# Состояния для FSM (Finite State Machine)
class DecisionStates(StatesGroup):
    waiting_task = State()  # Ожидание описания задачи
    waiting_source = State()
    waiting_consequences = State()
    waiting_goals = State()
    waiting_energy = State()
    waiting_time = State()
    waiting_feeling = State()
    waiting_rest_type = State()  # Ожидание ответа о типе отдыха
    waiting_rest_result = State()  # Ожидание ответа о результате отдыха
    waiting_ai_assistant = State()  # Ожидание сообщения для AI помощника
    waiting_chaos = State()  # Режим "Место хаоса" - сбор мыслей/дел/идей без структуры
    reviewing_chaos_items = State()  # Разбор элементов хаоса
    editing_chaos_item = State()  # Редактирование элемента хаоса
    editing_chaos_suggestion = State()  # Редактирование предложения ИИ
    selecting_list_for_chaos = State()  # Выбор списка для добавления элемента хаоса
    entering_calendar_time = State()  # Ввод времени для календарного события


# Создание бота и диспетчера
bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# Словарь для хранения ответов пользователей
user_answers = {}

# Словарь для хранения описаний задач пользователей
user_tasks = {}

# Словарь для хранения элементов хаоса пользователей
# Структура: {chat_id: [{"id": str, "text": str, "timestamp": datetime, "status": str, "user_id": int, "list_type": str}, ...]}
user_chaos_items = {}

# Инициализация менеджера БД для хранения списков
db_manager = DatabaseManager()

# user_diary_lists больше не используется - данные хранятся в SQLite3
# user_diary_lists = {}

# Внутреннее хранилище заметок
# Структура: {chat_id: [{"id": str, "text": str, "timestamp": datetime}, ...]}
user_notes = {}

# Настройки пользователей
# Структура: {chat_id: {"ai_model": "gigachat" | "gpt" | "yandex_gpt"}}
user_settings = {}


def get_source_keyboard() -> ReplyKeyboardMarkup:
    """Клавиатура для вопроса об источнике."""
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🌱 Хочу / интересно")],
            [KeyboardButton(text="🤍 Добровольная обязанность")],
            [KeyboardButton(text="🧹 Бытовые дела / рутина")],
            [KeyboardButton(text="😕 Не смог(ла) отказать")],
            [KeyboardButton(text="👥 Так принято")],
            [KeyboardButton(text="⚙️ Из \"надо\"")],
        ],
        resize_keyboard=True
    )
    return keyboard


def get_consequences_keyboard() -> ReplyKeyboardMarkup:
    """Клавиатура для вопроса о последствиях."""
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Будут конкретные последствия")],
            [KeyboardButton(text="Почти ничего не изменится")],
            [KeyboardButton(text="Только чувство вины / дискомфорт")],
        ],
        resize_keyboard=True
    )
    return keyboard


def get_goals_keyboard() -> ReplyKeyboardMarkup:
    """Клавиатура для вопроса о целях."""
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Да, напрямую")],
            [KeyboardButton(text="Косвенно")],
            [KeyboardButton(text="Нет")],
        ],
        resize_keyboard=True
    )
    return keyboard


def get_energy_keyboard() -> ReplyKeyboardMarkup:
    """Клавиатура для вопроса об энергии."""
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Да")],
            [KeyboardButton(text="Сомневаюсь")],
            [KeyboardButton(text="Нет")],
        ],
        resize_keyboard=True
    )
    return keyboard


def get_time_keyboard() -> ReplyKeyboardMarkup:
    """Клавиатура для вопроса о времени."""
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Да")],
            [KeyboardButton(text="Скорее нет")],
        ],
        resize_keyboard=True
    )
    return keyboard


def get_feeling_keyboard() -> ReplyKeyboardMarkup:
    """Клавиатура для вопроса об ощущениях."""
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Спокойствие / интерес")],
            [KeyboardButton(text="Лёгкое напряжение")],
            [KeyboardButton(text="Сильное давление / тревога")],
        ],
        resize_keyboard=True
    )
    return keyboard


def get_rest_type_keyboard() -> ReplyKeyboardMarkup:
    """Клавиатура для вопроса о типе отдыха."""
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Да, это отдых")],
            [KeyboardButton(text="Нет, не отдых")],
        ],
        resize_keyboard=True
    )
    return keyboard


def get_rest_result_keyboard() -> ReplyKeyboardMarkup:
    """Клавиатура для вопроса о результате отдыха."""
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Да, чувствую себя отдохнувшим")],
            [KeyboardButton(text="Нет, не чувствую себя отдохнувшим")],
        ],
        resize_keyboard=True
    )
    return keyboard


def get_start_keyboard() -> InlineKeyboardMarkup:
    """Главное меню с кнопками для выбора режима работы."""
    buttons = []
    
    # Кнопка AI помощника всегда в начале, если интеграция доступна
    if openai_client:
        buttons.append([InlineKeyboardButton(text="🤖 AI помощник", callback_data="ai_assistant")])
    
    # Кнопка разбора задачи
    buttons.append([InlineKeyboardButton(text="📋 Разобрать задачу", callback_data="start_decision")])
    
    # Кнопка "Место хаоса"
    buttons.append([InlineKeyboardButton(text="🧩 Место хаоса", callback_data="chaos_mode")])
    
    # Кнопка "Привести дела в порядок"
    buttons.append([InlineKeyboardButton(text="✨ Привести дела в порядок", callback_data="organize_chaos")])
    
    # Кнопка настроек
    buttons.append([InlineKeyboardButton(text="⚙️ Настройки", callback_data="settings_menu")])
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
    return keyboard


def get_settings_keyboard() -> InlineKeyboardMarkup:
    """Меню настроек."""
    buttons = []
    
    # Кнопка управления Todoist, если интеграция доступна
    if todoist and todoist.is_enabled:
        buttons.append([InlineKeyboardButton(text="📋 Управление Todoist", callback_data="todoist_menu")])
    
    # Кнопка управления AI помощником, если интеграция доступна
    if openai_client:
        buttons.append([InlineKeyboardButton(text="🤖 Управление AI помощником", callback_data="ai_management_menu")])
    
    # Кнопка возврата в главное меню
    buttons.append([InlineKeyboardButton(text="🔙 Главное меню", callback_data="back_to_main")])
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
    return keyboard


def get_ai_management_keyboard(chat_id: int) -> InlineKeyboardMarkup:
    """Меню управления AI помощником."""
    # Получаем текущую модель пользователя (по умолчанию gigachat)
    current_model = user_settings.get(chat_id, {}).get("ai_model", "gigachat")
    
    buttons = []
    
    # Кнопки выбора модели
    gigachat_text = "✅ GigaChat" if current_model == "gigachat" else "⚪ GigaChat"
    gpt_text = "✅ GPT" if current_model == "gpt" else "⚪ GPT"
    yandex_text = "✅ Yandex GPT" if current_model == "yandex_gpt" else "⚪ Yandex GPT"
    
    buttons.append([InlineKeyboardButton(text=gigachat_text, callback_data="ai_model:gigachat")])
    buttons.append([InlineKeyboardButton(text=gpt_text, callback_data="ai_model:gpt")])
    buttons.append([InlineKeyboardButton(text=yandex_text, callback_data="ai_model:yandex_gpt")])
    
    # Кнопка возврата в настройки
    buttons.append([InlineKeyboardButton(text="🔙 Настройки", callback_data="settings_menu")])
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
    return keyboard


def get_greeting_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура для кнопки после приветствия (использует главное меню)."""
    return get_start_keyboard()


def get_user_lists_context(chat_id: int) -> str:
    """
    Формирует контекст о списках пользователя для передачи в GPT (использует SQLite3).
    
    Args:
        chat_id: ID чата пользователя
        
    Returns:
        Строка с информацией о списках пользователя
    """
    try:
        user_lists = db_manager.get_user_lists_with_code(chat_id)
        
        if not user_lists:
            return "У пользователя пока нет записей в списках."
        
        context_parts = []
        for list_code, items in user_lists.items():
            list_type = DiaryListType.get_by_code(list_code)
            if list_type and items:
                list_name = list_type.display_name
                items_text = "\n".join([f"  - {item.get('text', '')}" for item in items[:10]])  # Максимум 10 элементов
                if len(items) > 10:
                    items_text += f"\n  ... и ещё {len(items) - 10} элементов"
                context_parts.append(f"{list_name}:\n{items_text}")
        
        if not context_parts:
            return "У пользователя пока нет записей в списках."
        
        return "\n\n".join(context_parts)
    except Exception as e:
        logger.error(f"Ошибка при получении контекста списков: {e}")
        return "У пользователя пока нет записей в списках."


def get_suggested_buttons_for_query(user_message: str, chat_id: int) -> list:
    """
    Определяет, какие кнопки релевантны для запроса пользователя.
    
    Args:
        user_message: Сообщение пользователя
        chat_id: ID чата
        
    Returns:
        Список кортежей (текст_кнопки, callback_data)
    """
    message_lower = user_message.lower()
    suggested_buttons = []
    
    # Если упоминаются списки или запрос на просмотр списка
    if any(word in message_lower for word in ["список", "списки", "покажи", "показать", "что посмотреть", "что почитать", "хочу купить"]):
        # Проверяем, есть ли у пользователя списки с данными
        if db_manager.has_lists(chat_id):
            suggested_buttons.append(("📚 Мои списки", "show_lists_menu"))
    
    # Если упоминаются задачи или разбор
    if any(word in message_lower for word in ["задача", "дела", "разобрать", "разбор"]):
        suggested_buttons.append(("📋 Разобрать задачу", "start_decision"))
    
    # Если упоминается место хаоса
    if any(word in message_lower for word in ["хаос", "место хаоса", "записать", "добавить"]):
        suggested_buttons.append(("🧩 Место хаоса", "chaos_mode"))
    
    # Если упоминается разбор накопленного
    if any(word in message_lower for word in ["разобрать", "привести в порядок", "накопленные"]):
        suggested_buttons.append(("✨ Привести дела в порядок", "organize_chaos"))
    
    return suggested_buttons


def get_chatgpt_response(user_message: str, chat_id: int = None) -> str:
    """
    Отправляет сообщение пользователя в AI и получает ответ.
    Использует модель, выбранную пользователем в настройках.
    Включает контекст о списках пользователя, если доступен.
    
    Args:
        user_message: Текстовое сообщение от пользователя
        chat_id: ID чата пользователя (опционально, для доступа к спискам)
        
    Returns:
        Ответ от AI или сообщение об ошибке
    """
    # Получаем правильный клиент на основе настроек пользователя
    client = get_ai_client(chat_id) if chat_id else openai_client
    
    if not client:
        return "Извините, AI помощник недоступен. Проверьте настройку API ключей в .env файле."
    
    try:
        # Формируем системное сообщение с контекстом о списках
        system_content = AI_SYSTEM_MESSAGE
        
        # Если есть chat_id, добавляем информацию о списках пользователя
        if chat_id:
            lists_context = get_user_lists_context(chat_id)
            if lists_context and "пока нет записей" not in lists_context:
                system_content += f"\n\nУ пользователя есть следующие списки:\n\n{lists_context}\n\n" \
                                 "Ты можешь отвечать на вопросы о содержимом этих списков, показывать элементы конкретных списков, " \
                                 "помогать найти информацию в списках. Если пользователь просит показать список, " \
                                 "перечисли элементы этого списка. Если список не найден или пуст, сообщи об этом."
            
            # Добавляем информацию о доступных функциях бота
            system_content += "\n\nУ бота есть следующие функции:\n" \
                            "- Разбор задач (кнопка 'Разобрать задачу')\n" \
                            "- Место хаоса (для быстрых записей)\n" \
                            "- Привести дела в порядок (разбор накопленных записей)\n" \
                            "- Просмотр списков\n" \
                            "В конце ответа можешь предложить пользователю воспользоваться одной из этих функций, если она релевантна его запросу."
        
        # Определяем модель на основе типа клиента
        # Если это GigaChatAdapter, модель не важна (игнорируется)
        # Если это OpenAI клиент, используем gpt-4o-mini
        model = "gpt-4o-mini"
        
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_content},
                {"role": "user", "content": user_message}
            ],
            temperature=0.7,
            max_tokens=300
        )
        
        # Извлекаем ответ из результата
        assistant_message = response.choices[0].message.content
        return assistant_message
        
    except Exception as e:
        logger.error(f"Ошибка при запросе к AI: {e}")
        return "Извините, произошла ошибка при обработке вашего запроса. Пожалуйста, попробуйте позже."


def get_next_task_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура для предложения разобрать следующее дело (использует главное меню)."""
    return get_start_keyboard()


def determine_list_type_with_ai(text: str, chat_id: int = None) -> str:
    """
    Определяет тип списка для текста с помощью AI.
    Использует модель, выбранную пользователем в настройках.
    
    Args:
        text: Текст задачи/мысли
        chat_id: ID чата пользователя (опционально)
        
    Returns:
        Код типа списка (например, "what_to_watch") или None при ошибке
    """
    # Получаем правильный клиент на основе настроек пользователя
    client = get_ai_client(chat_id) if chat_id else openai_client
    
    if not client:
        logger.warning("determine_list_type_with_ai: AI клиент недоступен")
        return None
    
    # Формируем список всех доступных списков для промпта
    lists_description = "\n".join([
        f"- {list_type.code}: {list_type.display_name}"
        for list_type in DiaryListType
    ])
    
    prompt = f"""Ты помощник, который определяет, в какой список дневника нужно добавить запись пользователя.

ВАЖНО: Списки дневника - это НЕ задачи и НЕ события календаря. Списки предназначены для хранения информации, идей, желаний, которые НЕ требуют немедленного действия и НЕ привязаны к конкретному времени.

Доступные списки:
{lists_description}

Запись пользователя: "{text}"

ПРАВИЛА КЛАССИФИКАЦИИ:
1. Если запись содержит конкретное действие, которое нужно выполнить ("купить хлеб", "позвонить маме", "написать отчет") → это ЗАДАЧА, НЕ список. Ответь: "thoughts_and_quotes" (это не для списков).

2. Если запись содержит конкретную дату/время/встречу ("встреча завтра в 15:00", "день рождения 20 февраля") → это СОБЫТИЕ КАЛЕНДАРЯ, НЕ список. Ответь: "thoughts_and_quotes" (это не для списков).

3. Если запись - это информация, идея, желание БЕЗ конкретного действия и БЕЗ даты/времени → это для списка. Выбери подходящий список:
   - Фильмы, сериалы, видео → "what_to_watch"
   - Книги, статьи, материалы для чтения → "what_to_read"
   - Музыка, подкасты, аудиокниги → "what_to_listen"
   - Места для посещения, рестораны, мероприятия → "where_to_go"
   - Желания, мечты, цели → "wish_list"
   - Покупки, товары → "want_to_buy"
   - Идеи подарков → "gift_ideas"
   - Обучение, курсы, навыки → "learning_and_development"
   - Путешествия, места для поездок → "places_and_travel"
   - Мысли, идеи, цитаты, заметки → "thoughts_and_quotes"

Определи, в какой список лучше всего добавить эту запись. Ответь ТОЛЬКО кодом списка (например: "what_to_watch" или "want_to_buy"), без дополнительных слов и объяснений.

Если запись - это задача или событие календаря, ответь: "thoughts_and_quotes"."""
    
    try:
        model = "gpt-4o-mini"  # Модель для OpenAI, для GigaChat игнорируется
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "Ты помощник, который классифицирует записи по спискам дневника. Отвечай ТОЛЬКО кодом списка, БЕЗ кавычек, БЕЗ дополнительных слов. Если запись - это задача или событие календаря, верни 'thoughts_and_quotes'."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=50
        )
        
        code = response.choices[0].message.content.strip()
        
        # Убираем кавычки, если они есть (AI иногда возвращает код в кавычках)
        code = code.strip('"\'`')
        
        # Проверяем, что код валидный
        if DiaryListType.get_by_code(code):
            logger.info(f"determine_list_type_with_ai: определён список '{code}' для текста '{text[:50]}...'")
            return code
        else:
            logger.warning(f"determine_list_type_with_ai: получен невалидный код '{code}', используем 'thoughts_and_quotes'")
            return "thoughts_and_quotes"
            
    except Exception as e:
        logger.error(f"determine_list_type_with_ai: ошибка при определении списка: {e}")
        return "thoughts_and_quotes"  # Значение по умолчанию


# Функция get_or_create_todoist_task_for_list удалена - списки больше не хранятся в Todoist
# Вместо этого используется SQLite3 через db_manager


def add_to_internal_list(chat_id: int, list_code: str, text: str) -> None:
    """
    Добавляет запись в список (использует SQLite3).
    
    Args:
        chat_id: ID чата пользователя
        list_code: Код списка
        text: Текст пункта
    """
    try:
        db_manager.add_item(chat_id, list_code, text)
        logger.info(f"add_to_internal_list: добавлена запись в список '{list_code}' для chat_id={chat_id}")
    except Exception as e:
        logger.error(f"Ошибка при добавлении в список: {e}")


def add_to_notes(chat_id: int, text: str) -> None:
    """
    Добавляет запись в заметки.
    
    Args:
        chat_id: ID чата
        text: Текст заметки
    """
    if chat_id not in user_notes:
        user_notes[chat_id] = []
    
    item = {
        "id": str(uuid.uuid4()),
        "text": text,
        "timestamp": datetime.now()
    }
    
    user_notes[chat_id].append(item)
    logger.info(f"add_to_notes: добавлена заметка для chat_id={chat_id}")


def is_greeting(text: str) -> bool:
    """Проверяет, является ли текст приветствием."""
    greetings = [
        "привет", "привет!", "здравствуйте", "здравствуй", 
        "здравствуй!", "здравствуйте!", "hi", "hello", "hey",
        "приветик", "салют", "хай"
    ]
    text_lower = text.lower().strip()
    # Убираем знаки препинания для проверки
    text_clean = re.sub(r'[^\w]', '', text_lower)
    return text_clean in [re.sub(r'[^\w]', '', g.lower()) for g in greetings]


# Маппинг текстов ответов на внутренние коды
SOURCE_MAPPING = {
    "🌱 Хочу / интересно": "want",
    "🤍 Добровольная обязанность": "duty",
    "😕 Не смог(ла) отказать": "cant_say_no",
    "👥 Так принято": "norms",
    "⚙️ Из \"надо\"": "must",
    "🧹 Бытовые дела / рутина": "routine",
}

CONSEQUENCES_MAPPING = {
    "Будут конкретные последствия": "high",
    "Почти ничего не изменится": "low",
    "Только чувство вины / дискомфорт": "guilt_only",
}

GOALS_MAPPING = {
    "Да, напрямую": "direct",
    "Косвенно": "indirect",
    "Нет": "none",
}

ENERGY_MAPPING = {
    "Да": "ok",
    "Сомневаюсь": "doubt",
    "Нет": "no",
}

TIME_MAPPING = {
    "Да": "yes",
    "Скорее нет": "probably_no",
}

FEELING_MAPPING = {
    "Спокойствие / интерес": "calm",
    "Лёгкое напряжение": "light_stress",
    "Сильное давление / тревога": "strong_pressure",
}

REST_TYPE_MAPPING = {
    "Да, это отдых": "rest",
    "Нет, не отдых": "not_rest",
}

REST_RESULT_MAPPING = {
    "Да, чувствую себя отдохнувшим": "rested",
    "Нет, не чувствую себя отдохнувшим": "not_rested",
}


@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    """Обработка команды /start - приветственное сообщение."""
    chat_id = message.chat.id
    user_id = message.from_user.id
    
    # Получаем имя пользователя
    first_name = message.from_user.first_name or "друг"
    
    logger.info(f"cmd_start: команда /start от user_id={user_id}, chat_id={chat_id}, имя={first_name}")
    
    # Очищаем предыдущее состояние, если есть
    await state.clear()
    if chat_id in user_answers:
        del user_answers[chat_id]
    if chat_id in user_tasks:
        del user_tasks[chat_id]
    
    # Не устанавливаем состояние - по умолчанию общение с ИИ
    # Получаем текущую модель пользователя
    current_model = user_settings.get(chat_id, {}).get("ai_model", "gigachat")
    
    # Уникальные приветственные сообщения для каждой модели
    model_greetings = {
        "gpt": (
            "Привет! 👋\n\n"
            "Я **GPT** — твой умный AI помощник от OpenAI! 🚀\n\n"
            "Я специализируюсь на обработке текста, анализе задач и общении. "
            "Могу помочь с разбором задач, работой со списками и просто поболтать.\n\n"
        ),
        "gigachat": (
            "Привет! 👋\n\n"
            "Я **GigaChat** — твой российский AI помощник от Сбера! 🇷🇺\n\n"
            "Я отлично понимаю контекст, работаю с русским языком и помогаю в решении задач. "
            "Готов помочь с разбором задач, списками и общением.\n\n"
        ),
        "yandex_gpt": (
            "Привет! 👋\n\n"
            "Я **Yandex GPT** — твой AI помощник от Яндекса! 🎯\n\n"
            "Я понимаю контекст разговора и помогаю структурировать информацию. "
            "Могу помочь с задачами, списками и общением на русском языке.\n\n"
        )
    }
    ai_greeting = model_greetings.get(current_model, model_greetings["gigachat"])
    
    welcome_text = (
        f"{ai_greeting}"
        f"**Как работают режимы:**\n"
        f"• Нажми на кнопку режима - активируется режим, все сообщения будут обрабатываться им\n"
        f"• Не выбрал режим? Пиши мне напрямую - я отвечу (AI помощник)\n\n"
        f"**Доступные режимы:**\n"
        f"• Разбор задачи - структурированный опрос для принятия решений\n"
        f"• Место хаоса - быстрые записи мыслей и идей\n"
        f"• Привести дела в порядок - разбор накопленных записей\n\n"
        f"Напиши мне что-нибудь или выбери режим из меню ниже."
    )
    
    await message.answer(welcome_text, reply_markup=get_start_keyboard(), parse_mode="Markdown")
    logger.debug(f"cmd_start: приветственное сообщение отправлено для chat_id={chat_id}")


@dp.callback_query(F.data == "chaos_mode")
async def handle_chaos_mode(callback: types.CallbackQuery, state: FSMContext):
    """Обработка нажатия кнопки 'Место хаоса'."""
    chat_id = callback.message.chat.id
    user_id = callback.from_user.id
    
    logger.info(f"handle_chaos_mode: нажата кнопка 'Место хаоса' от user_id={user_id}, chat_id={chat_id}")
    
    # Переходим в режим сбора хаоса
    await state.set_state(DecisionStates.waiting_chaos)
    
    # Инициализируем список элементов хаоса для пользователя, если его ещё нет
    if chat_id not in user_chaos_items:
        user_chaos_items[chat_id] = []
    
    # Отправляем сообщение с инструкциями
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="🔙 В главное меню", callback_data="back_to_main")]]
    )
    
    await callback.message.answer(
        "🧩 **Место хаоса**\n\n"
        "Это твоё место хаоса.\n"
        "Скидывай сюда мысли, дела, эмоции и идеи, не думая о структуре.\n"
        "Позже мы разберём это вместе в спокойном режиме.\n\n"
        "Просто отправляй свои мысли и идеи — они будут сохранены.",
        parse_mode="Markdown",
        reply_markup=keyboard
    )
    await callback.answer()


@dp.callback_query(F.data == "ai_assistant")
async def handle_ai_assistant(callback: types.CallbackQuery, state: FSMContext):
    """Обработка нажатия кнопки 'AI помощник' - активирует режим AI помощника."""
    chat_id = callback.message.chat.id
    user_id = callback.from_user.id
    
    logger.info(f"handle_ai_assistant: нажата кнопка 'AI помощник' от user_id={user_id}, chat_id={chat_id}")
    
    if not openai_client:
        await callback.answer("❌ AI помощник недоступен. Проверьте настройку GIGACHAT_API_KEY в config.py", show_alert=True)
        return
    
    # Устанавливаем состояние AI помощника - все сообщения будут обрабатываться AI
    await state.set_state(DecisionStates.waiting_ai_assistant)
    
    # Получаем текущую модель пользователя для приветствия
    current_model = user_settings.get(chat_id, {}).get("ai_model", "gigachat")
    model_names = {
        "gpt": "GPT",
        "gigachat": "GigaChat",
        "yandex_gpt": "Yandex GPT"
    }
    current_model_name = model_names.get(current_model, "GigaChat")
    
    # Отправляем сообщение
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="🔙 В главное меню", callback_data="back_to_main")]]
    )
    
    await callback.message.answer(
        f"🤖 Режим AI помощника ({current_model_name})\n\n"
        f"Я {current_model_name}, готов помочь!\n\n"
        "Напиши свой вопрос или сообщение, и я отвечу.\n"
        "Все твои сообщения будут обрабатываться мной, пока ты не вернешься в главное меню.",
        reply_markup=keyboard
    )
    await callback.answer()


@dp.callback_query(F.data == "start_decision")
async def handle_start_decision(callback: types.CallbackQuery, state: FSMContext):
    """Обработка нажатия кнопки 'Разобрать задачу'."""
    chat_id = callback.message.chat.id
    user_id = callback.from_user.id
    
    logger.info(f"handle_start_decision: нажата кнопка 'Разобрать задачу' от user_id={user_id}, chat_id={chat_id}")
    
    # Проверяем, есть ли уже описание задачи
    if chat_id in user_tasks and user_tasks[chat_id]:
        logger.debug(f"handle_start_decision: задача уже описана '{user_tasks[chat_id]}', начинаем опрос")
        # Если задача уже есть, начинаем опрос
        await start_survey(chat_id, state)
    else:
        logger.debug("handle_start_decision: задача не описана, просим описать")
        # Если задачи нет, просим её описать
        await callback.message.answer(
            "Напиши, какое дело или задачу ты хочешь разобрать."
        )
        await state.set_state(DecisionStates.waiting_task)
    
    await callback.answer()


async def start_survey(message_or_chat_id, state: FSMContext):
    """Запускает опрос с первым вопросом."""
    # Поддержка как Message, так и chat_id
    if isinstance(message_or_chat_id, types.Message):
        chat_id = message_or_chat_id.chat.id
        send_func = message_or_chat_id.answer
    else:
        chat_id = message_or_chat_id
        send_func = lambda text, **kwargs: bot.send_message(chat_id=chat_id, text=text, **kwargs)
    
    # Инициализация ответов для пользователя
    user_answers[chat_id] = {}
    
    # Устанавливаем состояние ДО отправки сообщения
    await state.set_state(DecisionStates.waiting_source)
    logger.debug(f"start_survey: состояние установлено на waiting_source для chat_id={chat_id}")
    
    # Получаем описание задачи, если есть
    task_text = ""
    if chat_id in user_tasks and user_tasks[chat_id]:
        task_text = f"Окей, разбираем задачу: «{user_tasks[chat_id]}».\n"
        task_text += "Сейчас я задам несколько вопросов, а в конце дам рекомендацию, что делать с этим делом.\n\n"
    
    await send_func(
        f"{task_text}Источник. «Почему ты это делаешь?»",
        reply_markup=get_source_keyboard()
    )
    logger.debug(f"start_survey: первый вопрос отправлен для chat_id={chat_id}")




def find_matching_key(text: str, mapping: dict):
    """Находит ключ в маппинге по тексту, игнорируя эмодзи и регистр."""
    if not text:
        logger.debug("find_matching_key: текст пустой")
        return None
    
    # Сначала точное совпадение
    if text in mapping:
        logger.debug(f"find_matching_key: найдено точное совпадение: '{text}'")
        return text
    
    # Убираем все эмодзи и спецсимволы, оставляем только буквы, цифры, пробелы и скобки
    # Используем более широкий паттерн для поддержки русских букв
    text_clean = re.sub(r'[^\w\s/()]', '', text, flags=re.UNICODE).strip().lower()
    # Убираем множественные пробелы
    text_clean = re.sub(r'\s+', ' ', text_clean).strip()
    logger.debug(f"find_matching_key: очищенный текст: '{text_clean}' (длина: {len(text_clean)})")
    
    # Ищем совпадение по очищенному тексту
    for key in mapping.keys():
        key_clean = re.sub(r'[^\w\s/()]', '', key, flags=re.UNICODE).strip().lower()
        key_clean = re.sub(r'\s+', ' ', key_clean).strip()
        logger.debug(f"find_matching_key: сравниваю '{text_clean}' (len={len(text_clean)}) с '{key_clean}' (len={len(key_clean)}) из '{key}'")
        if text_clean == key_clean:
            logger.info(f"find_matching_key: ✓ НАЙДЕНО совпадение: '{key}' для текста '{text}'")
            return key
    
    # Пробуем частичное совпадение (если текст содержит ключевые слова)
    if text_clean:
        text_words = set(text_clean.split())
        logger.debug(f"find_matching_key: слова в тексте: {text_words}")
        for key in mapping.keys():
            key_clean = re.sub(r'[^\w\s/()]', '', key, flags=re.UNICODE).strip().lower()
            key_clean = re.sub(r'\s+', ' ', key_clean).strip()
            key_words = set(key_clean.split())
            logger.debug(f"find_matching_key: слова в ключе '{key}': {key_words}")
            # Если все слова ключа есть в тексте
            if key_words and key_words.issubset(text_words):
                logger.info(f"find_matching_key: ✓ НАЙДЕНО частичное совпадение: '{key}' для текста '{text}'")
                return key
    
    logger.warning(f"find_matching_key: ✗ совпадение не найдено для текста '{text}'")
    return None


def is_cancel_command(text: str) -> bool:
    """Проверяет, является ли текст командой отмены/выхода."""
    if not text:
        return False
    
    cancel_commands = [
        "отмена", "отменить", "отменить опрос",
        "выход", "выйти", "выйти из опроса",
        "закончить", "закончить сеанс", "закончить опрос",
        "отмена опроса", "прервать", "прервать опрос",
        "стоп", "остановить", "cancel"
    ]
    
    text_lower = text.strip().lower()
    return text_lower in cancel_commands


async def cancel_survey(message: types.Message, state: FSMContext):
    """Отменяет текущий опрос и очищает состояние."""
    chat_id = message.chat.id
    
    logger.info(f"cancel_survey: отмена опроса для chat_id={chat_id}")
    
    # Очистка состояния
    await state.clear()
    if chat_id in user_answers:
        del user_answers[chat_id]
    if chat_id in user_tasks:
        del user_tasks[chat_id]
    
    await message.answer(
        "❌ Опрос отменён. Ты можешь начать заново командой /start.",
        reply_markup=types.ReplyKeyboardRemove()
    )
    logger.debug(f"cancel_survey: состояние очищено для chat_id={chat_id}")


# ============================================================================
# ХЭНДЛЕРЫ СОСТОЯНИЙ - должны быть зарегистрированы ПЕРВЫМИ
# ============================================================================

@dp.message(DecisionStates.waiting_task)
async def process_task(message: types.Message, state: FSMContext):
    """Обработка описания задачи от пользователя."""
    chat_id = message.chat.id
    text = message.text or ""
    
    logger.info(f"process_task: получено описание задачи от chat_id={chat_id}, текст='{text}'")
    
    # Проверка команды отмены
    if is_cancel_command(text):
        await cancel_survey(message, state)
        return
    
    if not text.strip():
        await message.answer("Пожалуйста, опиши задачу текстом.")
        return
    
    # Сохраняем описание задачи
    user_tasks[chat_id] = text.strip()
    logger.info(f"process_task: задача сохранена '{user_tasks[chat_id]}' для chat_id={chat_id}")
    
    # Запускаем опрос
    await start_survey(chat_id, state)


@dp.message(DecisionStates.waiting_source)
async def process_source(message: types.Message, state: FSMContext):
    """Обработка ответа на вопрос об источнике."""
    chat_id = message.chat.id
    text = message.text or ""
    
    logger.info(f"process_source: получен ответ от chat_id={chat_id}, текст='{text}'")
    
    # Проверка команды отмены
    if is_cancel_command(text):
        await cancel_survey(message, state)
        return
    
    logger.debug(f"process_source: доступные ключи: {list(SOURCE_MAPPING.keys())}")
    
    matched_key = find_matching_key(text, SOURCE_MAPPING)
    
    if not matched_key:
        logger.warning(f"process_source: ключ не найден для текста '{text}', chat_id={chat_id}")
        await message.answer(
            "Пожалуйста, выбери один из предложенных вариантов.\n\n"
            "Или напиши 'Отмена', чтобы прервать опрос.",
            reply_markup=get_source_keyboard()
        )
        return
    
    user_answers[chat_id]["source"] = SOURCE_MAPPING[matched_key]
    logger.info(f"process_source: сохранён ответ '{user_answers[chat_id]['source']}' для chat_id={chat_id}")
    await state.set_state(DecisionStates.waiting_consequences)
    logger.debug(f"process_source: состояние изменено на waiting_consequences для chat_id={chat_id}")
    
    await message.answer(
        "Последствия. «Что реально будет, если ты не сделаешь это в ближайшее время?»",
        reply_markup=get_consequences_keyboard()
    )
    logger.info(f"process_source: следующий вопрос отправлен для chat_id={chat_id}")


@dp.message(DecisionStates.waiting_consequences)
async def process_consequences(message: types.Message, state: FSMContext):
    """Обработка ответа на вопрос о последствиях."""
    chat_id = message.chat.id
    text = message.text
    
    logger.info(f"process_consequences: получен ответ от chat_id={chat_id}, текст='{text}'")
    
    # Проверка команды отмены
    if is_cancel_command(text):
        await cancel_survey(message, state)
        return
    
    matched_key = find_matching_key(text, CONSEQUENCES_MAPPING)
    
    if not matched_key:
        logger.warning(f"process_consequences: ключ не найден для текста '{text}', chat_id={chat_id}")
        await message.answer(
            "Пожалуйста, выбери один из предложенных вариантов.\n\n"
            "Или напиши 'Отмена', чтобы прервать опрос.",
            reply_markup=get_consequences_keyboard()
        )
        return
    
    user_answers[chat_id]["consequences"] = CONSEQUENCES_MAPPING[matched_key]
    logger.info(f"process_consequences: сохранён ответ '{user_answers[chat_id]['consequences']}' для chat_id={chat_id}")
    await state.set_state(DecisionStates.waiting_goals)
    
    await message.answer(
        "Цели. «Связано ли это с твоим текущим фокусом или важной сферой жизни?»",
        reply_markup=get_goals_keyboard()
    )
    logger.info(f"process_consequences: следующий вопрос отправлен для chat_id={chat_id}")


@dp.message(DecisionStates.waiting_goals)
async def process_goals(message: types.Message, state: FSMContext):
    """Обработка ответа на вопрос о целях."""
    chat_id = message.chat.id
    text = message.text
    
    logger.info(f"process_goals: получен ответ от chat_id={chat_id}, текст='{text}'")
    
    # Проверка команды отмены
    if is_cancel_command(text):
        await cancel_survey(message, state)
        return
    
    matched_key = find_matching_key(text, GOALS_MAPPING)
    
    if not matched_key:
        logger.warning(f"process_goals: ключ не найден для текста '{text}', chat_id={chat_id}")
        await message.answer(
            "Пожалуйста, выбери один из предложенных вариантов.\n\n"
            "Или напиши 'Отмена', чтобы прервать опрос.",
            reply_markup=get_goals_keyboard()
        )
        return
    
    user_answers[chat_id]["goals"] = GOALS_MAPPING[matched_key]
    logger.info(f"process_goals: сохранён ответ '{user_answers[chat_id]['goals']}' для chat_id={chat_id}")
    await state.set_state(DecisionStates.waiting_energy)
    
    await message.answer(
        "Энергия. «Соразмерен ли результат затраченной энергии?»",
        reply_markup=get_energy_keyboard()
    )
    logger.info(f"process_goals: следующий вопрос отправлен для chat_id={chat_id}")


@dp.message(DecisionStates.waiting_energy)
async def process_energy(message: types.Message, state: FSMContext):
    """Обработка ответа на вопрос об энергии."""
    chat_id = message.chat.id
    text = message.text
    
    logger.info(f"process_energy: получен ответ от chat_id={chat_id}, текст='{text}'")
    
    # Проверка команды отмены
    if is_cancel_command(text):
        await cancel_survey(message, state)
        return
    
    matched_key = find_matching_key(text, ENERGY_MAPPING)
    
    if not matched_key:
        logger.warning(f"process_energy: ключ не найден для текста '{text}', chat_id={chat_id}")
        await message.answer(
            "Пожалуйста, выбери один из предложенных вариантов.\n\n"
            "Или напиши 'Отмена', чтобы прервать опрос.",
            reply_markup=get_energy_keyboard()
        )
        return
    
    user_answers[chat_id]["energy"] = ENERGY_MAPPING[matched_key]
    logger.info(f"process_energy: сохранён ответ '{user_answers[chat_id]['energy']}' для chat_id={chat_id}")
    await state.set_state(DecisionStates.waiting_time)
    
    await message.answer(
        "Время. «Будет ли это иметь значение через 3 месяца?»",
        reply_markup=get_time_keyboard()
    )
    logger.info(f"process_energy: следующий вопрос отправлен для chat_id={chat_id}")


@dp.message(DecisionStates.waiting_time)
async def process_time(message: types.Message, state: FSMContext):
    """Обработка ответа на вопрос о времени."""
    chat_id = message.chat.id
    text = message.text
    
    logger.info(f"process_time: получен ответ от chat_id={chat_id}, текст='{text}'")
    
    # Проверка команды отмены
    if is_cancel_command(text):
        await cancel_survey(message, state)
        return
    
    matched_key = find_matching_key(text, TIME_MAPPING)
    
    if not matched_key:
        logger.warning(f"process_time: ключ не найден для текста '{text}', chat_id={chat_id}")
        await message.answer(
            "Пожалуйста, выбери один из предложенных вариантов.\n\n"
            "Или напиши 'Отмена', чтобы прервать опрос.",
            reply_markup=get_time_keyboard()
        )
        return
    
    user_answers[chat_id]["time"] = TIME_MAPPING[matched_key]
    logger.info(f"process_time: сохранён ответ '{user_answers[chat_id]['time']}' для chat_id={chat_id}")
    await state.set_state(DecisionStates.waiting_feeling)
    
    await message.answer(
        "Ощущение. «Какие чувства вызывает это дело?»",
        reply_markup=get_feeling_keyboard()
    )
    logger.info(f"process_time: следующий вопрос отправлен для chat_id={chat_id}")


async def send_final_result(message: types.Message, state: FSMContext, result: dict, chat_id: int):
    """Отправляет финальный результат и предлагает разобрать следующее дело."""
    # Получаем описание задачи, если есть
    task_info = ""
    task_description = ""
    if chat_id in user_tasks and user_tasks[chat_id]:
        task_description = user_tasks[chat_id]
        task_info = f"Задача: «{task_description}»\n\n"
    
    # Опциональная интеграция с Todoist
    # Создаем задачу в Todoist (только если решение не "delete" или "emotion_work")
    todoist_task_created = False
    if todoist and task_description:
        try:
            from todoist_client import create_todoist_task_from_decision
            todoist_task_created = create_todoist_task_from_decision(
                todoist, task_description, result
            )
            if todoist_task_created:
                task_info += "✅ Задача добавлена в Todoist!\n\n"
                logger.info(f"send_final_result: задача создана в Todoist для chat_id={chat_id}")
        except Exception as e:
            logger.warning(f"send_final_result: ошибка при создании задачи в Todoist: {e}")
            # Не прерываем выполнение, если Todoist не работает
    
    # Отправка результата
    await message.answer(
        f"📊 Результат\n\n{task_info}{result['message']}",
        reply_markup=types.ReplyKeyboardRemove()
    )
    logger.info(f"send_final_result: результат отправлен для chat_id={chat_id}")
    
    # Очистка состояния
    await state.clear()
    if chat_id in user_answers:
        del user_answers[chat_id]
    if chat_id in user_tasks:
        del user_tasks[chat_id]
    logger.debug(f"send_final_result: состояние очищено для chat_id={chat_id}")
    
    # Предложение продолжить работу (главное меню)
    await asyncio.sleep(1)  # Небольшая пауза перед следующим сообщением
    await message.answer(
        "Что хочешь сделать дальше? Выбери из меню:",
        reply_markup=get_next_task_keyboard()
    )
    # Не устанавливаем состояние, чтобы пользователь мог выбрать из меню
    logger.info(f"send_final_result: показано главное меню для chat_id={chat_id}")


@dp.message(DecisionStates.waiting_feeling)
async def process_feeling(message: types.Message, state: FSMContext):
    """Обработка ответа об ощущениях."""
    chat_id = message.chat.id
    text = message.text
    
    logger.info(f"process_feeling: получен ответ от chat_id={chat_id}, текст='{text}'")
    
    # Проверка команды отмены
    if is_cancel_command(text):
        await cancel_survey(message, state)
        return
    
    matched_key = find_matching_key(text, FEELING_MAPPING)
    
    if not matched_key:
        logger.warning(f"process_feeling: ключ не найден для текста '{text}', chat_id={chat_id}")
        await message.answer(
            "Пожалуйста, выбери один из предложенных вариантов.\n\n"
            "Или напиши 'Отмена', чтобы прервать опрос.",
            reply_markup=get_feeling_keyboard()
        )
        return
    
    user_answers[chat_id]["feeling"] = FEELING_MAPPING[matched_key]
    logger.info(f"process_feeling: сохранён ответ '{user_answers[chat_id]['feeling']}' для chat_id={chat_id}")
    
    # Проверяем, нужно ли задать вопрос об отдыхе
    # Если ощущение спокойное или это может быть отдых, спрашиваем
    if user_answers[chat_id]["feeling"] == "calm":
        await state.set_state(DecisionStates.waiting_rest_type)
        await message.answer(
            "Отдых и восстановление. «Это дело даёт тебе качественный отдых и восстановление?»",
            reply_markup=get_rest_type_keyboard()
        )
        logger.debug(f"process_feeling: задан вопрос об отдыхе для chat_id={chat_id}")
        return
    
    logger.info(f"process_feeling: все ответы собраны: {user_answers[chat_id]}")
    
    # Принятие решения на основе всех ответов
    result = make_decision(user_answers[chat_id])
    logger.info(f"process_feeling: решение принято: {result['decision']} для chat_id={chat_id}")
    
    # Используем общую функцию для отправки результата
    await send_final_result(message, state, result, chat_id)


@dp.message(DecisionStates.waiting_rest_type)
async def process_rest_type(message: types.Message, state: FSMContext):
    """Обработка ответа о типе отдыха."""
    chat_id = message.chat.id
    text = message.text
    
    logger.info(f"process_rest_type: получен ответ от chat_id={chat_id}, текст='{text}'")
    
    # Проверка команды отмены
    if is_cancel_command(text):
        await cancel_survey(message, state)
        return
    
    matched_key = find_matching_key(text, REST_TYPE_MAPPING)
    
    if not matched_key:
        logger.warning(f"process_rest_type: ключ не найден для текста '{text}', chat_id={chat_id}")
        await message.answer(
            "Пожалуйста, выбери один из предложенных вариантов.\n\n"
            "Или напиши 'Отмена', чтобы прервать опрос.",
            reply_markup=get_rest_type_keyboard()
        )
        return
    
    user_answers[chat_id]["rest_type"] = REST_TYPE_MAPPING[matched_key]
    logger.info(f"process_rest_type: сохранён ответ '{user_answers[chat_id]['rest_type']}' для chat_id={chat_id}")
    
    # Если это отдых, спрашиваем о результате
    if user_answers[chat_id]["rest_type"] == "rest":
        await state.set_state(DecisionStates.waiting_rest_result)
        await message.answer(
            "Результат отдыха. «Чувствуешь ли себя после этого отдохнувшим и восстановившимся?»",
            reply_markup=get_rest_result_keyboard()
        )
        logger.info(f"process_rest_type: задан вопрос о результате отдыха для chat_id={chat_id}")
    else:
        # Если не отдых, сразу переходим к решению
        logger.info(f"process_rest_type: все ответы собраны: {user_answers[chat_id]}")
        result = make_decision(user_answers[chat_id])
        await send_final_result(message, state, result, chat_id)


@dp.message(DecisionStates.waiting_rest_result)
async def process_rest_result(message: types.Message, state: FSMContext):
    """Обработка ответа о результате отдыха и выдача финального результата."""
    chat_id = message.chat.id
    text = message.text
    
    logger.info(f"process_rest_result: получен ответ от chat_id={chat_id}, текст='{text}'")
    
    # Проверка команды отмены
    if is_cancel_command(text):
        await cancel_survey(message, state)
        return
    
    matched_key = find_matching_key(text, REST_RESULT_MAPPING)
    
    if not matched_key:
        logger.warning(f"process_rest_result: ключ не найден для текста '{text}', chat_id={chat_id}")
        await message.answer(
            "Пожалуйста, выбери один из предложенных вариантов.\n\n"
            "Или напиши 'Отмена', чтобы прервать опрос.",
            reply_markup=get_rest_result_keyboard()
        )
        return
    
    user_answers[chat_id]["rest_result"] = REST_RESULT_MAPPING[matched_key]
    logger.info(f"process_rest_result: сохранён ответ '{user_answers[chat_id]['rest_result']}' для chat_id={chat_id}")
    logger.info(f"process_rest_result: все ответы собраны: {user_answers[chat_id]}")
    
    # Принятие решения на основе всех ответов
    result = make_decision(user_answers[chat_id])
    logger.info(f"process_rest_result: решение принято: {result['decision']} для chat_id={chat_id}")
    
    await send_final_result(message, state, result, chat_id)


# ============================================================================
# ОБЩИЕ ХЭНДЛЕРЫ - должны быть ПОСЛЕ хэндлеров состояний
# ============================================================================

# Хэндлер приветствий и описания задач - должен быть ПОСЛЕ хэндлеров состояний
@dp.callback_query(F.data == "organize_chaos")
async def handle_organize_chaos(callback: types.CallbackQuery, state: FSMContext):
    """Обработка нажатия кнопки 'Привести дела в порядок'."""
    chat_id = callback.message.chat.id
    user_id = callback.from_user.id
    
    logger.info(f"handle_organize_chaos: нажата кнопка 'Привести дела в порядок' от user_id={user_id}, chat_id={chat_id}")
    
    # Получаем все необработанные элементы хаоса
    unprocessed_items = []
    if chat_id in user_chaos_items:
        unprocessed_items = [
            item for item in user_chaos_items[chat_id]
            if item.get("status") == "unprocessed"
        ]
    
    if not unprocessed_items:
        # Если нет необработанных элементов
        await callback.message.answer(
            "В месте хаоса сейчас пусто.\n\n"
            "Сначала накидай туда несколько заметок или задач, а потом вернёмся к разбору.",
            reply_markup=get_start_keyboard()
        )
        await callback.answer()
        return
    
    # Сохраняем список ID элементов для разбора в состоянии
    items_to_review = [item["id"] for item in unprocessed_items]
    
    await state.set_state(DecisionStates.reviewing_chaos_items)
    await state.update_data(
        chaos_items_to_review=items_to_review,
        current_item_index=0,
        total_items=len(items_to_review)
    )
    
    logger.info(f"handle_organize_chaos: найдено {len(items_to_review)} элементов для разбора, chat_id={chat_id}")
    
    # Запускаем показ первого элемента (AI-анализ выполнится внутри)
    await show_next_chaos_item(callback.message, state, chat_id)
    await callback.answer()


async def show_next_chaos_item(message_or_callback, state: FSMContext, chat_id: int, analysis=None):
    """
    Показывает следующий элемент хаоса для разбора.
    
    Args:
        message_or_callback: Message или CallbackQuery объект
        state: FSM контекст
        chat_id: ID чата
        analysis: Опциональный предварительный анализ (если передан, используется вместо нового анализа)
    """
    data = await state.get_data()
    items_to_review = data.get("chaos_items_to_review", [])
    current_index = data.get("current_item_index", 0)
    total_items = data.get("total_items", 0)
    
    if not items_to_review or current_index >= len(items_to_review):
        # Все элементы разобраны
        await state.clear()
        send_func = message_or_callback.answer if hasattr(message_or_callback, 'answer') else message_or_callback.message.answer
        await send_func(
            "✅ Все элементы разобраны!\n\n"
            "В месте хаоса больше нет необработанных записей.",
            reply_markup=get_start_keyboard()
        )
        logger.info(f"show_next_chaos_item: все элементы разобраны для chat_id={chat_id}")
        return
    
    # Получаем текущий элемент
    current_item_id = items_to_review[current_index]
    current_item = None
    
    # Ищем элемент в user_chaos_items
    if chat_id in user_chaos_items:
        for item in user_chaos_items[chat_id]:
            if item["id"] == current_item_id:
                current_item = item
                break
    
    if not current_item:
        logger.warning(f"show_next_chaos_item: элемент с ID {current_item_id} не найден, пропускаем")
        # Пропускаем этот элемент и переходим к следующему
        await state.update_data(current_item_index=current_index + 1)
        await show_next_chaos_item(message_or_callback, state, chat_id)
        return
    
    # Получаем текст элемента
    item_text = current_item.get("text", "")
    item_timestamp = current_item.get("timestamp", datetime.now())
    list_type_code = current_item.get("list_type")
    list_type = DiaryListType.get_by_code(list_type_code) if list_type_code else None
    
    # Выполняем скрытый AI-анализ элемента (если не передан предварительный анализ)
    if analysis is None:
        # Получаем правильный клиент на основе настроек пользователя
        client = get_ai_client(chat_id) if chat_id else openai_client
        
        if client:
            logger.info(f"show_next_chaos_item: запускаем AI-анализ для элемента {current_index + 1}")
            analysis = analyze_chaos_item_with_ai(item_text, client)
            if analysis:
                logger.info(f"show_next_chaos_item: анализ завершён, тип: {analysis.item_type.code if analysis.item_type else 'None'}")
        else:
            analysis = None
    else:
        logger.info(f"show_next_chaos_item: используем предварительный анализ для элемента {current_index + 1}")
    
    # Форматируем дату
    if isinstance(item_timestamp, datetime):
        date_str = item_timestamp.strftime("%d.%m.%Y %H:%M")
    else:
        date_str = "неизвестно"
    
    # Формируем текст карточки на основе анализа
    card_text = f"📋 **Элемент {current_index + 1} из {total_items}**\n\n"
    
    # 1. Исходная запись из хаоса
    card_text += f"💭 **Исходная запись:**\n{item_text}\n\n"
    
    # 2. Предложение ИИ (структурированное)
    if analysis:
        card_text += "🤖 **Предложение ИИ:**\n"
        
        # Тип и что с этим сделать
        if analysis.item_type:
            action_map = {
                "task": "Создать задачу",
                "note": "Сохранить как заметку",
                "smart_note": "Сохранить как умную заметку (факт)",
                "project": "Создать проект",
                "habit": "Добавить как привычку",
                "reminder": "Создать напоминание",
                "emotion_work": "Добавить в запросы к психологу/ТОР",
                "calendar_event": "Добавить в календарь"
            }
            action = action_map.get(analysis.item_type.code, "Обработать")
            card_text += f"• {action} ({analysis.item_type.display_name})\n"
        
        # Куда положить (список) - показываем только для заметок, не для задач
        if analysis.item_type == ChaosItemType.NOTE:
            # Для заметок определяем список
            if list_type:
                card_text += f"• Куда: {list_type.display_name}\n"
            else:
                # Определяем список через AI, если еще не определен
                client = get_ai_client(chat_id) if chat_id else openai_client
                if client:
                    list_code_for_display = determine_list_type_with_ai(item_text, chat_id)
                    if list_code_for_display:
                        list_type_display = DiaryListType.get_by_code(list_code_for_display)
                        if list_type_display:
                            card_text += f"• Куда: {list_type_display.display_name}\n"
        elif analysis.item_type == ChaosItemType.TASK:
            card_text += "• Куда: Основной список задач\n"
        elif analysis.item_type == ChaosItemType.CALENDAR_EVENT:
            card_text += "• Куда: Календарь\n"
        elif analysis.item_type == ChaosItemType.PROJECT:
            card_text += "• Куда: Проекты\n"
        elif analysis.item_type == ChaosItemType.SMART_NOTE:
            card_text += "• Куда: Заметки\n"
        
        # Срочность и время
        if analysis.urgency and analysis.urgency != UrgencyLevel.UNKNOWN:
            urgency_emoji = {"high": "🔴", "low": "🟢", "someday": "🟡"}.get(analysis.urgency.code, "⚪")
            card_text += f"• Срочность: {urgency_emoji} {analysis.urgency.display_name}\n"
        
        if analysis.has_time_context and analysis.time_context:
            card_text += f"• Время: 📅 {analysis.time_context}\n"
        elif analysis.repeatability and analysis.repeatability == Repeatability.REGULAR:
            card_text += f"• Повторяемость: 🔄 {analysis.repeatability.display_name}\n"
    else:
        card_text += "🤖 **Предложение ИИ:**\nАнализ недоступен\n"
    
    # Генерируем структурированные предложения ИИ
    ai_suggestions = []
    if analysis:
        # Для заметок определяем список заранее
        list_code_for_note = None
        if analysis.item_type == ChaosItemType.NOTE:
            client = get_ai_client(chat_id) if chat_id else openai_client
            if client:
                list_code_for_note = determine_list_type_with_ai(item_text, chat_id)
        
        ai_suggestions = generate_suggestions_from_analysis(analysis, item_text, list_code=list_code_for_note)
    
    # Добавляем предложения ИИ в карточку
    if ai_suggestions:
        card_text += "\n\n🤖 **Предложения ИИ:**\n"
        for idx, suggestion in enumerate(ai_suggestions):
            # Получаем эмодзи для типа предложения
            type_emoji = {
                SuggestionType.CREATE_TASK: "✅",
                SuggestionType.CREATE_PROJECT: "📌",
                SuggestionType.CREATE_REMINDER: "⏰",
                SuggestionType.ADD_TO_LIST: "📚",
                SuggestionType.ADD_TO_CALENDAR: "📅",
                SuggestionType.SUGGEST_TIME: "⏰",
                SuggestionType.SAVE_NOTE: "🧠",
                SuggestionType.CREATE_HABIT: "🔁"
            }.get(suggestion.type, "•")
            card_text += f"\n{type_emoji} {suggestion.text}\n"
    
    card_text += f"\n🕐 Создано: {date_str}"
    
    # Формируем клавиатуру с кнопками действий
    keyboard_buttons = []
    
    # Сохраняем предложения в state для использования в обработчиках
    if analysis:
        await state.update_data(
            current_item_analysis=analysis.to_dict(),
            ai_suggestions=[s.to_dict() for s in ai_suggestions] if ai_suggestions else []
        )
    
    # Кнопка "Подтвердить рекомендацию ИИ" - в самом верху, если есть предложения ИИ
    if ai_suggestions:
        keyboard_buttons.append([InlineKeyboardButton(
            text="✅ Подтвердить рекомендацию ИИ",
            callback_data=f"chaos_confirm_all_ai:{current_item_id}"
        )])
    
    # Блок 0: Кнопки для предложений ИИ (✔️✏️❌)
    if ai_suggestions:
        for idx, suggestion in enumerate(ai_suggestions):
            suggestion_buttons = [
                InlineKeyboardButton(text="✔️", callback_data=f"chaos_sugg:confirm:{current_item_id}:{idx}"),
                InlineKeyboardButton(text="✏️", callback_data=f"chaos_sugg:edit:{current_item_id}:{idx}"),
                InlineKeyboardButton(text="❌", callback_data=f"chaos_sugg:remove:{current_item_id}:{idx}")
            ]
            keyboard_buttons.append(suggestion_buttons)
    
    # Блок 1: Кнопки ручного распределения (показываем только те, которых нет в предложениях ИИ)
    if ai_suggestions:  # Если есть предложения ИИ, добавляем разделитель
        keyboard_buttons.append([])  # Пустая строка-разделитель
    
    # Определяем, какие типы уже предложены ИИ
    suggested_types = set()
    if ai_suggestions:
        for suggestion in ai_suggestions:
            suggested_types.add(suggestion.type)
    
    # Маппинг типов предложений на типы ручных кнопок
    manual_buttons = []
    
    # Задача
    if SuggestionType.CREATE_TASK not in suggested_types:
        manual_buttons.append([InlineKeyboardButton(text="📝 Задача", callback_data=f"chaos_manual:task:{current_item_id}")])
    
    # Календарь
    if SuggestionType.ADD_TO_CALENDAR not in suggested_types:
        manual_buttons.append([InlineKeyboardButton(text="📅 Календарь", callback_data=f"chaos_manual:calendar:{current_item_id}")])
    
    # Заметка
    if SuggestionType.SAVE_NOTE not in suggested_types:
        manual_buttons.append([InlineKeyboardButton(text="🧠 Заметка", callback_data=f"chaos_manual:note:{current_item_id}")])
    
    # Список - всегда показываем кнопку
    manual_buttons.append([InlineKeyboardButton(text="📚 В список", callback_data=f"chaos_manual:list:{current_item_id}")])
    
    if manual_buttons:  # Добавляем только если есть кнопки
        keyboard_buttons.extend(manual_buttons)
    
    # Блок 2: Уточнить формулировку
    keyboard_buttons.append([InlineKeyboardButton(text="✏️ Уточнить формулировку", callback_data=f"chaos_action:edit:{current_item_id}")])
    
    # Блок 3: Быстрые действия (❌ Удалить и ✔️ Подтвердить)
    # Подтвердить активна, когда уже есть хотя бы одно подтверждённое предложение или выбран тип вручную
    # Пока что всегда показываем, так как можно подтвердить в любой момент
    quick_actions = [
        InlineKeyboardButton(text="❌ Удалить", callback_data=f"chaos_action:delete:{current_item_id}")
    ]
    
    # Кнопка "Подтвердить" - активна когда действие выбрано
    # Пока что показываем всегда (можно улучшить логику отслеживания выбранных действий)
    quick_actions.append(InlineKeyboardButton(text="✔️ Подтвердить", callback_data=f"chaos_action:confirm:{current_item_id}"))
    
    keyboard_buttons.append(quick_actions)
    
    # Блок 4: Навигация
    nav_buttons = []
    if current_index < len(items_to_review) - 1:
        nav_buttons.append(InlineKeyboardButton(text="➡️ Следующий", callback_data="chaos_next"))
    nav_buttons.append(InlineKeyboardButton(text="🏁 Завершить разбор", callback_data="chaos_finish"))
    nav_buttons.append(InlineKeyboardButton(text="🔙 В главное меню", callback_data="back_to_main"))
    keyboard_buttons.append(nav_buttons)
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
    
    # Отправляем карточку
    # Если это CallbackQuery, используем edit_text для обновления предыдущего сообщения
    if hasattr(message_or_callback, 'message') and hasattr(message_or_callback.message, 'edit_text'):
        # Это CallbackQuery - обновляем предыдущее сообщение
        try:
            await message_or_callback.message.edit_text(
                card_text,
                parse_mode="Markdown",
                reply_markup=keyboard
            )
        except Exception as e:
            # Если не удалось обновить (например, сообщение слишком длинное), отправляем новое
            logger.warning(f"show_next_chaos_item: не удалось обновить сообщение, отправляем новое: {e}")
            await message_or_callback.message.answer(
                card_text,
                parse_mode="Markdown",
                reply_markup=keyboard
            )
    else:
        # Это Message - отправляем новое сообщение
        await message_or_callback.answer(
            card_text,
            parse_mode="Markdown",
            reply_markup=keyboard
        )
    
    logger.info(f"show_next_chaos_item: показан элемент {current_index + 1}/{total_items} для chat_id={chat_id}")


@dp.callback_query(F.data.startswith("chaos_confirm_all_ai:"))
async def handle_chaos_confirm_all_ai(callback: types.CallbackQuery, state: FSMContext):
    """Обработка кнопки 'Подтвердить рекомендацию ИИ' - подтверждает первое предложение ИИ."""
    chat_id = callback.message.chat.id
    
    # Парсим callback_data: chaos_confirm_all_ai:item_id
    parts = callback.data.split(":")
    if len(parts) < 2:
        await callback.answer("❌ Ошибка: неверный формат")
        return
    
    item_id = parts[1]
    
    # Находим элемент
    current_item = None
    if chat_id in user_chaos_items:
        for item in user_chaos_items[chat_id]:
            if item["id"] == item_id:
                current_item = item
                break
    
    if not current_item:
        await callback.answer("❌ Элемент не найден")
        return
    
    # Получаем предложения ИИ из state
    data = await state.get_data()
    ai_suggestions_dict = data.get("ai_suggestions", [])
    
    if not ai_suggestions_dict:
        await callback.answer("❌ Предложения ИИ не найдены")
        return
    
    # Берем первое предложение ИИ и подтверждаем его
    first_suggestion_dict = ai_suggestions_dict[0]
    
    await callback.answer("⏳ Выполняю рекомендацию ИИ...")
    
    # Извлекаем данные из словаря предложения
    selected_action_type = first_suggestion_dict.get("type")
    selected_action_text = first_suggestion_dict.get("action_text") or current_item["text"]
    selected_action_params = first_suggestion_dict.get("params") or {}
    
    success = False
    action_done = False
    
    # Выполняем действие в зависимости от типа (используем ту же логику, что и в handle_chaos_action)
    if selected_action_type == SuggestionType.CREATE_TASK.value:
        if todoist and todoist.is_enabled:
            task = todoist.create_task(content=selected_action_text)
            if task:
                success = True
                action_done = True
                logger.info(f"handle_chaos_confirm_all_ai: задача создана в Todoist для элемента {item_id}")
        else:
            await callback.answer("❌ Todoist не настроен")
            return
    
    elif selected_action_type == SuggestionType.CREATE_PROJECT.value:
        if todoist and todoist.is_enabled:
            project = todoist.create_project(selected_action_text)
            if project:
                success = True
                action_done = True
                logger.info(f"handle_chaos_confirm_all_ai: проект создан в Todoist для элемента {item_id}")
        else:
            await callback.answer("❌ Todoist не настроен")
            return
    
    elif selected_action_type == SuggestionType.SAVE_NOTE.value:
        add_to_notes(chat_id, selected_action_text)
        success = True
        action_done = True
        logger.info(f"handle_chaos_confirm_all_ai: заметка сохранена для элемента {item_id}")
    
    elif selected_action_type == SuggestionType.ADD_TO_LIST.value:
        list_code = selected_action_params.get("list_code")
        if list_code:
            list_type = DiaryListType.get_by_code(list_code)
            if list_type:
                # Используем только локальное хранилище
                add_to_internal_list(chat_id, list_code, selected_action_text)
                success = True
                action_done = True
                logger.info(f"handle_chaos_confirm_all_ai: элемент добавлен в список '{list_type.display_name}' (локальное хранилище)")
    
    elif selected_action_type == SuggestionType.CREATE_REMINDER.value or selected_action_type == "create_reminder":
        if todoist and todoist.is_enabled:
            task = todoist.create_task(content=selected_action_text, due_string=selected_action_params.get("time_context"))
            if task:
                success = True
                action_done = True
                logger.info(f"handle_chaos_confirm_all_ai: напоминание создано в Todoist для элемента {item_id}")
        else:
            await callback.answer("❌ Todoist не настроен")
            return
    
    elif selected_action_type == SuggestionType.ADD_TO_CALENDAR.value or selected_action_type == "add_to_calendar":
        time_context = selected_action_params.get("time_context", "")
        if todoist and todoist.is_enabled:
            task = todoist.create_task(content=selected_action_text, due_string=time_context if time_context else None)
            if task:
                success = True
                action_done = True
                logger.info(f"handle_chaos_confirm_all_ai: событие календаря создано в Todoist для элемента {item_id}")
        else:
            await callback.answer("❌ Todoist не настроен")
            return
    
    elif selected_action_type == SuggestionType.CREATE_HABIT.value or selected_action_type == "create_habit":
        if todoist and todoist.is_enabled:
            task = todoist.create_task(content=selected_action_text)
            if task:
                success = True
                action_done = True
                logger.info(f"handle_chaos_confirm_all_ai: привычка создана в Todoist для элемента {item_id}")
        else:
            await callback.answer("❌ Todoist не настроен")
            return
    
    if success and action_done:
        current_item["status"] = "processed"
        await callback.answer("✅ Рекомендация ИИ выполнена!")
        
        # Очищаем выбранное действие
        await state.update_data(
            selected_action_type=None,
            selected_action_text=None,
            selected_action_params=None
        )
        
        # Переходим к следующему элементу
        current_index = data.get("current_item_index", 0)
        await state.update_data(current_item_index=current_index + 1)
        await show_next_chaos_item(callback, state, chat_id)
    else:
        await callback.answer("❌ Не удалось выполнить рекомендацию ИИ")


@dp.callback_query(F.data.startswith("chaos_sugg:"))
async def handle_chaos_suggestion(callback: types.CallbackQuery, state: FSMContext):
    """Обработка действий с предложениями ИИ (✔️✏️❌)."""
    chat_id = callback.message.chat.id
    
    # Парсим callback_data: chaos_sugg:action:item_id:suggestion_index
    parts = callback.data.split(":")
    if len(parts) < 4:
        await callback.answer("❌ Ошибка: неверный формат действия")
        return
    
    action = parts[1]  # confirm, edit, remove
    item_id = parts[2]
    suggestion_idx = int(parts[3])
    
    logger.info(f"handle_chaos_suggestion: action={action}, item_id={item_id}, suggestion_idx={suggestion_idx}, chat_id={chat_id}")
    
    # Получаем предложения из state
    data = await state.get_data()
    ai_suggestions_dict = data.get("ai_suggestions", [])
    
    if suggestion_idx >= len(ai_suggestions_dict):
        await callback.answer("❌ Предложение не найдено")
        return
    
    # Восстанавливаем предложение
    suggestion_data = ai_suggestions_dict[suggestion_idx]
    suggestion = AISuggestion.from_dict(suggestion_data)
    
    # Находим элемент
    current_item = None
    if chat_id in user_chaos_items:
        for item in user_chaos_items[chat_id]:
            if item["id"] == item_id:
                current_item = item
                break
    
    if not current_item:
        await callback.answer("❌ Элемент не найден")
        return
    
    if action == "confirm":
        # ✔️ Подтвердить предложение ИИ - только отмечаем выбор, не выполняем сразу
        # Сохраняем выбранное действие в state
        await state.update_data(
            selected_action_type=suggestion.type.value,
            selected_action_text=suggestion.action_text or current_item["text"],
            selected_action_params=suggestion.params or {}
        )
        await callback.answer("✅ Предложение выбрано. Нажми 'Подтвердить' для выполнения.")
        
        # Обновляем карточку (можно показать визуально, что действие выбрано)
        await show_next_chaos_item(callback, state, chat_id)
        return
    
    elif action == "edit":
        # ✏️ Уточнить формулировку - переходим в состояние редактирования предложения
        await state.set_state(DecisionStates.editing_chaos_suggestion)
        await state.update_data(
            editing_item_id=item_id,
            editing_suggestion_idx=suggestion_idx
        )
        await callback.message.answer(
            f"✏️ **Уточнить формулировку**\n\n"
            f"Текущее предложение: {suggestion.text}\n\n"
            f"Отправь новую формулировку:",
            parse_mode="Markdown",
            reply_markup=ReplyKeyboardMarkup(
                keyboard=[[KeyboardButton(text="❌ Отмена")]],
                resize_keyboard=True
            )
        )
        await callback.answer()
        return
    
    elif action == "remove":
        # ❌ Убрать - удаляем предложение из списка
        ai_suggestions_dict.pop(suggestion_idx)
        await state.update_data(ai_suggestions=ai_suggestions_dict)
        await callback.answer("❌ Предложение удалено")
        
        # Обновляем карточку без этого предложения
        await show_next_chaos_item(callback, state, chat_id)
        return
    
    else:
        await callback.answer("❌ Неизвестное действие")


@dp.callback_query(F.data.startswith("chaos_manual:"))
async def handle_chaos_manual(callback: types.CallbackQuery, state: FSMContext):
    """Обработка ручного выбора типа (📝 Задача, 📅 Календарь и т.д.)."""
    chat_id = callback.message.chat.id
    
    # Парсим callback_data: chaos_manual:type:item_id
    parts = callback.data.split(":")
    if len(parts) < 3:
        await callback.answer("❌ Ошибка: неверный формат действия")
        return
    
    manual_type = parts[1]  # task, calendar, project, habit, note, list, reminder
    item_id = parts[2]
    
    logger.info(f"handle_chaos_manual: type={manual_type}, item_id={item_id}, chat_id={chat_id}")
    
    # Находим элемент
    current_item = None
    if chat_id in user_chaos_items:
        for item in user_chaos_items[chat_id]:
            if item["id"] == item_id:
                current_item = item
                break
    
    if not current_item:
        await callback.answer("❌ Элемент не найден")
        return
    
    # В зависимости от типа сохраняем выбор (выполнение произойдет при нажатии "Подтвердить")
    if manual_type == "task":
        # Сохраняем выбор - создать задачу
        await state.update_data(
            selected_action_type="create_task",
            selected_action_text=current_item["text"],
            selected_action_params={}
        )
        await callback.answer("✅ Выбрано: Задача. Нажми 'Подтвердить' для выполнения.")
        await show_next_chaos_item(callback, state, chat_id)
        return
    
    elif manual_type == "project":
        # Сохраняем выбор - создать проект
        await state.update_data(
            selected_action_type="create_project",
            selected_action_text=current_item["text"],
            selected_action_params={}
        )
        await callback.answer("✅ Выбрано: Проект. Нажми 'Подтвердить' для выполнения.")
        await show_next_chaos_item(callback, state, chat_id)
        return
    
    elif manual_type == "note":
        # Сохраняем выбор - сохранить как заметку
        await state.update_data(
            selected_action_type="save_note",
            selected_action_text=current_item["text"],
            selected_action_params={}
        )
        await callback.answer("✅ Выбрано: Заметка. Нажми 'Подтвердить' для выполнения.")
        await show_next_chaos_item(callback, state, chat_id)
        return
    
    elif manual_type == "list":
        # Добавить в список - показываем выбор списков
        # Создаём inline-клавиатуру со списками
        # Сохраняем item_id в состоянии ДО создания кнопок (чтобы использовать в callback)
        await state.update_data(chaos_list_item_id=item_id)
        
        list_buttons = []
        for list_type in DiaryListType:
            # Используем только код списка в callback_data (item_id уже в state)
            # Формат: "lst:{code}" - короче, укладывается в лимит 64 байта
            list_buttons.append([InlineKeyboardButton(
                text=list_type.display_name,
                callback_data=f"lst:{list_type.code}"
            )])
        
        # Кнопка "Отмена"
        list_buttons.append([InlineKeyboardButton(text="❌ Отмена", callback_data="lst_cancel")])
        
        list_keyboard = InlineKeyboardMarkup(inline_keyboard=list_buttons)
        
        await callback.message.edit_text(
            f"📚 Выбери список для:\n\n*{current_item['text'][:100]}...*",
            parse_mode="Markdown",
            reply_markup=list_keyboard
        )
        await callback.answer()
        
        await state.set_state(DecisionStates.selecting_list_for_chaos)
        return
    
    elif manual_type == "reminder":
        # Сохраняем выбор - создать напоминание
        await state.update_data(
            selected_action_type="create_reminder",
            selected_action_text=current_item["text"],
            selected_action_params={}
        )
        await callback.answer("✅ Выбрано: Напоминание. Нажми 'Подтвердить' для выполнения.")
        await show_next_chaos_item(callback, state, chat_id)
        return
    
    elif manual_type == "habit":
        # Сохраняем выбор - создать привычку
        await state.update_data(
            selected_action_type="create_habit",
            selected_action_text=current_item["text"],
            selected_action_params={}
        )
        await callback.answer("✅ Выбрано: Привычка. Нажми 'Подтвердить' для выполнения.")
        await show_next_chaos_item(callback, state, chat_id)
        return
    
    elif manual_type == "calendar":
        # Добавить в календарь - просим ввести время
        await callback.message.edit_text(
            f"📅 Введи время для события:\n\n*{current_item['text'][:100]}...*\n\n"
            "Можно указать:\n"
            "• Конкретную дату: \"15 января\", \"завтра\", \"2025-01-20\"\n"
            "• Время: \"сегодня в 18:00\", \"завтра в 10:00\"\n"
            "• Относительное время: \"через 2 часа\", \"через неделю\"",
            parse_mode="Markdown"
        )
        await callback.answer()
        
        # Сохраняем item_id в состоянии
        await state.update_data(chaos_calendar_item_id=item_id)
        await state.set_state(DecisionStates.entering_calendar_time)
        return
    
    else:
        await callback.answer("❌ Неизвестный тип")


@dp.callback_query(F.data.startswith("chaos_action:"))
async def handle_chaos_action(callback: types.CallbackQuery, state: FSMContext):
    """Обработка действий с элементом хаоса."""
    chat_id = callback.message.chat.id
    
    # Парсим callback_data: chaos_action:action:item_id[:extra]
    parts = callback.data.split(":")
    if len(parts) < 3:
        await callback.answer("❌ Ошибка: неверный формат действия")
        return
    
    action = parts[1]
    item_id = parts[2]
    extra = parts[3] if len(parts) > 3 else None
    
    logger.info(f"handle_chaos_action: action={action}, item_id={item_id}, chat_id={chat_id}")
    
    # Находим элемент
    current_item = None
    if chat_id in user_chaos_items:
        for item in user_chaos_items[chat_id]:
            if item["id"] == item_id:
                current_item = item
                break
    
    if not current_item:
        await callback.answer("❌ Элемент не найден")
        return
    
    # Обработка разных действий
    if action == "edit":
        # Уточнить формулировку - переходим в состояние редактирования
        await state.set_state(DecisionStates.editing_chaos_item)
        await state.update_data(editing_item_id=item_id)
        await callback.message.answer(
            "✏️ **Уточнить формулировку**\n\n"
            "Попробуй сформулировать первый конкретный шаг.\n\n"
            "**Пример хорошей задачи:** действие + важный контекст (как, когда, с кем, где, бюджет) + зачем.\n\n"
            "Отправь новую формулировку:",
            parse_mode="Markdown",
            reply_markup=ReplyKeyboardMarkup(
                keyboard=[[KeyboardButton(text="❌ Отмена")]],
                resize_keyboard=True
            )
        )
        await callback.answer()
        return
    
    elif action == "confirm":
        # ✔️ Подтвердить - выполняем выбранное действие и отправляем в Todoist
        data = await state.get_data()
        selected_action_type = data.get("selected_action_type")
        selected_action_text = data.get("selected_action_text", current_item["text"])
        selected_action_params = data.get("selected_action_params", {})
        
        if not selected_action_type:
            await callback.answer("❌ Сначала выбери действие (подтверди предложение ИИ или выбери категорию вручную)")
            return
        
        await callback.answer("⏳ Выполняю действие...")
        
        success = False
        action_done = False
        
        # Выполняем действие в зависимости от типа
        if selected_action_type == "create_task" or selected_action_type == SuggestionType.CREATE_TASK.value:
            if todoist and todoist.is_enabled:
                task = todoist.create_task(content=selected_action_text)
                if task:
                    success = True
                    action_done = True
                    logger.info(f"handle_chaos_action: задача создана в Todoist для элемента {item_id}")
            else:
                await callback.answer("❌ Todoist не настроен. Настрой интеграцию для создания задач.")
                return
        
        elif selected_action_type == "create_project" or selected_action_type == SuggestionType.CREATE_PROJECT.value:
            if todoist and todoist.is_enabled:
                project = todoist.create_project(selected_action_text)
                if project:
                    success = True
                    action_done = True
                    logger.info(f"handle_chaos_action: проект создан в Todoist для элемента {item_id}")
            else:
                await callback.answer("❌ Todoist не настроен. Настрой интеграцию для создания проектов.")
                return
        
        elif selected_action_type == "save_note" or selected_action_type == SuggestionType.SAVE_NOTE.value:
            add_to_notes(chat_id, selected_action_text)
            success = True
            action_done = True
            logger.info(f"handle_chaos_action: заметка сохранена для элемента {item_id}")
        
        elif selected_action_type == "create_reminder" or selected_action_type == SuggestionType.CREATE_REMINDER.value:
            # Для напоминания создаём задачу (можно добавить дату позже)
            if todoist and todoist.is_enabled:
                task = todoist.create_task(content=selected_action_text, due_string=selected_action_params.get("time_context"))
                if task:
                    success = True
                    action_done = True
                    logger.info(f"handle_chaos_action: напоминание создано в Todoist для элемента {item_id}")
            else:
                await callback.answer("❌ Todoist не настроен. Настрой интеграцию для создания напоминаний.")
                return
        
        elif selected_action_type == "add_to_calendar" or selected_action_type == SuggestionType.ADD_TO_CALENDAR.value:
            # Добавить в календарь - создаём задачу с датой
            time_context = selected_action_params.get("time_context", "")
            if todoist and todoist.is_enabled:
                task = todoist.create_task(content=selected_action_text, due_string=time_context if time_context else None)
                if task:
                    success = True
                    action_done = True
                    logger.info(f"handle_chaos_action: событие календаря создано в Todoist для элемента {item_id}")
            else:
                await callback.answer("❌ Todoist не настроен. Настрой интеграцию для календаря.")
                return
        
        elif selected_action_type == "add_to_list" or selected_action_type == SuggestionType.ADD_TO_LIST.value:
            # Добавить в список - используем SQLite3 через db_manager
            list_code = selected_action_params.get("list_code")
            if list_code:
                list_type = DiaryListType.get_by_code(list_code)
                if list_type:
                    # Используем только внутреннее хранилище (Mini App будет работать с CloudStorage отдельно)
                    add_to_internal_list(chat_id, list_code, selected_action_text)
                    success = True
                    action_done = True
                    logger.info(f"handle_chaos_action: элемент добавлен в список '{list_type.display_name}' (локальное хранилище)")
        
        elif selected_action_type == "create_habit" or selected_action_type == SuggestionType.CREATE_HABIT.value:
            # Привычка - создаём задачу (Todoist поддерживает повторяющиеся задачи через due_string с повторением)
            if todoist and todoist.is_enabled:
                # Для привычек можно использовать due_string с повторением, но упростим - просто создаём задачу
                task = todoist.create_task(content=selected_action_text)
                if task:
                    success = True
                    action_done = True
                    logger.info(f"handle_chaos_action: привычка создана в Todoist для элемента {item_id}")
            else:
                await callback.answer("❌ Todoist не настроен. Настрой интеграцию для привычек.")
                return
        
        if success and action_done:
            current_item["status"] = "processed"
            await callback.answer("✅ Действие выполнено")
            
            # Если это добавление в список, показываем кнопку просмотра списка
            if selected_action_type == "add_to_list" or selected_action_type == SuggestionType.ADD_TO_LIST.value:
                list_code = selected_action_params.get("list_code")
                if list_code:
                    list_type = DiaryListType.get_by_code(list_code)
                    if list_type:
                        keyboard_buttons = [
                            [InlineKeyboardButton(
                                text=f"📋 Показать список «{list_type.display_name}»",
                                callback_data=f"show_list:{list_code}"
                            )],
                            [InlineKeyboardButton(text="➡️ Следующий элемент", callback_data="chaos_next")]
                        ]
                        keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
                        
                        await callback.message.edit_text(
                            f"✅ **Действие выполнено**\n\n*{selected_action_text}*\n\nДобавлено в: {list_type.display_name}",
                            parse_mode="Markdown",
                            reply_markup=keyboard
                        )
                        
                        # Очищаем выбранное действие
                        await state.update_data(
                            selected_action_type=None,
                            selected_action_text=None,
                            selected_action_params=None
                        )
                        
                        # Сохраняем, что мы показали кнопку (не переходим сразу к следующему)
                        return
            
            # Очищаем выбранное действие
            await state.update_data(
                selected_action_type=None,
                selected_action_text=None,
                selected_action_params=None
            )
            
            # Переходим к следующему элементу
            current_index = data.get("current_item_index", 0)
            await state.update_data(current_item_index=current_index + 1)
            await show_next_chaos_item(callback, state, chat_id)
        else:
            await callback.answer("❌ Не удалось выполнить действие")
        return
    
    elif action == "delete":
        # ❌ Удалить - мгновенно помечаем элемент как deleted и переходим к следующему
        if chat_id in user_chaos_items:
            for item in user_chaos_items[chat_id]:
                if item["id"] == item_id:
                    # Помечаем как deleted (или можно удалить совсем)
                    user_chaos_items[chat_id] = [item for item in user_chaos_items[chat_id] if item["id"] != item_id]
                    break
        await callback.answer("❌ Элемент удалён")
        logger.info(f"handle_chaos_action: элемент {item_id} удалён, chat_id={chat_id}")
        
        # Мгновенно переходим к следующему элементу
        data = await state.get_data()
        current_index = data.get("current_item_index", 0)
        await state.update_data(current_item_index=current_index + 1)
        await show_next_chaos_item(callback, state, chat_id)
        return
    
    elif action == "create_task":
        # Создать задачу в Todoist
        if todoist and todoist.is_enabled:
            task = todoist.create_task(content=current_item["text"], due_string=extra if extra else None)
            if task:
                current_item["status"] = "processed"
                await callback.answer("✅ Задача создана в Todoist")
            else:
                await callback.answer("❌ Ошибка создания задачи")
        else:
            await callback.answer("⚠️ Todoist не настроен")
        # Переходим к следующему
        data = await state.get_data()
        current_index = data.get("current_item_index", 0)
        await state.update_data(current_item_index=current_index + 1)
        await show_next_chaos_item(callback, state, chat_id)
        return
    
    elif action == "create_project":
        # Создать проект в Todoist
        if todoist and todoist.is_enabled:
            project = todoist.create_project(current_item["text"])
            if project:
                current_item["status"] = "processed"
                await callback.answer("✅ Проект создан в Todoist")
            else:
                await callback.answer("❌ Ошибка создания проекта")
        else:
            await callback.answer("⚠️ Todoist не настроен")
        # Переходим к следующему
        data = await state.get_data()
        current_index = data.get("current_item_index", 0)
        await state.update_data(current_item_index=current_index + 1)
        await show_next_chaos_item(callback, state, chat_id)
        return
    
    elif action == "save_note":
        # Сохранить как заметку
        add_to_notes(chat_id, current_item["text"])
        current_item["status"] = "processed"
        await callback.answer("✅ Сохранено как заметка")
        # Переходим к следующему
        data = await state.get_data()
        current_index = data.get("current_item_index", 0)
        await state.update_data(current_item_index=current_index + 1)
        await show_next_chaos_item(callback, state, chat_id)
        return
    
    elif action == "add_to_list":
        # Добавить в список дневника (этот обработчик больше не используется, но оставляем для совместимости)
        # Используется новая логика через selected_action_type
        await callback.answer("❌ Устаревший обработчик. Используйте новую логику.")
        return
    
    else:
        await callback.answer("❌ Неизвестное действие")


@dp.callback_query(F.data == "chaos_next")
async def handle_chaos_next(callback: types.CallbackQuery, state: FSMContext):
    """Обработка кнопки 'Следующий' при разборе элементов хаоса."""
    chat_id = callback.message.chat.id
    
    data = await state.get_data()
    current_index = data.get("current_item_index", 0)
    
    # Переходим к следующему элементу
    await state.update_data(current_item_index=current_index + 1)
    
    await show_next_chaos_item(callback, state, chat_id)
    await callback.answer()


@dp.callback_query(F.data == "chaos_finish")
async def handle_chaos_finish(callback: types.CallbackQuery, state: FSMContext):
    """Обработка кнопки 'Завершить разбор'."""
    chat_id = callback.message.chat.id
    
    await state.clear()
    
    await callback.message.edit_text(
        "✅ Разбор завершён.\n\n"
        "Все просмотренные элементы остались в месте хаоса.",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="🔙 В главное меню", callback_data="back_to_main")]]
        )
    )
    await callback.answer()
    logger.info(f"handle_chaos_finish: разбор завершён для chat_id={chat_id}")


@dp.callback_query(F.data.startswith("lst:"))
async def handle_chaos_list_select(callback: types.CallbackQuery, state: FSMContext):
    """Обработка выбора списка для элемента хаоса."""
    chat_id = callback.message.chat.id
    
    # Парсим callback_data: lst:list_code
    parts = callback.data.split(":")
    if len(parts) < 2:
        await callback.answer("❌ Ошибка: неверный формат")
        return
    
    list_code = parts[1]
    
    # Получаем item_id из состояния
    data = await state.get_data()
    item_id = data.get("chaos_list_item_id")
    if not item_id:
        await callback.answer("❌ Ошибка: элемент не найден")
        return
    
    logger.info(f"handle_chaos_list_select: item_id={item_id}, list_code={list_code}, chat_id={chat_id}")
    
    # Находим элемент
    current_item = None
    if chat_id in user_chaos_items:
        for item in user_chaos_items[chat_id]:
            if item["id"] == item_id:
                current_item = item
                break
    
    if not current_item:
        await callback.answer("❌ Элемент не найден")
        return
    
    # Получаем тип списка
    list_type = DiaryListType.get_by_code(list_code)
    if not list_type:
        await callback.answer("❌ Неизвестный тип списка")
        return
    
    # Сохраняем выбор в state (выполнение произойдет при нажатии "Подтвердить")
    await state.update_data(
        selected_action_type="add_to_list",
        selected_action_text=current_item["text"],
        selected_action_params={"list_code": list_code}
    )
    
    # Возвращаемся к карточке элемента
    await state.set_state(DecisionStates.reviewing_chaos_items)
    await callback.answer(f"✅ Выбран список: «{list_type.display_name}». Нажми 'Подтвердить' для выполнения.")
    await show_next_chaos_item(callback, state, chat_id)


@dp.callback_query(F.data == "lst_cancel")
async def handle_chaos_list_cancel(callback: types.CallbackQuery, state: FSMContext):
    """Обработка отмены выбора списка."""
    # Возвращаемся к разбору
    await state.set_state(DecisionStates.reviewing_chaos_items)
    chat_id = callback.message.chat.id
    
    # Очищаем chaos_list_item_id из состояния
    data = await state.get_data()
    data.pop("chaos_list_item_id", None)
    await state.set_data(data)
    
    await callback.answer("❌ Отменено")
    await show_next_chaos_item(callback, state, chat_id)


@dp.message(DecisionStates.selecting_list_for_chaos)
async def handle_selecting_list_message(message: types.Message, state: FSMContext):
    """Обработка сообщений в состоянии выбора списка (не должно происходить, но на всякий случай)."""
    await message.answer("Пожалуйста, выбери список из кнопок выше, или отмени действие.")


@dp.message(DecisionStates.entering_calendar_time)
async def handle_calendar_time_message(message: types.Message, state: FSMContext):
    """Обработка ввода времени для календарного события."""
    chat_id = message.chat.id
    time_text = message.text.strip()
    
    data = await state.get_data()
    item_id = data.get("chaos_calendar_item_id")
    
    if not item_id:
        await message.answer("❌ Ошибка: не найден элемент")
        await state.set_state(DecisionStates.reviewing_chaos_items)
        return
    
    # Находим элемент
    current_item = None
    if chat_id in user_chaos_items:
        for item in user_chaos_items[chat_id]:
            if item["id"] == item_id:
                current_item = item
                break
    
    if not current_item:
        await message.answer("❌ Элемент не найден")
        await state.set_state(DecisionStates.reviewing_chaos_items)
        return
    
    # Сохраняем выбор - добавить в календарь с указанным временем
    # Выбор сохраняется в state, выполнение произойдёт при нажатии "Подтвердить"
    await state.update_data(
        selected_action_type="add_to_calendar",
        selected_action_text=current_item["text"],
        selected_action_params={"time_context": time_text}
    )
    await message.answer(
        f"✅ Выбрано: Календарь на {time_text}. Нажми 'Подтвердить' для создания задачи в Todoist.",
        reply_markup=types.ReplyKeyboardRemove()
    )
    
    # Возвращаемся к разбору
    await state.set_state(DecisionStates.reviewing_chaos_items)
    await show_next_chaos_item(message, state, chat_id)


@dp.message(DecisionStates.editing_chaos_suggestion)
async def handle_chaos_suggestion_edit_message(message: types.Message, state: FSMContext):
    """Обработка редактирования предложения ИИ."""
    chat_id = message.chat.id
    user_id = message.from_user.id
    text = message.text.strip()
    
    logger.info(f"handle_chaos_suggestion_edit_message: получен текст для редактирования предложения, user_id={user_id}, chat_id={chat_id}")
    
    # Проверяем отмену
    if is_cancel_command(text):
        await state.set_state(DecisionStates.reviewing_chaos_items)
        await message.answer("❌ Редактирование отменено", reply_markup=types.ReplyKeyboardRemove())
        # Показываем текущий элемент снова
        data = await state.get_data()
        await show_next_chaos_item(message, state, chat_id)
        return
    
    # Получаем данные из state
    data = await state.get_data()
    item_id = data.get("editing_item_id")
    suggestion_idx = data.get("editing_suggestion_idx")
    ai_suggestions_dict = data.get("ai_suggestions", [])
    
    if not item_id or suggestion_idx is None or suggestion_idx >= len(ai_suggestions_dict):
        await message.answer("❌ Ошибка: предложение не найдено", reply_markup=types.ReplyKeyboardRemove())
        await state.set_state(DecisionStates.reviewing_chaos_items)
        return
    
    # Обновляем текст предложения
    suggestion_data = ai_suggestions_dict[suggestion_idx]
    suggestion = AISuggestion.from_dict(suggestion_data)
    suggestion.action_text = text
    suggestion.text = suggestion.text.split(":")[0] + f": «{text[:50]}{'...' if len(text) > 50 else ''}»"
    ai_suggestions_dict[suggestion_idx] = suggestion.to_dict()
    
    await state.set_state(DecisionStates.reviewing_chaos_items)
    await state.update_data(ai_suggestions=ai_suggestions_dict)
    await message.answer("✅ Формулировка предложения обновлена", reply_markup=types.ReplyKeyboardRemove())
    
    # Показываем обновлённую карточку
    await show_next_chaos_item(message, state, chat_id)


@dp.message(DecisionStates.editing_chaos_item)
async def handle_chaos_edit_message(message: types.Message, state: FSMContext):
    """Обработка редактирования элемента хаоса."""
    chat_id = message.chat.id
    user_id = message.from_user.id
    text = message.text.strip()
    
    logger.info(f"handle_chaos_edit_message: получен текст для редактирования, user_id={user_id}, chat_id={chat_id}")
    
    # Проверяем отмену
    if is_cancel_command(text):
        await state.set_state(DecisionStates.reviewing_chaos_items)
        await message.answer("❌ Редактирование отменено", reply_markup=types.ReplyKeyboardRemove())
        # Показываем текущий элемент снова
        data = await state.get_data()
        await show_next_chaos_item(message, state, chat_id)
        return
    
    # Получаем ID редактируемого элемента
    data = await state.get_data()
    item_id = data.get("editing_item_id")
    
    if not item_id:
        await message.answer("❌ Ошибка: элемент не найден", reply_markup=types.ReplyKeyboardRemove())
        await state.set_state(DecisionStates.reviewing_chaos_items)
        return
    
    # Находим и обновляем элемент (новая формулировка становится истиной, старая игнорируется)
    updated_item = None
    if chat_id in user_chaos_items:
        for item in user_chaos_items[chat_id]:
            if item["id"] == item_id:
                item["text"] = text  # Новая формулировка
                item["timestamp"] = datetime.now()  # Обновляем время
                updated_item = item
                logger.info(f"handle_chaos_edit_message: элемент {item_id} обновлён с новой формулировкой (первый шаг)")
                break
    
    if not updated_item:
        await message.answer("❌ Ошибка: элемент не найден", reply_markup=types.ReplyKeyboardRemove())
        await state.set_state(DecisionStates.reviewing_chaos_items)
        return
    
    await state.set_state(DecisionStates.reviewing_chaos_items)
    
    # Перезапускаем AI-анализ на основе нового текста (GPT пересобирает предложения)
    # Считается, что это "первый шаг"
    analysis = None
    if openai_client:
        logger.info(f"handle_chaos_edit_message: перезапускаем AI-анализ для обновлённого элемента {item_id} (первый шаг)")
        analysis = analyze_chaos_item_with_ai(text, openai_client, is_first_step=True)
        if analysis:
            logger.info(f"handle_chaos_edit_message: анализ завершён, тип: {analysis.item_type.code if analysis.item_type else 'None'}")
    
    # Обновляем индекс элемента в списке для отображения
    data = await state.get_data()
    items_to_review = data.get("chaos_items_to_review", [])
    if item_id in items_to_review:
        current_index = items_to_review.index(item_id)
        await state.update_data(current_item_index=current_index)
    
    await message.answer("✅ Формулировка обновлена. Пересобираю предложения...", reply_markup=types.ReplyKeyboardRemove())
    
    # Показываем обновлённую карточку с новым анализом
    await show_next_chaos_item(message, state, chat_id, analysis=analysis)


@dp.message(DecisionStates.waiting_chaos)
async def handle_chaos_message(message: types.Message, state: FSMContext):
    """Обработка сообщений в режиме 'Место хаоса' - простое сохранение записей."""
    chat_id = message.chat.id
    user_id = message.from_user.id
    text = message.text or ""
    username = message.from_user.username or "Unknown"
    
    logger.info(f"handle_chaos_message: получено сообщение от {username} (ID: {chat_id}): {text[:100]}")
    
    # Проверка команды выхода
    if is_cancel_command(text) or text.strip().lower() in ["выход", "выйти", "/exit"]:
        await state.clear()
        await message.answer(
            "Выход из режима 'Место хаоса'.",
            reply_markup=get_start_keyboard()
        )
        logger.info(f"handle_chaos_message: выход из режима хаоса для chat_id={chat_id}")
        return
    
    # Инициализируем список элементов, если его ещё нет
    if chat_id not in user_chaos_items:
        user_chaos_items[chat_id] = []
    
    # Определяем тип списка с помощью AI
    chat_id = message.chat.id
    list_code = determine_list_type_with_ai(text, chat_id)
    list_type = DiaryListType.get_by_code(list_code) if list_code else None
    
    # Создаём новую запись (пока без добавления в Todoist)
    item_id = str(uuid.uuid4())
    chaos_item = {
        "id": item_id,
        "text": text,
        "timestamp": datetime.now(),
        "status": "pending_confirmation",  # Ожидает подтверждения
        "user_id": user_id,
        "list_type": list_code,  # Код типа списка, предложенный ИИ
        "suggested_list_type": list_code  # Сохраняем предложение ИИ
    }
    
    # Временно добавляем в список (будет обработан после подтверждения)
    user_chaos_items[chat_id].append(chaos_item)
    
    logger.info(f"handle_chaos_message: получено предложение ИИ для chat_id={chat_id}, список: {list_type.display_name if list_type else 'заметка'}")
    
    # Формируем сообщение с предложением ИИ и кнопками
    if list_type:
        response_text = f"💡 ИИ предлагает добавить в список «{list_type.display_name}»:\n\n{text}"
    else:
        response_text = f"💡 ИИ предлагает сохранить как заметку:\n\n{text}"
    
    # Создаём кнопки
    keyboard_buttons = [
        [
            InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"chaos_confirm_ai:{item_id}"),
            InlineKeyboardButton(text="📋 Разобрать позже", callback_data=f"chaos_postpone:{item_id}")
        ],
        [InlineKeyboardButton(text="🔙 В главное меню", callback_data="back_to_main")]
    ]
    keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
    
    # Отправляем сообщение с предложением
    await message.answer(response_text, reply_markup=keyboard)


@dp.callback_query(F.data.startswith("chaos_confirm_ai:"))
async def handle_chaos_confirm_ai(callback: types.CallbackQuery, state: FSMContext):
    """Обработка подтверждения предложения ИИ - добавляем в Todoist."""
    chat_id = callback.message.chat.id
    
    # Парсим callback_data: chaos_confirm_ai:item_id
    parts = callback.data.split(":")
    if len(parts) < 2:
        await callback.answer("❌ Ошибка: неверный формат")
        return
    
    item_id = parts[1]
    
    # Находим элемент
    current_item = None
    if chat_id in user_chaos_items:
        for item in user_chaos_items[chat_id]:
            if item["id"] == item_id:
                current_item = item
                break
    
    if not current_item:
        await callback.answer("❌ Элемент не найден")
        return
    
    # Получаем предложенный тип списка
    list_code = current_item.get("suggested_list_type") or current_item.get("list_type")
    list_type = DiaryListType.get_by_code(list_code) if list_code else None
    
    # Добавляем только во внутреннее хранилище (списки больше не хранятся в Todoist)
    success = False
    if list_type:
        # Используем только внутреннее хранилище
        add_to_internal_list(chat_id, list_code, current_item["text"])
        success = True
        logger.info(f"handle_chaos_confirm_ai: элемент добавлен в список '{list_type.display_name}' (локальное хранилище)")
    else:
        # Сохраняем как заметку
        add_to_notes(chat_id, current_item["text"])
        success = True
    
    # Помечаем элемент как обработанный
    current_item["status"] = "processed"
    
    if success:
        await callback.answer("✅ Добавлено!")
        list_name = list_type.display_name if list_type else "заметки"
        
        # Формируем клавиатуру с кнопкой просмотра списка
        keyboard_buttons = []
        if list_type:
            keyboard_buttons.append([InlineKeyboardButton(
                text=f"📋 Показать список «{list_name}»",
                callback_data=f"show_list:{list_type.code}"
            )])
        keyboard_buttons.append([InlineKeyboardButton(text="🔙 В главное меню", callback_data="back_to_main")])
        keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
        
        await callback.message.edit_text(
            f"✅ **Подтверждено и добавлено**\n\n*{current_item['text']}*\n\nДобавлено в: {list_name}",
            parse_mode="Markdown",
            reply_markup=keyboard
        )
    else:
        await callback.answer("❌ Ошибка при добавлении")
    logger.info(f"handle_chaos_confirm_ai: элемент {item_id} подтверждён и добавлен для chat_id={chat_id}")


@dp.callback_query(F.data.startswith("chaos_postpone:"))
async def handle_chaos_postpone(callback: types.CallbackQuery, state: FSMContext):
    """Обработка кнопки 'Разобрать позже' - сохраняем как unprocessed."""
    chat_id = callback.message.chat.id
    
    # Парсим callback_data: chaos_postpone:item_id
    parts = callback.data.split(":")
    if len(parts) < 2:
        await callback.answer("❌ Ошибка: неверный формат")
        return
    
    item_id = parts[1]
    
    # Находим элемент
    current_item = None
    if chat_id in user_chaos_items:
        for item in user_chaos_items[chat_id]:
            if item["id"] == item_id:
                current_item = item
                break
    
    if not current_item:
        await callback.answer("❌ Элемент не найден")
        return
    
    # Помечаем как unprocessed для разбора позже
    current_item["status"] = "unprocessed"
    
    await callback.answer("📋 Сохранено для разбора позже")
    
    # Формируем клавиатуру с кнопкой "Привести дела в порядок"
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[[
            InlineKeyboardButton(
                text="🗂️ Привести дела в порядок",
                callback_data="organize_chaos"
            )
        ], [
            InlineKeyboardButton(text="🔙 В главное меню", callback_data="back_to_main")
        ]]
    )
    
    await callback.message.edit_text(
        f"📋 **Сохранено для разбора позже**\n\n*{current_item['text']}*\n\nИспользуй кнопку ниже для разбора накопленных записей.",
        parse_mode="Markdown",
        reply_markup=keyboard
    )
    logger.info(f"handle_chaos_postpone: элемент {item_id} помечен как unprocessed для chat_id={chat_id}")


@dp.message(DecisionStates.reviewing_chaos_items)
async def handle_reviewing_chaos_items_message(message: types.Message, state: FSMContext):
    """Обработка сообщений в режиме разбора элементов хаоса - игнорируем текстовые сообщения."""
    # В режиме разбора элементы показываются через кнопки, текстовые сообщения игнорируем
    # Пользователь может использовать кнопки навигации
    logger.debug(f"handle_reviewing_chaos_items_message: получено текстовое сообщение в режиме разбора, игнорируем")
    await message.answer(
        "Используй кнопки для навигации между элементами.\n"
        "Или нажми «Завершить разбор», чтобы вернуться в меню.",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="🔙 В главное меню", callback_data="back_to_main")]]
        )
    )


def should_trigger_task_analysis(text: str) -> bool:
    """
    Определяет, является ли сообщение описанием задачи, которую нужно разобрать.
    Короткие конкретные действия обычно являются задачами.
    """
    text_lower = text.lower().strip()
    
    # Если сообщение слишком длинное (больше 100 символов) - скорее всего это не задача
    if len(text) > 100:
        return False
    
    # Если содержит слова, указывающие на вопрос или запрос информации - не задача
    question_words = ["как", "что", "где", "когда", "почему", "зачем", "кто", "какой", "какая", "какое"]
    if any(text_lower.startswith(q + " ") or text_lower.startswith(q + "?") for q in question_words):
        return False
    
    # Если содержит слова, указывающие на запрос списка - не задача
    list_words = ["составить список", "показать список", "мой список", "список желаний", "список дел"]
    if any(word in text_lower for word in list_words):
        return False
    
    # Если сообщение короткое и конкретное (меньше 50 символов) - скорее всего задача
    if len(text) < 50 and len(text.split()) < 10:
        return True
    
    return False


async def handle_default_ai_message(message: types.Message, state: FSMContext):
    """Обработка сообщений по умолчанию - общение с ИИ."""
    chat_id = message.chat.id
    user_message = message.text or ""
    username = message.from_user.username or "Unknown"
    
    logger.info(f"handle_default_ai_message: получено сообщение от {username} (ID: {chat_id}): {user_message}")
    
    # Проверка команды отмены или возврата (если в каком-то состоянии)
    if is_cancel_command(user_message) or user_message.strip().lower() in ["меню", "главное меню"]:
        await state.clear()
        await message.answer(
            "Возвращаемся в главное меню.",
            reply_markup=get_start_keyboard()
        )
        logger.info(f"handle_default_ai_message: возврат в главное меню для chat_id={chat_id}")
        return
    
    # Все режимы активируются только по кнопкам, не автоматически
    # Режимы: "Разобрать задачу", "Место хаоса", "Привести дела в порядок" - только через кнопки меню
    
    # Отправляем индикатор "печатает..."
    await message.bot.send_chat_action(chat_id=chat_id, action="typing")
    
    # Получаем ответ от ChatGPT с доступом к спискам пользователя
    response = get_chatgpt_response(user_message, chat_id=chat_id)
    
    # Определяем релевантные кнопки на основе запроса
    suggested_buttons = get_suggested_buttons_for_query(user_message, chat_id)
    
    # Формируем клавиатуру
    keyboard_buttons = []
    if suggested_buttons:
        for btn_text, callback_data in suggested_buttons:
            keyboard_buttons.append([InlineKeyboardButton(text=btn_text, callback_data=callback_data)])
    
    # Всегда добавляем кнопку главного меню
    keyboard_buttons.append([InlineKeyboardButton(text="🔙 Главное меню", callback_data="back_to_main")])
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
    
    # Отправляем ответ пользователю
    await message.answer(
        response,
        reply_markup=keyboard
    )
    
    logger.info(f"handle_default_ai_message: ответ отправлен пользователю {username}")


@dp.message(DecisionStates.waiting_ai_assistant)
async def handle_ai_assistant_message(message: types.Message, state: FSMContext):
    """Обработка сообщений в режиме AI помощника - активный режим, все сообщения обрабатываются AI."""
    chat_id = message.chat.id
    user_message = message.text or ""
    username = message.from_user.username or "Unknown"
    
    logger.info(f"handle_ai_assistant_message: получено сообщение в режиме AI помощника от {username} (ID: {chat_id}): {user_message}")
    
    # Проверка команды отмены или возврата
    if is_cancel_command(user_message) or user_message.strip().lower() in ["меню", "главное меню"]:
        await state.clear()
        await message.answer(
            "Возвращаемся в главное меню.",
            reply_markup=get_start_keyboard()
        )
        logger.info(f"handle_ai_assistant_message: возврат в главное меню для chat_id={chat_id}")
        return
    
    if not openai_client:
        await message.answer("Извините, AI помощник недоступен. Проверьте настройку GIGACHAT_API_KEY в config.py")
        return
    
    # Отправляем индикатор "печатает..."
    await message.bot.send_chat_action(chat_id=chat_id, action="typing")
    
    # Получаем ответ от ChatGPT с доступом к спискам пользователя
    response = get_chatgpt_response(user_message, chat_id=chat_id)
    
    # Определяем релевантные кнопки на основе запроса
    suggested_buttons = get_suggested_buttons_for_query(user_message, chat_id)
    
    # Формируем клавиатуру
    keyboard_buttons = []
    if suggested_buttons:
        for btn_text, callback_data in suggested_buttons:
            keyboard_buttons.append([InlineKeyboardButton(text=btn_text, callback_data=callback_data)])
    
    # Добавляем кнопку возврата в главное меню
    keyboard_buttons.append([InlineKeyboardButton(text="🔙 Главное меню", callback_data="back_to_main")])
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
    
    # Отправляем ответ пользователю
    await message.answer(
        response,
        reply_markup=keyboard
    )
    
    logger.info(f"handle_ai_assistant_message: ответ отправлен пользователю {username}")


@dp.message(F.text & ~F.text.startswith('/'))
async def handle_greeting_or_task(message: types.Message, state: FSMContext):
    """Обработка приветствий и описания задач."""
    text = message.text or ""
    chat_id = message.chat.id
    current_state = await state.get_state()
    
    logger.debug(f"handle_greeting_or_task: получено сообщение '{text}' от chat_id={chat_id}, состояние: {current_state}")
    
    # ВАЖНО: Если пользователь находится в каком-то режиме (состояние установлено),
    # то сообщения обрабатываются этим режимом, а не отправляются в AI помощника
    # Если состояние None (главное меню), то все сообщения идут в AI помощника
    
    # Список всех активных состояний режимов
    # Если пользователь находится в одном из этих состояний, все сообщения обрабатываются этим режимом
    active_states = [
        DecisionStates.waiting_task.state,  # Ожидание описания задачи
        DecisionStates.waiting_source.state,
        DecisionStates.waiting_consequences.state,
        DecisionStates.waiting_goals.state,
        DecisionStates.waiting_energy.state,
        DecisionStates.waiting_time.state,
        DecisionStates.waiting_feeling.state,
        DecisionStates.waiting_rest_type.state,
        DecisionStates.waiting_rest_result.state,
        DecisionStates.waiting_ai_assistant.state,  # Режим AI помощника
        DecisionStates.waiting_chaos.state,  # Режим "Место хаоса"
        DecisionStates.reviewing_chaos_items.state,  # Разбор элементов хаоса
        DecisionStates.editing_chaos_item.state,  # Редактирование элемента хаоса
        DecisionStates.editing_chaos_suggestion.state,  # Редактирование предложения ИИ
        DecisionStates.selecting_list_for_chaos.state,  # Выбор списка
        DecisionStates.entering_calendar_time.state,  # Ввод времени календаря
    ]
    
    if current_state:
        # Если пользователь находится в режиме - пропускаем, режим обработает
        if current_state in active_states:
            logger.debug(f"handle_greeting_or_task: ПРОПУСКАЕМ - пользователь в режиме: {current_state}, chat_id={chat_id}")
            return  # Пропускаем, хэндлеры состояний обработают
    
    # Если состояние None (пользователь в главном меню), то все сообщения идут в AI помощника
    # Проверяем, является ли это приветствием
    if is_greeting(text):
        logger.info(f"handle_greeting_or_task: обрабатываем приветствие от chat_id={chat_id}")
        
        # Получаем текущую модель пользователя
        current_model = user_settings.get(chat_id, {}).get("ai_model", "gigachat")
        model_greeting = {
            "gpt": "Я GPT, твой AI помощник.",
            "gigachat": "Я GigaChat, твой AI помощник.",
            "yandex_gpt": "Я Yandex GPT, твой AI помощник."
        }
        ai_greeting = model_greeting.get(current_model, "Я GigaChat, твой AI помощник.")
        
        greeting_text = (
            f"Привет! {ai_greeting}\n\n"
            "Ты можешь задавать мне вопросы, просить показать списки, разобрать задачу или просто общаться.\n\n"
            "Также доступны специальные режимы через меню ниже."
        )
        await message.answer(greeting_text, reply_markup=get_start_keyboard())
        return
    
    # По умолчанию - отправляем в ИИ (пользователь в главном меню, состояние None)
    # Это означает, что пользователь по умолчанию общается с ИИ
    logger.info(f"handle_greeting_or_task: обрабатываем как сообщение для ИИ (главное меню) '{text}' для chat_id={chat_id}")
    await handle_default_ai_message(message, state)


@dp.message(Command("cancel"))
async def cmd_cancel(message: types.Message, state: FSMContext):
    """Обработка команды /cancel - отмена текущего опроса."""
    current_state = await state.get_state()
    
    if current_state:
        await cancel_survey(message, state)
    else:
        await message.answer("Нет активного опроса для отмены.")


@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    """Обработка команды /help."""
    help_text = (
        "Я помогаю принимать решения о задачах.\n\n"
        "Команды:\n"
        "/start - начать работу с ботом\n"
        "/cancel - отменить текущий опрос\n"
        "/help - показать эту справку\n"
    )
    
    # Добавляем команды Todoist, если интеграция включена
    if todoist and todoist.is_enabled:
        help_text += (
            "\n📋 Команды Todoist:\n"
            "/todoist_projects - Показать список проектов\n"
            "/todoist_tasks [project_name] - Показать задачи в проекте\n"
            "/todoist_test - Проверить подключение к Todoist\n"
        )
    
    help_text += (
        "\nПросто отправь /start, опиши задачу и ответь на вопросы!\n"
        "Во время опроса можно написать 'Отмена' или 'Закончить сеанс' для выхода."
    )
    await message.answer(help_text)


# ============================================================================
# КОМАНДЫ TODOIST API (опциональные)
# ============================================================================

@dp.message(Command("todoist_test"))
async def cmd_todoist_test(message: types.Message):
    """Проверка подключения к Todoist API."""
    if not todoist or not todoist.is_enabled:
        await message.answer(
            "❌ Todoist интеграция отключена.\n\n"
            "Чтобы включить:\n"
            "1. Получите API токен на https://todoist.com/app/settings/integrations\n"
            "2. Добавьте его в config.py\n"
            "3. Перезапустите бота"
        )
        return
    
    try:
        # Проверяем получение проектов
        projects = todoist.get_projects()
        if projects:
            await message.answer(
                f"✅ Todoist подключен успешно!\n\n"
                f"Найдено проектов: {len(projects)}\n"
                f"Список проектов: /todoist_projects"
            )
        else:
            await message.answer(
                "⚠️ Подключение к Todoist работает, но проекты не найдены.\n"
                "Возможно, у вас нет проектов в Todoist."
            )
    except Exception as e:
        logger.error(f"Ошибка при проверке Todoist: {e}")
        await message.answer(
            f"❌ Ошибка подключения к Todoist:\n{str(e)}\n\n"
            "Проверьте токен в config.py"
        )


@dp.message(Command("todoist_projects"))
async def cmd_todoist_projects(message: types.Message):
    """Показывает список всех проектов в Todoist."""
    if not todoist or not todoist.is_enabled:
        await message.answer("❌ Todoist интеграция отключена.")
        return
    
    try:
        projects = todoist.get_projects()
        if not projects:
            await message.answer("📋 У вас нет проектов в Todoist.")
            return
        
        projects_list = []
        for i, project in enumerate(projects, 1):
            project_name = project.get("name", "Без названия")
            project_id = project.get("id", "N/A")
            projects_list.append(f"{i}. {project_name} (ID: {project_id})")
        
        projects_text = "\n".join(projects_list)
        await message.answer(
            f"📋 Ваши проекты в Todoist ({len(projects)}):\n\n{projects_text}\n\n"
            f"Используйте /todoist_tasks <название_проекта> чтобы увидеть задачи"
        )
    except Exception as e:
        logger.error(f"Ошибка при получении проектов: {e}")
        await message.answer(f"❌ Ошибка при получении проектов: {str(e)}")


@dp.callback_query(F.data == "todoist_menu")
async def handle_todoist_menu(callback: types.CallbackQuery):
    """Обработка открытия меню управления Todoist."""
    if not todoist or not todoist.is_enabled:
        await callback.answer("❌ Todoist интеграция отключена", show_alert=True)
        await callback.message.answer(
            "❌ Todoist интеграция отключена.\n\n"
            "Чтобы включить:\n"
            "1. Получите API токен на https://todoist.com/app/settings/integrations\n"
            "2. Добавьте его в config.py\n"
            "3. Перезапустите бота"
        )
        return
    
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📋 Мои проекты", callback_data="todoist_projects_btn")],
            [InlineKeyboardButton(text="✅ Мои задачи", callback_data="todoist_tasks_btn")],
            [InlineKeyboardButton(text="🔍 Проверить подключение", callback_data="todoist_test_btn")],
            [InlineKeyboardButton(text="◀️ Назад", callback_data="settings_menu")]
        ]
    )
    
    await callback.message.edit_text(
        "📋 Управление Todoist\n\n"
        "Выберите действие:",
        reply_markup=keyboard
    )
    await callback.answer()


@dp.callback_query(F.data == "settings_menu")
async def handle_settings_menu(callback: types.CallbackQuery):
    """Обработка открытия меню настроек."""
    await callback.message.edit_text(
        "⚙️ Настройки\n\n"
        "Выберите категорию:",
        reply_markup=get_settings_keyboard()
    )
    await callback.answer()


@dp.callback_query(F.data == "ai_management_menu")
async def handle_ai_management_menu(callback: types.CallbackQuery):
    """Обработка открытия меню управления AI помощником."""
    chat_id = callback.message.chat.id
    
    # Получаем текущую модель пользователя
    current_model = user_settings.get(chat_id, {}).get("ai_model", "gigachat")
    
    model_names = {
        "gigachat": "GigaChat",
        "gpt": "GPT",
        "yandex_gpt": "Yandex GPT"
    }
    current_model_name = model_names.get(current_model, "GigaChat")
    
    await callback.message.edit_text(
        f"🤖 Управление AI помощником\n\n"
        f"Текущая модель: **{current_model_name}**\n\n"
        f"Выберите модель для использования:",
        parse_mode="Markdown",
        reply_markup=get_ai_management_keyboard(chat_id)
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("ai_model:"))
async def handle_ai_model_switch(callback: types.CallbackQuery):
    """Обработка переключения AI модели."""
    chat_id = callback.message.chat.id
    
    # Парсим выбранную модель
    model = callback.data.split(":")[1]
    
    # Сохраняем настройку пользователя
    if chat_id not in user_settings:
        user_settings[chat_id] = {}
    user_settings[chat_id]["ai_model"] = model
    
    model_names = {
        "gigachat": "GigaChat",
        "gpt": "GPT",
        "yandex_gpt": "Yandex GPT"
    }
    model_name = model_names.get(model, "GigaChat")
    
    await callback.answer(f"✅ Модель изменена на {model_name}", show_alert=True)
    
    # Обновляем меню
    await callback.message.edit_text(
        f"🤖 Управление AI помощником\n\n"
        f"Текущая модель: **{model_name}**\n\n"
        f"Выберите модель для использования:",
        parse_mode="Markdown",
        reply_markup=get_ai_management_keyboard(chat_id)
    )




@dp.callback_query(F.data == "show_lists_menu")
async def handle_show_lists_menu(callback: types.CallbackQuery, state: FSMContext):
    """Показывает меню со списками пользователя."""
    chat_id = callback.message.chat.id
    
    try:
        # Получаем списки пользователя из БД
        user_lists = db_manager.get_user_lists_with_code(chat_id)
        
        if not user_lists:
            await callback.answer("У тебя пока нет списков с записями", show_alert=True)
            return
        
        # Формируем кнопки для каждого списка
        buttons = []
        for list_code, items in user_lists.items():
            list_type = DiaryListType.get_by_code(list_code)
            if list_type and items:
                buttons.append([InlineKeyboardButton(
                    text=f"📋 {list_type.display_name} ({len(items)})",
                    callback_data=f"show_list:{list_code}"
                )])
        
        buttons.append([InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_main")])
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
        
        await callback.message.edit_text(
            "📚 Твои списки:\n\nВыбери список для просмотра:",
            reply_markup=keyboard
        )
        await callback.answer()
    except Exception as e:
        logger.error(f"Ошибка при показе списков: {e}")
        await callback.answer("Произошла ошибка", show_alert=True)


@dp.callback_query(F.data.startswith("show_list:"))
async def handle_show_list(callback: types.CallbackQuery, state: FSMContext):
    """Обработка просмотра списка дневника."""
    chat_id = callback.message.chat.id
    
    # Парсим callback_data: show_list:list_code
    parts = callback.data.split(":")
    if len(parts) < 2:
        await callback.answer("❌ Ошибка: неверный формат")
        return
    
    list_code = parts[1]
    list_type = DiaryListType.get_by_code(list_code)
    
    if not list_type:
        await callback.answer("❌ Список не найден")
        return
    
    try:
        # Получаем пункты из БД
        items = db_manager.get_items(chat_id, list_code)
        
        if not items:
            await callback.answer(f"📋 Список «{list_type.display_name}» пуст", show_alert=True)
            return
        
        # Формируем текст сообщения
        list_text = f"📋 **{list_type.display_name}**\n\n"
        for i, item in enumerate(items, 1):
            item_text = item.get("text", "")
            # Ограничиваем длину каждого пункта
            if len(item_text) > 100:
                item_text = item_text[:100] + "..."
            list_text += f"{i}. {item_text}\n"
        
        # Ограничиваем общую длину сообщения (Telegram лимит ~4096 символов)
        if len(list_text) > 4000:
            list_text = list_text[:4000] + "\n\n... (список обрезан)"
        
        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="🔙 Назад к спискам", callback_data="show_lists_menu")]]
        )
        
        await callback.message.edit_text(list_text, parse_mode="Markdown", reply_markup=keyboard)
        await callback.answer()
    except Exception as e:
        logger.error(f"Ошибка при показе списка: {e}")
        await callback.answer("Произошла ошибка", show_alert=True)


@dp.callback_query(F.data == "back_to_main")
async def handle_back_to_main(callback: types.CallbackQuery, state: FSMContext):
    """Возврат в главное меню."""
    await state.clear()
    chat_id = callback.message.chat.id
    
    # Получаем текущую модель пользователя
    current_model = user_settings.get(chat_id, {}).get("ai_model", "gigachat")
    
    # Уникальные приветственные сообщения для каждой модели
    model_greetings = {
        "gpt": (
            "Привет! 👋\n\n"
            "Я **GPT** — твой умный AI помощник от OpenAI! 🚀\n\n"
            "Я специализируюсь на обработке текста, анализе задач и общении. "
            "Могу помочь с разбором задач, работой со списками и просто поболтать.\n\n"
        ),
        "gigachat": (
            "Привет! 👋\n\n"
            "Я **GigaChat** — твой российский AI помощник от Сбера! 🇷🇺\n\n"
            "Я отлично понимаю контекст, работаю с русским языком и помогаю в решении задач. "
            "Готов помочь с разбором задач, списками и общением.\n\n"
        ),
        "yandex_gpt": (
            "Привет! 👋\n\n"
            "Я **Yandex GPT** — твой AI помощник от Яндекса! 🎯\n\n"
            "Я понимаю контекст разговора и помогаю структурировать информацию. "
            "Могу помочь с задачами, списками и общением на русском языке.\n\n"
        )
    }
    ai_greeting = model_greetings.get(current_model, model_greetings["gigachat"])
    
    welcome_text = (
        f"{ai_greeting}"
        f"**Режимы работы:**\n"
        f"• Выбери режим из меню - активируется режим, все сообщения будут обрабатываться им\n"
        f"• Если не выбрал режим - пишешь мне напрямую (AI помощник)\n\n"
        f"Доступные режимы:\n"
        f"• Разбор задачи - структурированный опрос для принятия решений\n"
        f"• Место хаоса - быстрые записи мыслей и идей\n"
        f"• Привести дела в порядок - разбор накопленных записей\n\n"
        f"Напиши мне что-нибудь или выбери режим из меню ниже."
    )
    await callback.message.edit_text(welcome_text, reply_markup=get_start_keyboard(), parse_mode="Markdown")
    await callback.answer()


@dp.callback_query(F.data == "todoist_projects_btn")
async def handle_todoist_projects_btn(callback: types.CallbackQuery):
    """Обработка кнопки просмотра проектов Todoist."""
    if not todoist or not todoist.is_enabled:
        await callback.answer("❌ Todoist интеграция отключена", show_alert=True)
        return
    
    try:
        projects = todoist.get_projects()
        if not projects:
            await callback.message.edit_text(
                "📋 У вас нет проектов в Todoist.",
                reply_markup=InlineKeyboardMarkup(
                    inline_keyboard=[[InlineKeyboardButton(text="◀️ Назад", callback_data="todoist_menu")]]
                )
            )
            await callback.answer()
            return
        
        projects_list = []
        for i, project in enumerate(projects, 1):
            project_name = project.get("name", "Без названия")
            projects_list.append(f"{i}. {project_name}")
        
        projects_text = "\n".join(projects_list)
        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="◀️ Назад", callback_data="todoist_menu")]
            ]
        )
        
        await callback.message.edit_text(
            f"📋 Ваши проекты в Todoist ({len(projects)}):\n\n{projects_text}",
            reply_markup=keyboard
        )
        await callback.answer()
    except Exception as e:
        logger.error(f"Ошибка при получении проектов: {e}")
        await callback.answer(f"❌ Ошибка: {str(e)}", show_alert=True)


@dp.callback_query(F.data == "todoist_tasks_btn")
async def handle_todoist_tasks_btn(callback: types.CallbackQuery):
    """Обработка кнопки просмотра задач Todoist."""
    if not todoist or not todoist.is_enabled:
        await callback.answer("❌ Todoist интеграция отключена", show_alert=True)
        return
    
    try:
        tasks = todoist.get_tasks()
        if not tasks:
            await callback.message.edit_text(
                "📋 У вас нет задач в Todoist.",
                reply_markup=InlineKeyboardMarkup(
                    inline_keyboard=[[InlineKeyboardButton(text="◀️ Назад", callback_data="todoist_menu")]]
                )
            )
            await callback.answer()
            return
        
        # Фильтруем незавершенные задачи
        active_tasks = [t for t in tasks if not t.get("completed", False)]
        
        if not active_tasks:
            await callback.message.edit_text(
                "✅ Все задачи в Todoist завершены!",
                reply_markup=InlineKeyboardMarkup(
                    inline_keyboard=[[InlineKeyboardButton(text="◀️ Назад", callback_data="todoist_menu")]]
                )
            )
            await callback.answer()
            return
        
        tasks_list = []
        for i, task in enumerate(active_tasks[:10], 1):  # Ограничиваем 10 задачами
            task_content = task.get("content", "Без названия")
            priority = task.get("priority", 1)
            priority_emoji = {1: "🟢", 2: "🟡", 3: "🟠", 4: "🔴"}.get(priority, "⚪")
            tasks_list.append(f"{i}. {priority_emoji} {task_content}")
        
        tasks_text = "\n".join(tasks_list)
        more_text = f"\n\n... и еще {len(active_tasks) - 10} задач" if len(active_tasks) > 10 else ""
        
        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="◀️ Назад", callback_data="todoist_menu")]
            ]
        )
        
        await callback.message.edit_text(
            f"📋 Ваши задачи в Todoist ({len(active_tasks)} активных):\n\n{tasks_text}{more_text}",
            reply_markup=keyboard
        )
        await callback.answer()
    except Exception as e:
        logger.error(f"Ошибка при получении задач: {e}")
        await callback.answer(f"❌ Ошибка: {str(e)}", show_alert=True)


@dp.callback_query(F.data == "todoist_test_btn")
async def handle_todoist_test_btn(callback: types.CallbackQuery):
    """Обработка кнопки проверки подключения Todoist."""
    if not todoist or not todoist.is_enabled:
        await callback.answer("❌ Todoist интеграция отключена", show_alert=True)
        return
    
    try:
        projects = todoist.get_projects()
        if projects:
            status_text = (
                f"✅ Todoist подключен успешно!\n\n"
                f"📋 Найдено проектов: {len(projects)}\n"
                f"✅ Интеграция работает корректно"
            )
        else:
            status_text = (
                "⚠️ Подключение к Todoist работает, но проекты не найдены.\n"
                "Возможно, у вас нет проектов в Todoist."
            )
        
        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="◀️ Назад", callback_data="todoist_menu")]
            ]
        )
        
        await callback.message.edit_text(status_text, reply_markup=keyboard)
        await callback.answer("✅ Подключение проверено")
    except Exception as e:
        logger.error(f"Ошибка при проверке Todoist: {e}")
        await callback.answer(f"❌ Ошибка: {str(e)}", show_alert=True)


@dp.message(Command("todoist_tasks"))
async def cmd_todoist_tasks(message: types.Message):
    """Показывает задачи в проекте или все задачи."""
    if not todoist or not todoist.is_enabled:
        await message.answer("❌ Todoist интеграция отключена.")
        return
    
    try:
        # Получаем аргументы команды
        command_args = message.text.split(maxsplit=1)
        project_name = command_args[1] if len(command_args) > 1 else None
        
        if project_name:
            # Ищем проект по имени
            project = todoist.get_project_by_name(project_name)
            if not project:
                await message.answer(
                    f"❌ Проект «{project_name}» не найден.\n\n"
                    f"Используйте /todoist_projects чтобы увидеть список проектов"
                )
                return
            
            project_id = project.get("id")
            tasks = todoist.get_tasks(project_id=project_id)
            project_display = project.get("name", project_name)
        else:
            # Получаем все задачи
            tasks = todoist.get_tasks()
            project_display = "Все проекты"
        
        if not tasks:
            await message.answer(
                f"📋 Нет задач в проекте «{project_display}»."
            )
            return
        
        # Фильтруем незавершенные задачи
        active_tasks = [t for t in tasks if not t.get("completed", False)]
        
        if not active_tasks:
            await message.answer(
                f"✅ Все задачи в проекте «{project_display}» завершены!"
            )
            return
        
        tasks_list = []
        for i, task in enumerate(active_tasks[:10], 1):  # Ограничиваем 10 задачами
            task_content = task.get("content", "Без названия")
            priority = task.get("priority", 1)
            priority_emoji = {1: "🟢", 2: "🟡", 3: "🟠", 4: "🔴"}.get(priority, "⚪")
            tasks_list.append(f"{i}. {priority_emoji} {task_content}")
        
        tasks_text = "\n".join(tasks_list)
        more_text = f"\n\n... и еще {len(active_tasks) - 10} задач" if len(active_tasks) > 10 else ""
        
        await message.answer(
            f"📋 Задачи в «{project_display}» ({len(active_tasks)} активных):\n\n{tasks_text}{more_text}"
        )
    except Exception as e:
        logger.error(f"Ошибка при получении задач: {e}")
        await message.answer(f"❌ Ошибка при получении задач: {str(e)}")


async def main():
    """Главная функция для запуска бота."""
    logger.info("=" * 50)
    logger.info("Бот запущен и готов к работе")
    logger.info("=" * 50)
    try:
        await dp.start_polling(bot)
    except Exception as e:
        logger.error(f"Ошибка при запуске бота: {e}", exc_info=True)
        raise
    finally:
        logger.info("Бот остановлен")


if __name__ == "__main__":
    asyncio.run(main())
