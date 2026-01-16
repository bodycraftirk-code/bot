/**
 * Модуль логики работы со списками
 * Использует storage.js для сохранения данных
 */

// Максимальное количество элементов в списке
const MAX_ITEMS_PER_LIST = 100;

/**
 * Добавить элемент в список
 * @param {string} listId - ID списка
 * @param {string} text - Текст элемента
 * @returns {Promise<"ok" | "list_full" | "error">} Результат операции
 */
async function addItemToList(listId, text) {
    try {
        // Получаем текущие элементы
        const items = await getListItems(listId);
        
        // Проверяем лимит
        if (items.length >= MAX_ITEMS_PER_LIST) {
            return 'list_full';
        }
        
        // Создаем новый элемент
        const newItem = {
            id: generateUUID(),
            text: text.trim(),
            done: false,
            createdAt: new Date().toISOString()
        };
        
        // Добавляем в конец массива
        items.push(newItem);
        
        // Сохраняем
        const success = await saveListItems(listId, items);
        
        return success ? 'ok' : 'error';
    } catch (error) {
        console.error('Ошибка при добавлении элемента:', error);
        return 'error';
    }
}

/**
 * Удалить элемент из списка
 * @param {string} listId - ID списка
 * @param {string} itemId - ID элемента
 * @returns {Promise<boolean>} Успешно ли удалено
 */
async function deleteListItem(listId, itemId) {
    try {
        const items = await getListItems(listId);
        const filtered = items.filter(item => item.id !== itemId);
        return await saveListItems(listId, filtered);
    } catch (error) {
        console.error('Ошибка при удалении элемента:', error);
        return false;
    }
}

/**
 * Переключить статус элемента (done/undone)
 * @param {string} listId - ID списка
 * @param {string} itemId - ID элемента
 * @returns {Promise<boolean>} Успешно ли обновлено
 */
async function toggleListItem(listId, itemId) {
    try {
        const items = await getListItems(listId);
        const item = items.find(item => item.id === itemId);
        if (!item) {
            return false;
        }
        item.done = !item.done;
        return await saveListItems(listId, items);
    } catch (error) {
        console.error('Ошибка при переключении элемента:', error);
        return false;
    }
}

/**
 * Получить список с элементами для отображения
 * @param {string} listId - ID списка
 * @returns {Promise<{list: List | null, items: ListItem[]}>} Список и его элементы
 */
async function getListForDisplay(listId) {
    try {
        const lists = await getUserLists();
        const list = lists.find(l => l.id === listId) || null;
        const items = await getListItems(listId);
        
        // Гарантируем максимум 100 элементов
        const limitedItems = items.slice(0, MAX_ITEMS_PER_LIST);
        
        return { list, items: limitedItems };
    } catch (error) {
        console.error('Ошибка при получении списка для отображения:', error);
        return { list: null, items: [] };
    }
}

/**
 * Создать новый список
 * @param {string} title - Название списка
 * @param {string} [id] - Опциональный ID (если не указан, будет сгенерирован)
 * @returns {Promise<boolean>} Успешно ли создан
 */
async function createList(title, id = null) {
    try {
        const lists = await getUserLists();
        const newList = {
            id: id || generateUUID(),
            title: title.trim(),
            createdAt: new Date().toISOString()
        };
        
        lists.push(newList);
        return await saveUserLists(lists);
    } catch (error) {
        console.error('Ошибка при создании списка:', error);
        return false;
    }
}

/**
 * Инициализировать стандартные списки (если их еще нет)
 * @param {Array<{id: string, title: string}>} standardLists - Массив стандартных списков
 * @returns {Promise<boolean>} Успешно ли инициализировано
 */
async function initializeStandardLists(standardLists) {
    try {
        const existingLists = await getUserLists();
        
        // Если списки уже есть, не инициализируем
        if (existingLists.length > 0) {
            return true;
        }
        
        // Создаем стандартные списки
        const lists = standardLists.map(list => ({
            id: list.id,
            title: list.title,
            createdAt: new Date().toISOString()
        }));
        
        return await saveUserLists(lists);
    } catch (error) {
        console.error('Ошибка при инициализации стандартных списков:', error);
        return false;
    }
}

/**
 * Генерировать UUID
 * @returns {string} UUID
 */
function generateUUID() {
    return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function(c) {
        const r = Math.random() * 16 | 0;
        const v = c === 'x' ? r : (r & 0x3 | 0x8);
        return v.toString(16);
    });
}

// Экспорт для использования в других модулях
if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
        addItemToList,
        deleteListItem,
        toggleListItem,
        getListForDisplay,
        createList,
        initializeStandardLists,
        MAX_ITEMS_PER_LIST
    };
}
