import os
import base64
import json
import time
from gigachat import GigaChat
from dotenv import load_dotenv

load_dotenv()

def format_time_human(seconds: int) -> str:
    """
    Форматирует секунды в человеческий вид (часы, минуты, секунды).
    
    Args:
        seconds: Количество секунд
        
    Returns:
        Строка в формате "X часов Y минут Z секунд"
    """
    if seconds < 0:
        return "Токен истёк"
    
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    
    parts = []
    if hours > 0:
        parts.append(f"{hours} {'час' if hours == 1 else 'часа' if 2 <= hours <= 4 else 'часов'}")
    if minutes > 0:
        parts.append(f"{minutes} {'минута' if minutes == 1 else 'минуты' if 2 <= minutes <= 4 else 'минут'}")
    if secs > 0 or len(parts) == 0:
        parts.append(f"{secs} {'секунда' if secs == 1 else 'секунды' if 2 <= secs <= 4 else 'секунд'}")
    
    return " ".join(parts)


def decode_jwt_payload(token: str) -> dict:
    """
    Декодирует payload из JWT токена.
    
    Args:
        token: JWT токен (строка)
        
    Returns:
        Словарь с данными из payload
    """
    try:
        # JWT токен состоит из трех частей: header.payload.signature
        parts = token.split('.')
        if len(parts) < 2:
            raise ValueError("Неверный формат JWT токена")
        
        # Декодируем payload (вторая часть)
        payload = parts[1]
        
        # Добавляем padding если нужно (base64 требует длину кратной 4)
        padding = len(payload) % 4
        if padding:
            payload += '=' * (4 - padding)
        
        # Декодируем из base64
        decoded_bytes = base64.urlsafe_b64decode(payload)
        decoded_dict = json.loads(decoded_bytes)
        
        return decoded_dict
    except Exception as e:
        raise ValueError(f"Ошибка при декодировании токена: {e}") from e


def get_token_info() -> tuple[str, int, str]:
    """
    Получает токен GigaChat и информацию о нём.
    
    Returns:
        Кортеж: (токен доступа, секунды до истечения, время в человеческом виде)
    """
    credentials = os.getenv("GIGACHAT_API_KEY")
    print(f"DEBUG: GIGACHAT_API_KEY значение: {credentials[:20] if credentials else 'None'}...")  # Показываем первые 20 символов для отладки
    if not credentials:
        raise ValueError("Не задана переменная окружения GIGACHAT_API_KEY. Добавьте её в .env файл.")
    if credentials == "ваш_токен" or credentials.strip() == "":
        raise ValueError("В .env файле указано значение 'ваш_токен' - это заглушка. Замените на реальный API ключ GigaChat.")
    
    giga = GigaChat(credentials=credentials)
    token_response = giga.get_token()
    
    # get_token() возвращает объект AccessToken с атрибутами access_token и expires_at
    # Извлекаем токен (JWT строка)
    token = token_response.access_token
    
    # Вычисляем время до истечения
    try:
        # expires_at в миллисекундах, преобразуем в секунды
        expires_at_ms = token_response.expires_at
        expires_at_sec = expires_at_ms / 1000
        
        # Текущее время в секундах
        current_time = time.time()
        
        # Оставшееся время в секундах
        seconds_remaining = int(expires_at_sec - current_time)
        
        # Форматируем в человеческий вид
        time_human = format_time_human(seconds_remaining)
    except Exception as e:
        seconds_remaining = 0
        time_human = f"Ошибка при вычислении времени истечения: {e}"
    
    return token, seconds_remaining, time_human


if __name__ == "__main__":
    token, seconds, time_human = get_token_info()
    print(f"\nТокен доступа: {token}")
    print(f"\nСекунд до истечения: {seconds}")
    print(f"\nВремя до истечения: {time_human}")