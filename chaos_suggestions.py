"""
Модуль для работы с предложениями ИИ для элементов хаоса.
"""

from dataclasses import dataclass
from typing import Optional, List, Dict, Any
from enum import Enum
from chaos_analyzer import ChaosItemAnalysis, ChaosItemType


class SuggestionType(Enum):
    """Типы предложений."""
    CREATE_TASK = "create_task"  # Создать задачу
    CREATE_PROJECT = "create_project"  # Создать проект
    CREATE_REMINDER = "create_reminder"  # Создать напоминание
    ADD_TO_LIST = "add_to_list"  # Добавить в список
    ADD_TO_CALENDAR = "add_to_calendar"  # Добавить в календарь
    SUGGEST_TIME = "suggest_time"  # Предложить время/срок
    SAVE_NOTE = "save_note"  # Сохранить как заметку
    CREATE_HABIT = "create_habit"  # Создать привычку


@dataclass
class AISuggestion:
    """Структурированное предложение ИИ."""
    type: SuggestionType
    text: str  # Текст предложения для отображения
    action_text: Optional[str] = None  # Текст действия (например, название задачи)
    params: Optional[Dict[str, Any]] = None  # Дополнительные параметры (проект, дата, список и т.д.)
    
    def to_dict(self) -> Dict[str, Any]:
        """Преобразует предложение в словарь."""
        return {
            "type": self.type.value,
            "text": self.text,
            "action_text": self.action_text,
            "params": self.params or {}
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AISuggestion':
        """Создаёт предложение из словаря."""
        return cls(
            type=SuggestionType(data.get("type", "save_note")),
            text=data.get("text", ""),
            action_text=data.get("action_text"),
            params=data.get("params", {})
        )


def generate_suggestions_from_analysis(analysis, original_text: str, list_code: Optional[str] = None) -> List[AISuggestion]:
    """
    Генерирует структурированные предложения на основе анализа.
    
    Args:
        analysis: Объект ChaosItemAnalysis
        original_text: Исходный текст элемента хаоса
        list_code: Код списка для заметок (опционально, определяется в bot.py перед вызовом)
        
    Returns:
        Список структурированных предложений
    """
    suggestions = []
    
    if not analysis:
        return suggestions
    
    # Основное предложение на основе типа элемента
    if analysis.item_type == ChaosItemType.TASK:
        # Задача - создаём задачу в Todoist
        suggestions.append(AISuggestion(
            type=SuggestionType.CREATE_TASK,
            text=f"Создать задачу в Todoist: «{original_text[:50]}{'...' if len(original_text) > 50 else ''}»",
            action_text=original_text
        ))
    elif analysis.item_type == ChaosItemType.CALENDAR_EVENT:
        # Событие календаря - добавляем в календарь
        suggestions.append(AISuggestion(
            type=SuggestionType.ADD_TO_CALENDAR,
            text=f"Добавить в календарь: «{original_text[:50]}{'...' if len(original_text) > 50 else ''}»",
            action_text=original_text,
            params={"time_context": analysis.time_context} if analysis.has_time_context else {}
        ))
    elif analysis.item_type == ChaosItemType.NOTE:
        # Заметка - добавляем в список (список определяется в bot.py)
        if not list_code:
            list_code = "thoughts_and_quotes"
        
        # Получаем название списка
        from lists import DiaryListType
        list_type = DiaryListType.get_by_code(list_code)
        list_name = list_type.display_name if list_type else "Мысли, идеи, цитаты"
        
        suggestions.append(AISuggestion(
            type=SuggestionType.ADD_TO_LIST,
            text=f"Добавить в список «{list_name}»: «{original_text[:50]}{'...' if len(original_text) > 50 else ''}»",
            action_text=original_text,
            params={"list_code": list_code}
        ))
    elif analysis.item_type == ChaosItemType.SMART_NOTE:
        # Умная заметка - сохраняем как заметку (не в список)
        suggestions.append(AISuggestion(
            type=SuggestionType.SAVE_NOTE,
            text=f"Сохранить как заметку: «{original_text[:50]}{'...' if len(original_text) > 50 else ''}»",
            action_text=original_text
        ))
    elif analysis.item_type == ChaosItemType.PROJECT:
        suggestions.append(AISuggestion(
            type=SuggestionType.CREATE_PROJECT,
            text=f"Создать проект в Todoist: «{original_text[:50]}{'...' if len(original_text) > 50 else ''}»",
            action_text=original_text
        ))
    elif analysis.item_type == ChaosItemType.REMINDER:
        suggestions.append(AISuggestion(
            type=SuggestionType.CREATE_REMINDER,
            text=f"Создать напоминание: «{original_text[:50]}{'...' if len(original_text) > 50 else ''}»",
            action_text=original_text
        ))
    elif analysis.item_type == ChaosItemType.HABIT:
        suggestions.append(AISuggestion(
            type=SuggestionType.CREATE_HABIT,
            text=f"Создать привычку: «{original_text[:50]}{'...' if len(original_text) > 50 else ''}»",
            action_text=original_text
        ))
    
    # Предложение времени, если есть контекст (только для задач, не для событий календаря)
    if analysis.has_time_context and analysis.time_context and analysis.item_type != ChaosItemType.CALENDAR_EVENT:
        suggestions.append(AISuggestion(
            type=SuggestionType.SUGGEST_TIME,
            text=f"Предложить время/срок: «{analysis.time_context}»",
            action_text=analysis.time_context
        ))
    
    return suggestions
