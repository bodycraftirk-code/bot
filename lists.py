"""
Стандартные списки дневника для бота.
"""

from enum import Enum
from typing import Dict, Optional


class DiaryListType(Enum):
    """Типы стандартных списков дневника."""
    WHAT_TO_WATCH = ("what_to_watch", "Что посмотреть")
    WHAT_TO_READ = ("what_to_read", "Что почитать")
    WHAT_TO_LISTEN = ("what_to_listen", "Что послушать")
    WHERE_TO_GO = ("where_to_go", "Куда сходить")
    WISH_LIST = ("wish_list", "Список желаний")
    WANT_TO_BUY = ("want_to_buy", "Хочу купить")
    GIFT_IDEAS = ("gift_ideas", "Подарки (идеи)")
    LEARNING_AND_DEVELOPMENT = ("learning_and_development", "Идеи для обучения и развития")
    PLACES_AND_TRAVEL = ("places_and_travel", "Места и путешествия")
    THOUGHTS_AND_QUOTES = ("thoughts_and_quotes", "Мысли, идеи, цитаты")

    def __init__(self, code: str, display_name: str):
        self.code = code
        self.display_name = display_name

    @classmethod
    def get_by_code(cls, code: str) -> Optional['DiaryListType']:
        """Получить тип списка по коду."""
        for list_type in cls:
            if list_type.code == code:
                return list_type
        return None

    @classmethod
    def get_all_display_names(cls) -> Dict[str, str]:
        """Получить словарь всех списков: код -> название."""
        return {list_type.code: list_type.display_name for list_type in cls}

    @classmethod
    def get_all_codes(cls) -> list:
        """Получить список всех кодов."""
        return [list_type.code for list_type in cls]


# Словарь для быстрого доступа: код -> объект enum
DIARY_LISTS = {list_type.code: list_type for list_type in DiaryListType}
