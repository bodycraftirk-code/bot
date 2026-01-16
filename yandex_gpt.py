"""
Модуль для работы с Яндекс.GPT API.
Используется для анализа табличных данных через нейросеть.
"""
import os
import requests
import json
from typing import Dict, Optional


class YandexGPTClient:
    """Клиент для работы с Яндекс.GPT API."""
    
    def __init__(self):
        """Инициализация клиента с параметрами из .env."""
        self.api_key = os.getenv('YANDEX_GPT_API_KEY')
        self.folder_id = os.getenv('YANDEX_FOLDER_ID')
        self.api_url = 'https://llm.api.cloud.yandex.net/foundationModels/v1/completion'
        
        if not self.api_key:
            raise ValueError('YANDEX_GPT_API_KEY не установлен в переменных окружения')
        if not self.folder_id:
            raise ValueError('YANDEX_FOLDER_ID не установлен в переменных окружения')
    
    def analyze_table_data(self, table_rows: list, max_rows: int = 15, model: str = 'yandexgpt') -> str:
        """
        Анализирует табличные данные через Яндекс.GPT.
        
        Args:
            table_rows: Список словарей с данными таблицы (первые строки)
            max_rows: Максимальное количество строк для анализа (по умолчанию 15)
            model: Модель для использования ('yandexgpt' или 'yandexgpt-lite')
        
        Returns:
            str: Текстовый ответ от нейросети
        """
        # Берем первые max_rows строк
        rows_to_analyze = table_rows[:max_rows]
        
        # Формируем текстовое представление таблицы
        table_text = self._format_table_for_prompt(rows_to_analyze)
        
        # Формируем системный промпт
        system_prompt = (
            "Ты - аналитическая система с большим опытом. "
            "Твоя задача - анализировать табличные данные, делать выводы и находить "
            "аномалии или интересные тенденции. "
            "Вот первые 15 строк таблицы:\n\n" + table_text
        )
        
        # Отправляем запрос в Яндекс.GPT
        response = self._send_request(system_prompt, model=model)
        
        return response
    
    def _format_table_for_prompt(self, rows: list) -> str:
        """
        Форматирует табличные данные в текстовый формат для промпта.
        
        Args:
            rows: Список словарей с данными
        
        Returns:
            str: Отформатированный текст таблицы
        """
        if not rows:
            return "Таблица пуста."
        
        # Получаем заголовки из первого словаря
        headers = list(rows[0].keys())
        
        # Формируем текст таблицы
        table_text = "Заголовки: " + ", ".join(headers) + "\n\n"
        table_text += "Данные:\n"
        
        for i, row in enumerate(rows, 1):
            row_text = f"Строка {i}:\n"
            for key, value in row.items():
                # Обрабатываем None и NaN значения
                if value is None:
                    value = "пусто"
                elif isinstance(value, float) and (value != value):  # NaN check
                    value = "пусто"
                else:
                    value = str(value)
                row_text += f"  {key}: {value}\n"
            table_text += row_text + "\n"
        
        return table_text
    
    def _send_request(self, prompt: str, model: str = 'yandexgpt') -> str:
        """
        Отправляет запрос в Яндекс.GPT API.
        
        Args:
            prompt: Текст промпта для отправки
            model: Модель для использования ('yandexgpt' или 'yandexgpt-lite')
        
        Returns:
            str: Ответ от нейросети
        
        Raises:
            Exception: При ошибке запроса к API
        """
        headers = {
            'Authorization': f'Api-Key {self.api_key}',
            'Content-Type': 'application/json'
        }
        
        # Выбираем модель
        if model == 'yandexgpt-lite':
            model_uri = f'gpt://{self.folder_id}/yandexgpt-lite/latest'
        else:
            model_uri = f'gpt://{self.folder_id}/yandexgpt/latest'
        
        payload = {
            'modelUri': model_uri,
            'completionOptions': {
                'stream': False,
                'temperature': 0.6,
                'maxTokens': 2000
            },
            'messages': [
                {
                    'role': 'user',
                    'text': prompt
                }
            ]
        }
        
        try:
            response = requests.post(
                self.api_url,
                headers=headers,
                json=payload,
                timeout=30
            )
            response.raise_for_status()
            
            result = response.json()
            
            # Извлекаем текст ответа
            if 'result' in result and 'alternatives' in result['result']:
                if len(result['result']['alternatives']) > 0:
                    return result['result']['alternatives'][0]['message']['text']
            
            raise Exception('Неожиданный формат ответа от API')
            
        except requests.exceptions.RequestException as e:
            raise Exception(f'Ошибка при запросе к Яндекс.GPT: {str(e)}')
        except (KeyError, IndexError) as e:
            raise Exception(f'Ошибка при обработке ответа от API: {str(e)}')


def get_yandex_gpt_client() -> Optional[YandexGPTClient]:
    """
    Создает и возвращает клиент Яндекс.GPT.
    Если переменные окружения не установлены, возвращает None.
    
    Returns:
        YandexGPTClient или None
    """
    try:
        return YandexGPTClient()
    except ValueError:
        # Переменные окружения не установлены - это нормально для разработки
        return None
