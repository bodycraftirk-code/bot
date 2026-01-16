# 📚 Инструкция по использованию Todoist API в боте

## ⚠️ ВАЖНО: Получение правильного API токена

Вы добавили **iCal токен** (для календаря), но нужен **API токен** для работы с задачами.

### Как получить API токен:

1. **Зайдите на сайт Todoist:**
   - Откройте https://todoist.com
   - Войдите в свой аккаунт

2. **Перейдите в настройки:**
   - Нажмите на аватар в правом верхнем углу
   - Выберите **"Settings"** (Настройки)

3. **Найдите раздел интеграций:**
   - В левом меню выберите **"Integrations"** (Интеграции)
   - Прокрутите вниз до раздела **"Developer"** (Разработчик)

4. **Скопируйте API токен:**
   - Найдите поле **"API token"**
   - Нажмите **"Copy"** (Копировать)
   - Токен будет выглядеть примерно так: `1234567890abcdef1234567890abcdef12345678`
   - **НЕ** похож на URL с `ical`!

5. **Вставьте токен в `config.py`:**
   ```python
   TODOIST_API_TOKEN = "1234567890abcdef1234567890abcdef12345678"
   ```

---

## 🚀 Текущие функции Todoist API в боте

### 1. **Автоматическое создание задач**

Бот автоматически создает задачи в Todoist после анализа:

- ✅ **Для решений "keep"** (Оставить) - задача создается с высоким приоритетом
- 🔧 **Для решений "adjust"** (Изменить) - задача создается со средним приоритетом
- ❌ **Для решений "delete"** - задача НЕ создается
- 🧘 **Для решений "emotion_work"** - задача НЕ создается

**Как это работает:**
```
1. Пользователь разбирает задачу в боте
2. Бот анализирует задачу и выдает решение
3. Если решение "keep" или "adjust" → задача автоматически создается в Todoist
4. Пользователь получает уведомление: "✅ Задача добавлена в Todoist!"
```

---

## 📋 Доступные функции Todoist API

### Базовая функциональность (уже реализовано):

1. **Создание задач** (`create_task`)
   - Текст задачи
   - Приоритет (1-4, где 4 - самый высокий)
   - Дата выполнения (опционально)
   - Проект (опционально)
   - Метки (опционально)

2. **Получение проектов** (`get_projects`)
   - Список всех ваших проектов

3. **Поиск проекта по имени** (`get_project_by_name`)
   - Находит проект по названию

4. **Получение задач** (`get_tasks`)
   - Список всех задач или задач конкретного проекта

5. **Получение задачи по ID** (`get_task`)
   - Получить информацию о конкретной задаче

6. **Обновление задачи** (`update_task`)
   - Изменить текст, приоритет, дату, статус задачи

7. **Завершение задачи** (`complete_task`)
   - Отметить задачу как выполненную

8. **Удаление задачи** (`delete_task`)
   - Удалить задачу из Todoist

9. **Получение меток** (`get_labels`)
   - Список всех меток

10. **Поиск метки по имени** (`get_label_by_name`)
    - Найти метку по названию

## 🤖 Команды бота для работы с Todoist

### `/todoist_test` - Проверка подключения
Проверяет, работает ли интеграция с Todoist:
```
/todoist_test
```
**Пример ответа:**
```
✅ Todoist подключен успешно!

Найдено проектов: 3
Список проектов: /todoist_projects
```

### `/todoist_projects` - Список проектов
Показывает все ваши проекты в Todoist:
```
/todoist_projects
```
**Пример ответа:**
```
📋 Ваши проекты в Todoist (3):

1. Работа (ID: 12345678)
2. Личное (ID: 87654321)
3. Покупки (ID: 11223344)

Используйте /todoist_tasks <название_проекта> чтобы увидеть задачи
```

### `/todoist_tasks` - Список задач
Показывает задачи в проекте или все задачи:

**Все задачи:**
```
/todoist_tasks
```

**Задачи в конкретном проекте:**
```
/todoist_tasks Работа
```

**Пример ответа:**
```
📋 Задачи в «Работа» (5 активных):

1. 🔴 Завершить отчет
2. 🟡 Ответить на письма
3. 🟢 Позвонить клиенту
4. 🟠 Подготовить презентацию
5. 🟡 Обновить документацию
```

**Приоритеты:**
- 🟢 Низкий (1)
- 🟡 Средний (2)
- 🟠 Высокий (3)
- 🔴 Очень высокий (4)

---

## 💡 Примеры использования функций

### Пример 1: Создание задачи в конкретном проекте

Если хотите создавать задачи в определенном проекте, можно модифицировать `create_todoist_task_from_decision`:

```python
# В todoist_client.py, функция create_todoist_task_from_decision
# Добавьте параметр project_name:

def create_todoist_task_from_decision(todoist_client: TodoistClient, task_description: str, 
                                     decision: dict, project_name: str = None) -> bool:
    # ... существующий код ...
    
    # Добавить проект, если указан
    project_id = None
    if project_name:
        project = todoist_client.get_project_by_name(project_name)
        if project:
            project_id = project["id"]
    
    # Создаем задачу с проектом
    task = todoist_client.create_task(
        content=content,
        priority=priority,
        project_id=project_id  # Добавлено
    )
```

### Пример 2: Установка даты выполнения

Можно автоматически устанавливать дату выполнения задачи:

```python
# В todoist_client.py, функция create_todoist_task_from_decision
task = todoist_client.create_task(
    content=content,
    priority=priority,
    due_string="today"  # или "tomorrow", "2024-01-15"
)
```

### Пример 3: Добавление меток (labels)

Можно автоматически добавлять метки к задачам:

```python
# Сначала нужно получить ID меток
# В todoist_client.py добавьте метод:

def get_labels(self) -> list:
    """Получает список всех меток."""
    if not self.is_enabled:
        return []
    url = f"{TODOIST_API_URL}/labels"
    try:
        response = requests.get(url, headers=self.headers, timeout=10)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        logger.error(f"Todoist: ошибка при получении меток: {e}")
        return []

# Затем используйте при создании задачи:
task = todoist_client.create_task(
    content=content,
    priority=priority,
    labels=[label_id_1, label_id_2]  # Список ID меток
)
```

---

## 🔧 Расширенные функции (можно добавить)

### 1. **Получение задач** (`get_tasks`)

```python
def get_tasks(self, project_id: str = None) -> list:
    """Получает список задач."""
    if not self.is_enabled:
        return []
    
    url = f"{TODOIST_API_URL}/tasks"
    params = {}
    if project_id:
        params["project_id"] = project_id
    
    try:
        response = requests.get(url, headers=self.headers, params=params, timeout=10)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        logger.error(f"Todoist: ошибка при получении задач: {e}")
        return []
```

### 2. **Обновление задачи** (`update_task`)

```python
def update_task(self, task_id: str, content: str = None, priority: int = None,
                due_string: str = None, completed: bool = None) -> dict:
    """Обновляет задачу."""
    if not self.is_enabled:
        return None
    
    url = f"{TODOIST_API_URL}/tasks/{task_id}"
    data = {}
    if content:
        data["content"] = content
    if priority:
        data["priority"] = priority
    if due_string:
        data["due_string"] = due_string
    if completed is not None:
        data["completed"] = completed
    
    try:
        response = requests.post(url, json=data, headers=self.headers, timeout=10)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        logger.error(f"Todoist: ошибка при обновлении задачи: {e}")
        return None
```

### 3. **Завершение задачи** (`complete_task`)

```python
def complete_task(self, task_id: str) -> bool:
    """Завершает задачу."""
    if not self.is_enabled:
        return False
    
    url = f"{TODOIST_API_URL}/tasks/{task_id}/close"
    try:
        response = requests.post(url, headers=self.headers, timeout=10)
        response.raise_for_status()
        return True
    except requests.exceptions.RequestException as e:
        logger.error(f"Todoist: ошибка при завершении задачи: {e}")
        return False
```

### 4. **Удаление задачи** (`delete_task`)

```python
def delete_task(self, task_id: str) -> bool:
    """Удаляет задачу."""
    if not self.is_enabled:
        return False
    
    url = f"{TODOIST_API_URL}/tasks/{task_id}"
    try:
        response = requests.delete(url, headers=self.headers, timeout=10)
        response.raise_for_status()
        return True
    except requests.exceptions.RequestException as e:
        logger.error(f"Todoist: ошибка при удалении задачи: {e}")
        return False
```

---

## 🎯 Использование функций в коде

Если вы хотите использовать функции Todoist API в коде бота, вот примеры:

### Пример 1: Создание задачи в конкретном проекте

```python
# Получить проект
project = todoist.get_project_by_name("Работа")
if project:
    # Создать задачу в проекте
    task = todoist.create_task(
        content="Новая задача",
        project_id=project["id"],
        priority=3
    )
```

### Пример 2: Получение всех задач

```python
# Получить все задачи
all_tasks = todoist.get_tasks()

# Или задачи конкретного проекта
project = todoist.get_project_by_name("Работа")
if project:
    project_tasks = todoist.get_tasks(project_id=project["id"])
```

### Пример 3: Обновление задачи

```python
# Обновить задачу
updated_task = todoist.update_task(
    task_id="12345678",
    content="Обновленный текст",
    priority=4,
    due_string="today"
)
```

### Пример 4: Завершение задачи

```python
# Завершить задачу
success = todoist.complete_task("12345678")
if success:
    print("Задача завершена!")
```

### Пример 5: Использование меток

```python
# Получить метку
label = todoist.get_label_by_name("Важное")
if label:
    # Создать задачу с меткой
    task = todoist.create_task(
        content="Важная задача",
        labels=[label["id"]]
    )
```

---

## 📊 Лимиты API

Todoist API имеет следующие лимиты:
- **450 запросов за 15 минут**
- Это достаточно для обычного использования бота

**Совет:** Избегайте частых запросов списка проектов/меток. Кешируйте результаты.

---

## 🔍 Отладка

Если что-то не работает:

1. **Проверьте токен:**
   ```python
   # В config.py должен быть API токен, а не iCal токен
   TODOIST_API_TOKEN = "ваш_api_токен"
   ```

2. **Проверьте логи:**
   - Все ошибки API логируются
   - Ищите сообщения с префиксом "Todoist:"

3. **Проверьте подключение:**
   - Убедитесь, что у вас есть интернет-соединение
   - Проверьте, что токен правильный (в логах будет ошибка авторизации)

4. **Тестовая команда:**
   Можно добавить команду для тестирования:
   ```python
   @dp.message(Command("test_todoist"))
   async def test_todoist(message: types.Message):
       if not todoist or not todoist.is_enabled:
           await message.answer("Todoist интеграция отключена")
           return
       
       projects = todoist.get_projects()
       if projects:
           projects_list = "\n".join([p["name"] for p in projects])
           await message.answer(f"Проекты:\n{projects_list}")
       else:
           await message.answer("Не удалось получить проекты")
   ```

---

## ✅ Чек-лист настройки

- [ ] Получил правильный API токен (не iCal!)
- [ ] Добавил токен в `config.py`
- [ ] Установил зависимости: `pip install -r requirements.txt`
- [ ] Перезапустил бота
- [ ] Протестировал создание задачи (разобрал задачу в боте)
- [ ] Проверил, что задача появилась в Todoist

---

## 📝 Пример конфигурации

```python
# config.py

BOT_TOKEN = "ваш_токен_бота"

# Todoist API токен (правильный формат)
TODOIST_API_TOKEN = "1234567890abcdef1234567890abcdef12345678"

# Или для отключения:
# TODOIST_API_TOKEN = ""
```

---

## 🆘 Помощь

Если что-то не работает:
1. Проверьте логи бота
2. Убедитесь, что используете API токен, а не iCal токен
3. Проверьте, что токен не истек (редко, но возможно)
4. Проверьте интернет-соединение
