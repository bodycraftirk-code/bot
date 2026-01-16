/**
 * Главный файл приложения Mini App
 */

// Стандартные списки (из lists.py)
const STANDARD_LISTS = [
    { id: 'what_to_watch', title: 'Что посмотреть' },
    { id: 'what_to_read', title: 'Что почитать' },
    { id: 'what_to_listen', title: 'Что послушать' },
    { id: 'where_to_go', title: 'Куда сходить' },
    { id: 'rest_and_recovery_ideas', title: 'Идеи для отдыха и восстановления' },
    { id: 'wish_list', title: 'Список желаний' },
    { id: 'want_to_try', title: 'Хочу попробовать' },
    { id: 'want_to_buy', title: 'Хочу купить' },
    { id: 'gift_ideas', title: 'Подарки (идеи)' },
    { id: 'learning_and_development', title: 'Идеи для обучения и развития' },
    { id: 'practices_and_exercises', title: 'Практики и упражнения' },
    { id: 'project_ideas', title: 'Идеи проектов' },
    { id: 'when_have_time', title: 'Когда будет время' },
    { id: 'thoughts_and_quotes', title: 'Мысли, идеи, цитаты' },
    { id: 'want_to_talk', title: 'С кем хочу пообщаться' },
    { id: 'ideas_for_together_time', title: 'Идеи для совместного времени' },
    { id: 'places_and_travel', title: 'Места и путешествия' },
    { id: 'want_to_ask', title: 'Хочу спросить / выяснить' },
    { id: 'requests_to_therapist', title: 'Запросы к ТОР или психологу' },
    { id: 'mistakes_not_to_repeat', title: 'Грабли — ошибки, которые не следует повторять' }
];

// Текущее состояние приложения
let currentLists = [];
let currentListId = null;

// Инициализация Telegram Web App
function initTelegramWebApp() {
    if (window.Telegram?.WebApp) {
        const tg = window.Telegram.WebApp;
        tg.ready();
        tg.expand();
        
        // Настройка цветовой схемы
        tg.setHeaderColor('#2481cc');
        tg.setBackgroundColor('#ffffff');
    }
}

// Показать ошибку
function showError(message) {
    const errorDiv = document.getElementById('errorMessage');
    errorDiv.textContent = message;
    errorDiv.classList.remove('hidden');
    
    // Скрыть через 5 секунд
    setTimeout(() => {
        errorDiv.classList.add('hidden');
    }, 5000);
}

// Инициализация приложения
async function initApp() {
    try {
        // Инициализируем Telegram Web App
        initTelegramWebApp();
        
        // Инициализируем стандартные списки (если их еще нет)
        await initializeStandardLists(STANDARD_LISTS);
        
        // Загружаем списки
        await loadLists();
        
        // Настраиваем обработчики событий
        setupEventHandlers();
    } catch (error) {
        console.error('Ошибка инициализации:', error);
        showError('Ошибка загрузки приложения');
    }
}

// Загрузить списки
async function loadLists() {
    try {
        currentLists = await getUserLists();
        renderLists();
    } catch (error) {
        console.error('Ошибка загрузки списков:', error);
        showError('Не удалось загрузить списки');
    }
}

// Отобразить списки
function renderLists() {
    const container = document.getElementById('listsContainer');
    
    if (currentLists.length === 0) {
        container.innerHTML = '<div class="empty-state">Списки не найдены</div>';
        return;
    }
    
    container.innerHTML = currentLists.map(list => `
        <div class="list-card" data-list-id="${list.id}">
            <h3 class="list-title">${escapeHtml(list.title)}</h3>
            <button class="view-list-btn" data-list-id="${list.id}">Открыть</button>
        </div>
    `).join('');
    
    // Добавляем обработчики для кнопок
    container.querySelectorAll('.view-list-btn').forEach(btn => {
        btn.addEventListener('click', (e) => {
            const listId = e.target.getAttribute('data-list-id');
            openList(listId);
        });
    });
}

// Открыть список
async function openList(listId) {
    try {
        currentListId = listId;
        const { list, items } = await getListForDisplay(listId);
        
        if (!list) {
            showError('Список не найден');
            return;
        }
        
        // Показываем модальное окно
        document.getElementById('modalListTitle').textContent = list.title;
        document.getElementById('listModal').classList.remove('hidden');
        
        renderListItems(items);
    } catch (error) {
        console.error('Ошибка открытия списка:', error);
        showError('Не удалось открыть список');
    }
}

// Отобразить элементы списка
function renderListItems(items) {
    const container = document.getElementById('listItemsContainer');
    
    if (items.length === 0) {
        container.innerHTML = '<div class="empty-state">Список пуст</div>';
        return;
    }
    
    container.innerHTML = items.map((item, index) => `
        <div class="list-item ${item.done ? 'done' : ''}" data-item-id="${item.id}">
            <span class="item-number">${index + 1}.</span>
            <span class="item-text">${escapeHtml(item.text)}</span>
            <div class="item-actions">
                <button class="toggle-btn" data-item-id="${item.id}">
                    ${item.done ? '✓' : '○'}
                </button>
                <button class="delete-btn" data-item-id="${item.id}">×</button>
            </div>
        </div>
    `).join('');
    
    // Добавляем обработчики
    container.querySelectorAll('.toggle-btn').forEach(btn => {
        btn.addEventListener('click', async (e) => {
            const itemId = e.target.getAttribute('data-item-id');
            await toggleItem(itemId);
        });
    });
    
    container.querySelectorAll('.delete-btn').forEach(btn => {
        btn.addEventListener('click', async (e) => {
            const itemId = e.target.getAttribute('data-item-id');
            await deleteItem(itemId);
        });
    });
}

// Добавить элемент в список
async function addItem() {
    const input = document.getElementById('newItemText');
    const text = input.value.trim();
    
    if (!text) {
        return;
    }
    
    if (!currentListId) {
        showError('Список не выбран');
        return;
    }
    
    try {
        const result = await addItemToList(currentListId, text);
        
        if (result === 'list_full') {
            showError('В этом списке уже 100 пунктов. Новый добавить нельзя. Удали что‑то лишнее или используй другой список.');
            return;
        }
        
        if (result === 'error') {
            showError('Не удалось добавить элемент');
            return;
        }
        
        // Очищаем поле ввода
        input.value = '';
        
        // Обновляем отображение
        await openList(currentListId);
    } catch (error) {
        console.error('Ошибка добавления элемента:', error);
        showError('Не удалось добавить элемент');
    }
}

// Переключить статус элемента
async function toggleItem(itemId) {
    try {
        const success = await toggleListItem(currentListId, itemId);
        if (success) {
            await openList(currentListId);
        } else {
            showError('Не удалось изменить статус');
        }
    } catch (error) {
        console.error('Ошибка переключения элемента:', error);
        showError('Не удалось изменить статус');
    }
}

// Удалить элемент
async function deleteItem(itemId) {
    try {
        const success = await deleteListItem(currentListId, itemId);
        if (success) {
            await openList(currentListId);
        } else {
            showError('Не удалось удалить элемент');
        }
    } catch (error) {
        console.error('Ошибка удаления элемента:', error);
        showError('Не удалось удалить элемент');
    }
}

// Настройка обработчиков событий
function setupEventHandlers() {
    // Закрытие модального окна
    document.getElementById('closeModalBtn').addEventListener('click', () => {
        document.getElementById('listModal').classList.add('hidden');
        currentListId = null;
    });
    
    // Добавление элемента по Enter
    document.getElementById('newItemText').addEventListener('keypress', (e) => {
        if (e.key === 'Enter') {
            addItem();
        }
    });
    
    // Кнопка добавления элемента
    document.getElementById('addItemBtn').addEventListener('click', addItem);
    
    // Закрытие модального окна по клику вне его
    document.getElementById('listModal').addEventListener('click', (e) => {
        if (e.target.id === 'listModal') {
            document.getElementById('listModal').classList.add('hidden');
            currentListId = null;
        }
    });
}

// Экранирование HTML
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// Запуск приложения при загрузке страницы
document.addEventListener('DOMContentLoaded', initApp);
