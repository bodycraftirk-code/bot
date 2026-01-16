/**
 * Модуль для работы с Telegram Mini Apps CloudStorage
 * Использует Telegram.WebApp.CloudStorage для хранения данных
 */

/**
 * @typedef {Object} List
 * @property {string} id - Уникальный идентификатор списка
 * @property {string} title - Название списка
 * @property {string} createdAt - Дата создания (ISO string)
 */

/**
 * @typedef {Object} ListItem
 * @property {string} id - Уникальный идентификатор элемента
 * @property {string} text - Текст элемента
 * @property {boolean} done - Статус выполнения
 * @property {string} createdAt - Дата создания (ISO string)
 */

/**
 * @typedef {Object} UserSettings
 * @property {Object} [preferences] - Пользовательские настройки
 */

/**
 * Получить хранилище (CloudStorage или DeviceStorage)
 * @returns {Object} Объект хранилища Telegram
 */
function getStorage() {
    if (window.Telegram?.WebApp?.cloudStorage) {
        return window.Telegram.WebApp.cloudStorage;
    } else if (window.Telegram?.WebApp?.deviceStorage) {
        return window.Telegram.WebApp.deviceStorage;
    }
    throw new Error('Telegram storage не доступен');
}

/**
 * Получить значение из хранилища
 * @param {string} key - Ключ
 * @returns {Promise<string|null>} Значение или null
 */
async function getStorageValue(key) {
    const storage = getStorage();
    return new Promise((resolve) => {
        storage.getItem(key, (err, value) => {
            if (err) {
                console.error(`Ошибка чтения ключа ${key}:`, err);
                resolve(null);
            } else {
                resolve(value || null);
            }
        });
    });
}

/**
 * Сохранить значение в хранилище
 * @param {string} key - Ключ
 * @param {string} value - Значение
 * @returns {Promise<boolean>} Успешно ли сохранено
 */
async function setStorageValue(key, value) {
    const storage = getStorage();
    return new Promise((resolve) => {
        storage.setItem(key, value, (err, success) => {
            if (err) {
                console.error(`Ошибка сохранения ключа ${key}:`, err);
                resolve(false);
            } else {
                resolve(success);
            }
        });
    });
}

/**
 * Получить все списки пользователя
 * @returns {Promise<List[]>} Массив списков
 */
async function getUserLists() {
    try {
        const value = await getStorageValue('lists');
        if (!value) {
            return [];
        }
        const lists = JSON.parse(value);
        return Array.isArray(lists) ? lists : [];
    } catch (error) {
        console.error('Ошибка при получении списков:', error);
        return [];
    }
}

/**
 * Сохранить все списки пользователя
 * @param {List[]} lists - Массив списков
 * @returns {Promise<boolean>} Успешно ли сохранено
 */
async function saveUserLists(lists) {
    try {
        const value = JSON.stringify(lists);
        return await setStorageValue('lists', value);
    } catch (error) {
        console.error('Ошибка при сохранении списков:', error);
        return false;
    }
}

/**
 * Получить элементы списка
 * @param {string} listId - ID списка
 * @returns {Promise<ListItem[]>} Массив элементов
 */
async function getListItems(listId) {
    try {
        const key = `list:${listId}:items`;
        const value = await getStorageValue(key);
        if (!value) {
            return [];
        }
        const items = JSON.parse(value);
        return Array.isArray(items) ? items : [];
    } catch (error) {
        console.error(`Ошибка при получении элементов списка ${listId}:`, error);
        return [];
    }
}

/**
 * Сохранить элементы списка
 * @param {string} listId - ID списка
 * @param {ListItem[]} items - Массив элементов
 * @returns {Promise<boolean>} Успешно ли сохранено
 */
async function saveListItems(listId, items) {
    try {
        const key = `list:${listId}:items`;
        const value = JSON.stringify(items);
        return await setStorageValue(key, value);
    } catch (error) {
        console.error(`Ошибка при сохранении элементов списка ${listId}:`, error);
        return false;
    }
}

/**
 * Получить настройки пользователя
 * @returns {Promise<UserSettings>} Настройки
 */
async function getUserSettings() {
    try {
        const value = await getStorageValue('settings');
        if (!value) {
            return {};
        }
        return JSON.parse(value);
    } catch (error) {
        console.error('Ошибка при получении настроек:', error);
        return {};
    }
}

/**
 * Сохранить настройки пользователя
 * @param {UserSettings} settings - Настройки
 * @returns {Promise<boolean>} Успешно ли сохранено
 */
async function saveUserSettings(settings) {
    try {
        const value = JSON.stringify(settings);
        return await setStorageValue('settings', value);
    } catch (error) {
        console.error('Ошибка при сохранении настроек:', error);
        return false;
    }
}

// Экспорт для использования в других модулях
if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
        getUserLists,
        saveUserLists,
        getListItems,
        saveListItems,
        getUserSettings,
        saveUserSettings
    };
}
