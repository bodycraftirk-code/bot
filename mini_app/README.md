# Telegram Mini App для работы со списками

## Описание

Telegram Mini App для управления списками дневника с использованием локального хранилища Telegram (CloudStorage/DeviceStorage).

## Структура

```
mini_app/
├── index.html          # Главная страница
├── css/
│   └── style.css      # Стили
├── js/
│   ├── storage.js     # Модуль работы с CloudStorage
│   ├── lists.js       # Логика работы со списками
│   └── app.js         # Главный файл приложения
└── README.md          # Этот файл
```

## Функциональность

### Хранилище данных
- Использует `Telegram.WebApp.cloudStorage` или `deviceStorage`
- Ключи:
  - `"lists"` → массив всех списков `List[]`
  - `"list:<listId>:items"` → элементы списка `ListItem[]`
  - `"settings"` → настройки пользователя

### Основные функции
- ✅ Просмотр всех списков
- ✅ Просмотр элементов списка
- ✅ Добавление элементов (с лимитом 100 пунктов)
- ✅ Удаление элементов
- ✅ Переключение статуса done/undone
- ✅ Инициализация стандартных списков при первом запуске

### Лимиты
- Максимум 100 элементов в списке
- При попытке добавить 101-й элемент → ошибка "list_full"

## Запуск

1. Разместите файлы на веб-сервере (HTTPS обязателен для Telegram Mini Apps)
2. Настройте бота для открытия Mini App через `WebAppInfo`
3. Откройте Mini App через бота

## Интеграция с ботом

Бот должен открывать Mini App через кнопку:

```python
from aiogram.types import WebAppInfo

keyboard = InlineKeyboardMarkup(
    inline_keyboard=[[
        InlineKeyboardButton(
            text="📚 Открыть списки",
            web_app=WebAppInfo(url="https://your-domain.com/mini_app/")
        )
    ]]
)
```

## Типы данных

```typescript
type List = {
  id: string;
  title: string;
  createdAt: string;
};

type ListItem = {
  id: string;
  text: string;
  done: boolean;
  createdAt: string;
};
```
