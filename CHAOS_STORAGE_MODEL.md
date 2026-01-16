# Модель хранения данных для "Место хаоса"

## Структура данных

### В памяти (текущая реализация)
Используется словарь `user_chaos_items` в памяти Python:

```python
user_chaos_items = {
    chat_id: [
        {
            "id": "unique_id",           # Уникальный ID записи
            "text": "текст записи",      # Текст от пользователя
            "timestamp": datetime,        # Дата и время создания
            "status": "unprocessed",      # Статус (unprocessed/processed/archived)
            "user_id": user_id,          # ID пользователя Telegram
        },
        ...
    ]
}
```

### Структура записи (item)
- **id**: Уникальный идентификатор записи (можно использовать UUID или timestamp+random)
- **text**: Текст, отправленный пользователем
- **timestamp**: Дата и время создания (datetime объект)
- **status**: Статус записи:
  - `unprocessed` - необработанная (по умолчанию)
  - `processed` - обработанная
  - `archived` - архивированная
- **user_id**: ID пользователя Telegram (для связи с пользователем)

### Преимущества текущей реализации
- Простота (не требует БД)
- Быстрая работа
- Достаточно для MVP

### Недостатки
- Данные теряются при перезапуске бота
- Не масштабируется для большого количества пользователей
- Нет истории

## Возможные улучшения в будущем

### Вариант 1: SQLite база данных
```sql
CREATE TABLE chaos_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    chat_id INTEGER NOT NULL,
    text TEXT NOT NULL,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    status TEXT DEFAULT 'unprocessed',
    todoist_task_id TEXT,  -- Если связана с Todoist
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_user_status ON chaos_items(user_id, status);
CREATE INDEX idx_timestamp ON chaos_items(timestamp);
```

### Вариант 2: JSON файл
```json
{
  "users": {
    "123456789": [
      {
        "id": "uuid",
        "text": "...",
        "timestamp": "2024-01-12T10:00:00",
        "status": "unprocessed"
      }
    ]
  }
}
```

### Вариант 3: Интеграция с Todoist
- Использовать Todoist API для создания задач в отдельном проекте "Хаос" или "Inbox"
- Связывать через `todoist_task_id` в структуре данных

## Текущая реализация

Используется простой словарь в памяти для хранения элементов хаоса. Каждый элемент имеет структуру с полями: id, text, timestamp, status, user_id.
