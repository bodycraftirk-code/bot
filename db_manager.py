"""
Модуль для работы с базой данных SQLite3 для хранения списков и пунктов.
"""

import sqlite3
import logging
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional
from contextlib import contextmanager

logger = logging.getLogger(__name__)

class DatabaseManager:
    """Менеджер для работы с базой данных списков."""
    
    def __init__(self, db_path: str = "bot_lists.db"):
        """
        Инициализация менеджера БД.
        
        Args:
            db_path: Путь к файлу базы данных
        """
        self.db_path = db_path
        self._init_database()
    
    def _get_connection(self):
        """Получить соединение с БД."""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row  # Для доступа к колонкам по имени
        return conn
    
    @contextmanager
    def _get_cursor(self):
        """Контекстный менеджер для работы с курсором."""
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            yield cursor
            conn.commit()
        except Exception as e:
            conn.rollback()
            logger.error(f"Ошибка при работе с БД: {e}")
            raise
        finally:
            conn.close()
    
    def _init_database(self):
        """Инициализация структуры базы данных."""
        with self._get_cursor() as cursor:
            # Таблица для пунктов списков
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS list_items (
                    id TEXT PRIMARY KEY,
                    chat_id INTEGER NOT NULL,
                    list_code TEXT NOT NULL,
                    text TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(chat_id, list_code, text)
                )
            """)
            
            # Индексы для быстрого поиска
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_chat_list 
                ON list_items(chat_id, list_code)
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_chat_id 
                ON list_items(chat_id)
            """)
            
            logger.info("База данных инициализирована")
    
    def add_item(self, chat_id: int, list_code: str, text: str, item_id: Optional[str] = None) -> str:
        """
        Добавить пункт в список.
        
        Args:
            chat_id: ID чата пользователя
            list_code: Код списка (например, "what_to_watch")
            text: Текст пункта
            item_id: ID пункта (если не указан, будет сгенерирован)
            
        Returns:
            ID созданного пункта
        """
        import uuid
        if item_id is None:
            item_id = str(uuid.uuid4())
        
        timestamp = datetime.now().isoformat()
        
        with self._get_cursor() as cursor:
            try:
                cursor.execute("""
                    INSERT INTO list_items (id, chat_id, list_code, text, timestamp)
                    VALUES (?, ?, ?, ?, ?)
                """, (item_id, chat_id, list_code, text, timestamp))
                logger.info(f"Добавлен пункт в список '{list_code}' для chat_id={chat_id}")
                return item_id
            except sqlite3.IntegrityError:
                logger.warning(f"Пункт уже существует: chat_id={chat_id}, list_code={list_code}, text={text[:50]}")
                # Возвращаем существующий ID
                cursor.execute("""
                    SELECT id FROM list_items 
                    WHERE chat_id = ? AND list_code = ? AND text = ?
                """, (chat_id, list_code, text))
                row = cursor.fetchone()
                return row["id"] if row else item_id
    
    def get_items(self, chat_id: int, list_code: Optional[str] = None) -> List[Dict]:
        """
        Получить пункты списка(ов).
        
        Args:
            chat_id: ID чата пользователя
            list_code: Код списка (если None, вернет все списки пользователя)
            
        Returns:
            Список словарей с пунктами
        """
        with self._get_cursor() as cursor:
            if list_code:
                cursor.execute("""
                    SELECT id, list_code, text, timestamp
                    FROM list_items
                    WHERE chat_id = ? AND list_code = ?
                    ORDER BY timestamp DESC
                """, (chat_id, list_code))
            else:
                cursor.execute("""
                    SELECT id, list_code, text, timestamp
                    FROM list_items
                    WHERE chat_id = ?
                    ORDER BY list_code, timestamp DESC
                """, (chat_id,))
            
            rows = cursor.fetchall()
            items = []
            for row in rows:
                items.append({
                    "id": row["id"],
                    "text": row["text"],
                    "timestamp": datetime.fromisoformat(row["timestamp"])
                })
            return items
    
    def get_user_lists_with_code(self, chat_id: int) -> Dict[str, List[Dict]]:
        """
        Получить все списки пользователя с сохранением кода списка.
        
        Args:
            chat_id: ID чата пользователя
            
        Returns:
            Словарь {list_code: [список_пунктов]}
        """
        with self._get_cursor() as cursor:
            cursor.execute("""
                SELECT id, list_code, text, timestamp
                FROM list_items
                WHERE chat_id = ?
                ORDER BY list_code, timestamp DESC
            """, (chat_id,))
            
            rows = cursor.fetchall()
            result = {}
            for row in rows:
                list_code = row["list_code"]
                if list_code not in result:
                    result[list_code] = []
                result[list_code].append({
                    "id": row["id"],
                    "text": row["text"],
                    "timestamp": datetime.fromisoformat(row["timestamp"])
                })
            return result
    
    def delete_item(self, chat_id: int, item_id: str) -> bool:
        """
        Удалить пункт из списка.
        
        Args:
            chat_id: ID чата пользователя
            item_id: ID пункта
            
        Returns:
            True если пункт удален, False если не найден
        """
        with self._get_cursor() as cursor:
            cursor.execute("""
                DELETE FROM list_items
                WHERE id = ? AND chat_id = ?
            """, (item_id, chat_id))
            deleted = cursor.rowcount > 0
            if deleted:
                logger.info(f"Удален пункт {item_id} для chat_id={chat_id}")
            return deleted
    
    def delete_list(self, chat_id: int, list_code: str) -> int:
        """
        Удалить весь список.
        
        Args:
            chat_id: ID чата пользователя
            list_code: Код списка
            
        Returns:
            Количество удаленных пунктов
        """
        with self._get_cursor() as cursor:
            cursor.execute("""
                DELETE FROM list_items
                WHERE chat_id = ? AND list_code = ?
            """, (chat_id, list_code))
            count = cursor.rowcount
            if count > 0:
                logger.info(f"Удален список '{list_code}' ({count} пунктов) для chat_id={chat_id}")
            return count
    
    def get_list_count(self, chat_id: int, list_code: str) -> int:
        """
        Получить количество пунктов в списке.
        
        Args:
            chat_id: ID чата пользователя
            list_code: Код списка
            
        Returns:
            Количество пунктов
        """
        with self._get_cursor() as cursor:
            cursor.execute("""
                SELECT COUNT(*) as count
                FROM list_items
                WHERE chat_id = ? AND list_code = ?
            """, (chat_id, list_code))
            row = cursor.fetchone()
            return row["count"] if row else 0
    
    def has_lists(self, chat_id: int) -> bool:
        """
        Проверить, есть ли у пользователя списки с данными.
        
        Args:
            chat_id: ID чата пользователя
            
        Returns:
            True если есть хотя бы один список с пунктами
        """
        with self._get_cursor() as cursor:
            cursor.execute("""
                SELECT COUNT(*) as count
                FROM list_items
                WHERE chat_id = ?
            """, (chat_id,))
            row = cursor.fetchone()
            return (row["count"] if row else 0) > 0
