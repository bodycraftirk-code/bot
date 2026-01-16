"""
Модуль для AI-анализа элементов хаоса.
"""

import json
import re
import logging
from enum import Enum
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)


class ChaosItemType(Enum):
    """Типы элементов хаоса."""
    TASK = ("task", "Задача")
    NOTE = ("note", "Заметка")
    SMART_NOTE = ("smart_note", "Умная заметка (факт)")
    PROJECT = ("project", "Проект")
    HABIT = ("habit", "Привычка")
    REMINDER = ("reminder", "Напоминание")
    EMOTION_WORK = ("emotion_work", "Запрос на работу с эмоциями")
    CALENDAR_EVENT = ("calendar_event", "Событие календаря")

    def __init__(self, code: str, display_name: str):
        self.code = code
        self.display_name = display_name

    @classmethod
    def get_by_code(cls, code: str) -> Optional['ChaosItemType']:
        """Получить тип по коду."""
        for item_type in cls:
            if item_type.code == code:
                return item_type
        return None


class UrgencyLevel(Enum):
    """Уровни срочности."""
    HIGH = ("high", "Высокая")
    LOW = ("low", "Низкая")
    SOMEDAY = ("someday", "Когда-нибудь")
    UNKNOWN = ("unknown", "Неясно")

    def __init__(self, code: str, display_name: str):
        self.code = code
        self.display_name = display_name

    @classmethod
    def get_by_code(cls, code: str) -> Optional['UrgencyLevel']:
        """Получить уровень по коду."""
        for level in cls:
            if level.code == code:
                return level
        return None


class Repeatability(Enum):
    """Повторяемость."""
    ONCE = ("once", "Одноразово")
    REGULAR = ("regular", "Регулярно")
    UNKNOWN = ("unknown", "Неясно")

    def __init__(self, code: str, display_name: str):
        self.code = code
        self.display_name = display_name

    @classmethod
    def get_by_code(cls, code: str) -> Optional['Repeatability']:
        """Получить повторяемость по коду."""
        for rep in cls:
            if rep.code == code:
                return rep
        return None


class ChaosItemAnalysis:
    """Результат анализа элемента хаоса."""
    
    def __init__(self):
        self.item_type: Optional[ChaosItemType] = None
        self.urgency: Optional[UrgencyLevel] = None
        self.repeatability: Optional[Repeatability] = None
        self.has_time_context: bool = False
        self.time_context: Optional[str] = None  # Конкретная дата/период, если есть
        self.raw_response: Optional[str] = None  # Сырой ответ GPT для отладки
    
    def to_dict(self) -> Dict[str, Any]:
        """Преобразует анализ в словарь."""
        return {
            "item_type": self.item_type.code if self.item_type else None,
            "urgency": self.urgency.code if self.urgency else None,
            "repeatability": self.repeatability.code if self.repeatability else None,
            "has_time_context": self.has_time_context,
            "time_context": self.time_context
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ChaosItemAnalysis':
        """Создаёт анализ из словаря."""
        analysis = cls()
        if data.get("item_type"):
            analysis.item_type = ChaosItemType.get_by_code(data["item_type"])
        if data.get("urgency"):
            analysis.urgency = UrgencyLevel.get_by_code(data["urgency"])
        if data.get("repeatability"):
            analysis.repeatability = Repeatability.get_by_code(data["repeatability"])
        analysis.has_time_context = data.get("has_time_context", False)
        analysis.time_context = data.get("time_context")
        return analysis


def analyze_chaos_item_with_ai(text: str, openai_client, is_first_step: bool = False) -> Optional[ChaosItemAnalysis]:
    """
    Анализирует элемент хаоса с помощью AI.
    
    Args:
        text: Текст элемента хаоса
        openai_client: Клиент OpenAI
        
    Returns:
        ChaosItemAnalysis объект или None при ошибке
    """
    if not openai_client:
        logger.warning("analyze_chaos_item_with_ai: OpenAI клиент недоступен")
        return None
    
    # Формируем промпт
    first_step_note = ""
    if is_first_step:
        first_step_note = "\n\nВАЖНО: Это первый конкретный шаг, сформулированный пользователем. Прими новую формулировку как истину, не возвращайся к старому варианту. Пересобери предложения на основе нового текста."
    
    prompt = f"""Проанализируй следующую запись пользователя и определи её характеристики.{first_step_note}

Запись: "{text}"

Определи:
1. Тип записи (выбери один, будь точным):
   - task: Задача (конкретное действие, которое нужно выполнить: "помыть посуду", "купить хлеб", "написать письмо", "позвонить маме"). Это то, что требует действия и может быть выполнено. ВАЖНО: Если есть глагол действия (купить, позвонить, написать, сделать, отправить и т.д.) и это не просто желание/идея → это задача.
   - calendar_event: Событие календаря (встреча, событие с конкретной датой/временем: "встреча с коллегами завтра в 15:00", "день рождения мамы 20 февраля", "конференция 5 марта", "завтра в 10:00 совещание"). Обязательно должна быть указана или подразумевается конкретная дата/время. ВАЖНО: Если есть конкретная дата, время, день недели ("завтра", "20 февраля", "в понедельник", "в 15:00") → это событие календаря.
   - note: Заметка для списка (информация, идея, желание БЕЗ конкретного действия и БЕЗ даты/времени: "хочу посмотреть фильм 'Интерстеллар'", "интересная книга '1984'", "идея для проекта", "хочу купить новый телефон", "подарить маме цветы"). Это не задача и не событие, а информация, которую стоит сохранить в соответствующий список (фильмы, книги, идеи, желания, покупки и т.д.). ВАЖНО: Если это просто информация, желание, идея БЕЗ глагола действия и БЕЗ даты/времени → это заметка для списка.
   - smart_note: Умная заметка/факт (важная информация, которую стоит запомнить, но не относится к спискам: "учительницу зовут Анна Михайловна", "пароль от Wi-Fi: 12345678"). Это единичная запись, которую нельзя логично отнести ни к одному списку.
   - project: Проект (несколько связанных задач, большой объём работы: "организовать свадьбу", "переехать в новую квартиру")
   - habit: Привычка (что-то, что нужно делать регулярно: "каждый день делать зарядку", "читать перед сном")
   - reminder: Напоминание (напоминание о чём-то: "не забыть взять документы")
   - emotion_work: Запрос на работу с эмоциями (нужна работа с чувствами, переживаниями)

КРИТИЧЕСКИ ВАЖНО для различения:
- Если это действие с глаголом (купить, позвонить, написать, сделать, отправить, заплатить и т.д.) БЕЗ конкретной даты/времени → task (ЗАДАЧА)
- Если есть конкретная дата/время/день недели ("завтра", "20 февраля", "в понедельник", "в 15:00", "через неделю") → calendar_event (СОБЫТИЕ КАЛЕНДАРЯ)
- Если это информация, желание, идея БЕЗ глагола действия и БЕЗ даты/времени ("хочу посмотреть", "интересная книга", "идея подарка") → note (ЗАМЕТКА ДЛЯ СПИСКА)
- Если это единичный факт, который не относится к спискам → smart_note

ПРИМЕРЫ:
- "купить хлеб" → task (есть глагол "купить", нет даты)
- "завтра купить хлеб" → calendar_event (есть дата "завтра")
- "хочу посмотреть фильм 'Матрица'" → note (нет глагола действия, нет даты, это желание)
- "встреча завтра в 15:00" → calendar_event (есть дата и время)
- "интересная книга '1984'" → note (нет глагола действия, нет даты, это информация)
- "позвонить маме" → task (есть глагол "позвонить", нет даты)
- "позвонить маме в понедельник" → calendar_event (есть день недели)

2. Срочность:
   - high: Высокая (нужно сделать в ближайшее время)
   - low: Низкая (можно отложить)
   - someday: Когда-нибудь (не срочно, можно сделать когда будет время)
   - unknown: Неясно

3. Повторяемость:
   - once: Одноразово
   - regular: Регулярно (повторяется)
   - unknown: Неясно

4. Временной контекст:
   - Есть ли конкретная дата/период? (true/false)
   - Если есть, укажи дату/период в поле time_context

Ответь ТОЛЬКО в формате JSON, без дополнительных слов:
{{
  "item_type": "task",
  "urgency": "high",
  "repeatability": "once",
  "has_time_context": false,
  "time_context": null
}}"""
    
    try:
        response = openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "Ты помощник, который анализирует записи пользователя. Отвечай ТОЛЬКО в формате JSON, без дополнительных слов и объяснений. Всегда используй валидный JSON."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=300
        )
        
        response_text = response.choices[0].message.content.strip()
        logger.debug(f"analyze_chaos_item_with_ai: получен ответ от GPT: {response_text[:200]}...")
        
        # Парсим JSON
        try:
            data = json.loads(response_text)
        except json.JSONDecodeError as e:
            logger.error(f"analyze_chaos_item_with_ai: ошибка парсинга JSON: {e}, ответ: {response_text}")
            # Пытаемся извлечь JSON из текста
            json_match = re.search(r'\{[^{}]*\}', response_text, re.DOTALL)
            if json_match:
                try:
                    data = json.loads(json_match.group())
                except json.JSONDecodeError:
                    return _create_default_analysis(text)
            else:
                return _create_default_analysis(text)
        
        # Создаём объект анализа
        analysis = ChaosItemAnalysis()
        analysis.raw_response = response_text
        
        # Парсим тип
        item_type_code = data.get("item_type", "").lower()
        analysis.item_type = ChaosItemType.get_by_code(item_type_code)
        if not analysis.item_type:
            logger.warning(f"analyze_chaos_item_with_ai: невалидный тип '{item_type_code}', используем 'note'")
            analysis.item_type = ChaosItemType.NOTE
        
        # Парсим срочность
        urgency_code = data.get("urgency", "").lower()
        analysis.urgency = UrgencyLevel.get_by_code(urgency_code)
        if not analysis.urgency:
            analysis.urgency = UrgencyLevel.UNKNOWN
        
        # Парсим повторяемость
        repeatability_code = data.get("repeatability", "").lower()
        analysis.repeatability = Repeatability.get_by_code(repeatability_code)
        if not analysis.repeatability:
            analysis.repeatability = Repeatability.UNKNOWN
        
        # Парсим временной контекст
        analysis.has_time_context = bool(data.get("has_time_context", False))
        analysis.time_context = data.get("time_context")
        
        logger.info(f"analyze_chaos_item_with_ai: анализ завершён, тип: {analysis.item_type.code}, срочность: {analysis.urgency.code}")
        return analysis
        
    except Exception as e:
        logger.error(f"analyze_chaos_item_with_ai: ошибка при анализе: {e}", exc_info=True)
        return _create_default_analysis(text)


def _create_default_analysis(text: str) -> ChaosItemAnalysis:
    """Создаёт анализ по умолчанию при ошибке."""
    analysis = ChaosItemAnalysis()
    analysis.item_type = ChaosItemType.NOTE
    analysis.urgency = UrgencyLevel.UNKNOWN
    analysis.repeatability = Repeatability.UNKNOWN
    analysis.has_time_context = False
    logger.warning(f"_create_default_analysis: создан анализ по умолчанию для текста '{text[:50]}...'")
    return analysis
