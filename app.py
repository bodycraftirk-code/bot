"""
Веб-приложение для анализа Excel и CSV файлов.
Позволяет загружать файлы, просматривать данные, анализировать и визуализировать их.
"""
import os
import pandas as pd
import numpy as np
import warnings
from flask import Flask, render_template, request, jsonify
from werkzeug.utils import secure_filename
from urllib.parse import unquote
import uuid
import random
from datetime import datetime
from dotenv import load_dotenv

# Загружаем переменные окружения из .env
load_dotenv()

# Импортируем модуль для работы с Яндекс.GPT
try:
    from yandex_gpt import get_yandex_gpt_client
    YANDEX_GPT_AVAILABLE = True
except ImportError:
    YANDEX_GPT_AVAILABLE = False
    print("Предупреждение: модуль yandex_gpt не найден. Функция анализа через нейросеть будет недоступна.")

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # Максимум 50MB
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['SECRET_KEY'] = 'your-secret-key-here'

# Создаем папку для загрузок, если её нет
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Хранилище данных в памяти (для пагинации)
# В продакшене лучше использовать Redis или базу данных
data_storage = {}

ALLOWED_EXTENSIONS = {'xlsx', 'xls', 'csv', 'pdf'}


def allowed_file(filename):
    """Проверяет, разрешен ли тип файла."""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def detect_csv_delimiter(file_path):
    """Автоматически определяет разделитель CSV файла."""
    import csv
    with open(file_path, 'r', encoding='utf-8') as f:
        sample = f.read(1024)
        sniffer = csv.Sniffer()
        try:
            delimiter = sniffer.sniff(sample).delimiter
            return delimiter
        except:
            # Пробуем стандартные разделители
            for delim in [',', ';', '\t', '|']:
                if delim in sample:
                    return delim
            return ','  # По умолчанию


def read_pdf_table(file_path, page_number=0):
    """Извлекает первую таблицу из PDF файла и возвращает DataFrame."""
    try:
        import pdfplumber
        import re
        
        with pdfplumber.open(file_path) as pdf:
            # Проверяем, что файл не пустой
            if len(pdf.pages) == 0:
                raise Exception("PDF файл не содержит страниц")
            
            # Получаем указанную страницу (по умолчанию первую)
            if page_number >= len(pdf.pages):
                page_number = 0
            
            page = pdf.pages[page_number]
            
            # Пробуем разные методы извлечения таблиц
            tables = None
            
            # Метод 1: Стандартное извлечение таблиц
            try:
                tables = page.extract_tables()
            except:
                pass
            
            # Метод 2: Извлечение с настройками для таблиц без видимых границ
            if not tables or len(tables) == 0:
                try:
                    # Настройки для таблиц с невидимыми границами
                    table_settings = {
                        "vertical_strategy": "text",  # Используем текст для определения вертикальных границ
                        "horizontal_strategy": "text",  # Используем текст для определения горизонтальных границ
                        "explicit_vertical_lines": [],
                        "explicit_horizontal_lines": [],
                        "snap_tolerance": 3,
                        "join_tolerance": 3,
                        "edge_tolerance": 3,
                        "min_words_vertical": 1,
                        "min_words_horizontal": 1,
                    }
                    tables = page.extract_tables(table_settings=table_settings)
                except:
                    pass
            
            # Метод 3: Извлечение по строкам текста (если таблицы не найдены)
            if not tables or len(tables) == 0:
                try:
                    # Извлекаем весь текст страницы
                    text = page.extract_text()
                    if text:
                        # Пробуем найти табличную структуру по регулярным выражениям
                        lines = text.split('\n')
                        # Ищем строки, которые выглядят как табличные данные (содержат несколько значений, разделенных пробелами/табуляцией)
                        table_rows = []
                        for line in lines:
                            line = line.strip()
                            if not line:
                                continue
                            # Разделяем строку на колонки (по множественным пробелам или табуляции)
                            parts = re.split(r'\s{2,}|\t+', line)
                            # Если в строке больше 2 частей, считаем её строкой таблицы
                            if len(parts) >= 2:
                                # Очищаем части от лишних пробелов
                                parts = [p.strip() for p in parts if p.strip()]
                                if len(parts) >= 2:
                                    table_rows.append(parts)
                        
                        # Если нашли достаточно строк, создаем таблицу
                        if len(table_rows) >= 2:
                            # Определяем максимальное количество столбцов
                            max_cols = max(len(row) for row in table_rows) if table_rows else 0
                            # Нормализуем все строки до одинаковой длины
                            normalized_rows = []
                            for row in table_rows:
                                normalized_row = row[:max_cols] if len(row) > max_cols else row
                                while len(normalized_row) < max_cols:
                                    normalized_row.append('')
                                normalized_rows.append(normalized_row)
                            
                            if normalized_rows:
                                tables = [normalized_rows]
                except Exception as e:
                    print(f"Ошибка при альтернативном извлечении: {e}")
            
            if not tables or len(tables) == 0:
                # Пробуем еще один метод - извлечение через слова
                try:
                    words = page.extract_words()
                    if words:
                        # Группируем слова по строкам (по Y координате)
                        rows_dict = {}
                        for word in words:
                            y = round(word['top'], 1)  # Округляем для группировки
                            if y not in rows_dict:
                                rows_dict[y] = []
                            rows_dict[y].append(word['text'])
                        
                        # Сортируем строки по Y координате (сверху вниз)
                        sorted_rows = sorted(rows_dict.items(), key=lambda x: x[0], reverse=True)
                        table_rows = [row[1] for row in sorted_rows]
                        
                        if len(table_rows) >= 2:
                            # Определяем максимальное количество столбцов
                            max_cols = max(len(row) for row in table_rows) if table_rows else 0
                            # Нормализуем все строки до одинаковой длины
                            normalized_rows = []
                            for row in table_rows:
                                normalized_row = row[:max_cols] if len(row) > max_cols else row
                                while len(normalized_row) < max_cols:
                                    normalized_row.append('')
                                normalized_rows.append(normalized_row)
                            
                            if normalized_rows:
                                tables = [normalized_rows]
                except Exception as e:
                    print(f"Ошибка при извлечении через слова: {e}")
            
            if not tables or len(tables) == 0:
                raise Exception("На странице не найдено таблиц. PDF может не содержать структурированных таблиц или таблицы имеют нестандартный формат.")
            
            # Берем первую таблицу
            first_table = tables[0]
            
            if not first_table or len(first_table) == 0:
                raise Exception("Первая таблица пуста")
            
            # Преобразуем таблицу в DataFrame
            # Первая строка - заголовки
            if len(first_table) < 1:
                raise Exception("Таблица пуста")
            
            # Используем первую строку как заголовки
            headers = first_table[0]
            
            # Проверяем, что headers не None и не пустой
            if headers is None or len(headers) == 0:
                raise Exception("Заголовки таблицы отсутствуют или пусты")
            
            # Очищаем заголовки от None и пустых значений
            clean_headers = []
            max_cols = len(headers)
            for i, header in enumerate(headers):
                if header is None or (isinstance(header, str) and header.strip() == ''):
                    clean_headers.append(f'Столбец {i + 1}')
                else:
                    clean_headers.append(str(header).strip())
            
            # Получаем строки данных (если есть)
            data_rows = first_table[1:] if len(first_table) > 1 else []
            
            # Нормализуем строки данных - дополняем до нужной длины или обрезаем
            normalized_rows = []
            for row in data_rows:
                if row is None:
                    continue
                # Дополняем строку до нужной длины пустыми значениями или обрезаем
                normalized_row = list(row[:max_cols]) if len(row) > max_cols else list(row)
                # Дополняем до max_cols, если строка короче
                while len(normalized_row) < max_cols:
                    normalized_row.append(None)
                normalized_rows.append(normalized_row)
            
            # Если нет строк данных, создаем пустой DataFrame с заголовками
            if len(normalized_rows) == 0:
                df = pd.DataFrame(columns=clean_headers)
            else:
                # Создаем DataFrame
                df = pd.DataFrame(normalized_rows, columns=clean_headers)
            
            # Удаляем полностью пустые строки и столбцы
            df = df.dropna(how='all').dropna(axis=1, how='all')
            
            if df.empty:
                raise Exception("После обработки таблица оказалась пустой")
            
            # Очищаем и нормализуем данные
            for col in df.columns:
                if df[col].dtype == 'object':
                    # Преобразуем в строку для обработки
                    df[col] = df[col].astype(str)
                    
                    # Заменяем специальные символы, которые часто неправильно распознаются
                    # 'o' и 'O' (латинская буква) на '0' (ноль) - частая ошибка OCR
                    df[col] = df[col].str.replace(r'^o$', '0', regex=True, case=False)
                    df[col] = df[col].str.replace(r'^O$', '0', regex=True)
                    # Заменяем запятые на точки для десятичных чисел
                    df[col] = df[col].str.replace(',', '.', regex=False)
                    # Удаляем пробелы
                    df[col] = df[col].str.strip()
                    # Заменяем пустые строки и специальные значения на None
                    df[col] = df[col].replace(['None', 'nan', 'NaN', 'null', '', ' ', '—', '-'], None)
            
            # Пытаемся автоматически определить числовые столбцы и преобразовать их
            for col in df.columns:
                if df[col].dtype == 'object':
                    try:
                        # Пробуем преобразовать в числовой тип
                        numeric_series = pd.to_numeric(df[col], errors='coerce')
                        # Если больше 50% значений успешно преобразованы, применяем преобразование
                        if len(numeric_series) > 0 and numeric_series.notna().sum() / len(numeric_series) > 0.5:
                            df[col] = numeric_series
                    except:
                        pass  # Если не удалось, оставляем как строку
            
            return df
            
    except ImportError:
        raise Exception("Библиотека pdfplumber не установлена. Установите её командой: pip install pdfplumber")
    except Exception as e:
        raise Exception(f"Ошибка при извлечении таблицы из PDF: {str(e)}")


def read_file(file_path, file_extension):
    """Читает файл и возвращает DataFrame."""
    try:
        if file_extension == 'csv':
            delimiter = detect_csv_delimiter(file_path)
            # Пробуем разные кодировки
            encodings = ['utf-8', 'cp1251', 'latin-1', 'iso-8859-1']
            for encoding in encodings:
                try:
                    df = pd.read_csv(file_path, delimiter=delimiter, encoding=encoding)
                    return df
                except UnicodeDecodeError:
                    continue
            # Если ничего не помогло, используем utf-8 с обработкой ошибок
            df = pd.read_csv(file_path, delimiter=delimiter, encoding='utf-8', errors='ignore')
            return df
        elif file_extension == 'xlsx':
            df = pd.read_excel(file_path, engine='openpyxl')
            return df
        elif file_extension == 'xls':
            df = pd.read_excel(file_path, engine='xlrd')
            return df
        elif file_extension == 'pdf':
            df = read_pdf_table(file_path)
            return df
    except Exception as e:
        raise Exception(f"Ошибка при чтении файла: {str(e)}")


def detect_data_types(df):
    """Определяет типы данных для каждого столбца."""
    types = {}
    for col in df.columns:
        col_data = df[col].dropna()
        if len(col_data) == 0:
            types[col] = 'empty'
            continue
        
        # Проверяем, является ли столбец числовым
        if pd.api.types.is_numeric_dtype(df[col]):
            types[col] = 'numeric'
        # Проверяем, является ли столбец датой
        elif pd.api.types.is_datetime64_any_dtype(df[col]):
            types[col] = 'datetime'
        else:
            # Пробуем преобразовать в дату
            try:
                # Подавляем предупреждения о формате даты
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    pd.to_datetime(col_data.head(10), errors='raise', infer_datetime_format=False)
                types[col] = 'datetime'
            except:
                # Проверяем, можно ли преобразовать в число
                try:
                    pd.to_numeric(col_data.head(10), errors='raise')
                    types[col] = 'numeric'
                except:
                    types[col] = 'string'
    
    return types


def calculate_statistics(df, data_types):
    """Вычисляет базовую статистику по данным."""
    stats = {}
    
    for col in df.columns:
        col_stats = {
            'type': data_types.get(col, 'unknown'),
            'unique_count': int(df[col].nunique()),
            'null_count': int(df[col].isna().sum()),
            'total_count': int(len(df[col]))
        }
        
        if data_types.get(col) == 'numeric':
            col_stats['sum'] = float(df[col].sum())
            col_stats['mean'] = float(df[col].mean())
            col_stats['min'] = float(df[col].min())
            col_stats['max'] = float(df[col].max())
        
        stats[col] = col_stats
    
    return stats


def is_good_metric_column(col_name, col_data):
    """Проверяет, подходит ли числовой столбец для визуализации как метрика."""
    # Исключаем столбцы с ключевыми словами, которые обычно не являются метриками
    exclude_keywords = ['year', 'год', 'id', 'index', 'номер', 'number', 'code', 'код', 
                       'номер', 'num', 'idx', 'row', 'строка', 'timestamp', 'time']
    
    col_lower = col_name.lower()
    if any(keyword in col_lower for keyword in exclude_keywords):
        return False
    
    # Исключаем столбцы, где все значения одинаковые
    if col_data.nunique() <= 1:
        return False
    
    # Исключаем столбцы, где значения выглядят как последовательные числа (индексы)
    # Если значения идут подряд от 0 или 1, это скорее всего индекс
    sorted_values = sorted(col_data.dropna().unique())
    if len(sorted_values) > 10:
        # Проверяем, является ли это последовательностью
        is_sequence = all(sorted_values[i] == sorted_values[0] + i for i in range(min(20, len(sorted_values))))
        if is_sequence:
            return False
    
    # Исключаем столбцы, где значения выглядят как годы (например, 2000-2024)
    if col_data.min() >= 1900 and col_data.max() <= 2100 and col_data.nunique() < 150:
        # Если это небольшой диапазон в пределах годов, скорее всего это годы
        return False
    
    return True


def find_year_column(df, data_types):
    """Находит столбец с годами."""
    # Ищем столбцы с ключевыми словами года
    year_keywords = ['year', 'год']
    for col in df.columns:
        if any(keyword in col.lower() for keyword in year_keywords):
            # Проверяем, что это числовой столбец с годами
            if data_types.get(col) == 'numeric':
                col_data = df[col].dropna()
                if len(col_data) > 0 and col_data.min() >= 1900 and col_data.max() <= 2100:
                    return col
    return None


def suggest_charts(df, data_types):
    """Предлагает типы диаграмм на основе данных - создает диаграммы для всех болезней."""
    charts = []
    
    numeric_cols = [col for col, dtype in data_types.items() if dtype == 'numeric']
    string_cols = [col for col, dtype in data_types.items() if dtype == 'string']
    
    # Фильтруем числовые столбцы - исключаем те, что не подходят для визуализации
    good_numeric_cols = []
    for col in numeric_cols:
        if is_good_metric_column(col, df[col]):
            good_numeric_cols.append(col)
    
    # Ищем столбцы, которые могут быть странами
    country_keywords = ['country', 'страна', 'nation', 'state', 'region', 'регион', 'entity', 'location']
    country_cols = [col for col in string_cols 
                   if any(keyword in col.lower() for keyword in country_keywords)]
    
    # Находим столбец с годами
    year_col = find_year_column(df, data_types)
    
    # Создаем диаграммы для ВСЕХ болезней (всех подходящих числовых столбцов) по странам
    if country_cols and good_numeric_cols:
        country_col = country_cols[0]  # Используем первый найденный столбец со странами
        unique_countries = df[country_col].nunique()
        top_limit = min(30, unique_countries)
        
        # Создаем диаграмму для КАЖДОЙ болезни
        for numeric_col in good_numeric_cols:
            charts.append({
                'type': 'bar',
                'category': country_col,
                'value': numeric_col,
                'title': f'{numeric_col} по странам',
                'top_limit': top_limit,
                'year_column': year_col  # Добавляем информацию о столбце с годами
            })
    
    # Bar chart: числовой столбец с категориями (строковыми значениями)
    if string_cols and good_numeric_cols and len(charts) < 3:
        for string_col in string_cols[:3]:
            # Пропускаем столбцы со странами, если уже обработали
            if string_col in country_cols:
                continue
                
            unique_count = df[string_col].nunique()
            # Увеличиваем лимит до 50 для обычных категорий
            if unique_count <= 50:
                for numeric_col in good_numeric_cols[:2]:
                    # Проверяем, нет ли уже такой диаграммы
                    if not any(c['category'] == string_col and c['value'] == numeric_col for c in charts):
                        charts.append({
                            'type': 'bar',
                            'category': string_col,
                            'value': numeric_col,
                            'title': f'{numeric_col} по {string_col}',
                            'top_limit': min(30, unique_count)
                        })
                        if len(charts) >= 3:
                            break
                if len(charts) >= 3:
                    break
    
    return charts  # Возвращаем все диаграммы для всех болезней


@app.route('/')
def index():
    """Главная страница."""
    # Добавляем версию для обхода кэша браузера
    cache_version = random.randint(1000, 9999)
    return render_template('index.html', cache_version=cache_version)


@app.route('/load_file/<path:filename>')
def load_file(filename):
    """Загружает файл по имени из папки mental health."""
    try:
        # Декодируем URL (плюсы становятся пробелами)
        decoded_filename = unquote(filename)
        print(f"DEBUG: Получен filename: {filename}")
        print(f"DEBUG: Декодированное имя: {decoded_filename}")
        
        # Безопасное имя файла
        safe_filename = secure_filename(decoded_filename)
        print(f"DEBUG: Безопасное имя: {safe_filename}")
        
        # Путь к файлу в папке mental health
        mental_health_path = os.path.join('mental health', safe_filename)
        print(f"DEBUG: Путь 1: {mental_health_path}, существует: {os.path.exists(mental_health_path)}")
        
        if not os.path.exists(mental_health_path):
            # Пробуем с оригинальным именем (на случай, если secure_filename изменил его)
            original_path = os.path.join('mental health', decoded_filename)
            print(f"DEBUG: Путь 2: {original_path}, существует: {os.path.exists(original_path)}")
            if os.path.exists(original_path):
                mental_health_path = original_path
                safe_filename = decoded_filename
            else:
                # Пробуем найти файл в папке
                mental_health_dir = 'mental health'
                if os.path.exists(mental_health_dir):
                    files = os.listdir(mental_health_dir)
                    print(f"DEBUG: Файлы в папке: {files}")
                return jsonify({'error': f'Файл не найден. Искали: {safe_filename} и {decoded_filename}'}), 404
        
        # Определяем расширение
        file_extension = safe_filename.rsplit('.', 1)[1].lower() if '.' in safe_filename else ''
        
        if file_extension not in ALLOWED_EXTENSIONS:
            return jsonify({'error': 'Неподдерживаемый формат файла'}), 400
        
        # Читаем файл
        df = read_file(mental_health_path, file_extension)
        
        # Определяем типы данных
        data_types = detect_data_types(df)
        
        # Вычисляем статистику
        statistics = calculate_statistics(df, data_types)
        
        # Предлагаем диаграммы
        suggested_charts = suggest_charts(df, data_types)
        
        # Преобразуем DataFrame в JSON (первые 100 строк)
        df_head = df.head(100)
        
        # Заменяем NaN на None для JSON и преобразуем numpy типы
        data_dict = df_head.to_dict(orient='records')
        for record in data_dict:
            for key, value in record.items():
                if pd.isna(value):
                    record[key] = None
                elif isinstance(value, (pd.Timestamp, datetime)):
                    record[key] = value.isoformat()
                elif isinstance(value, (np.integer, np.int64, np.int32, np.int16, np.int8)):
                    record[key] = int(value)
                elif isinstance(value, (np.floating, np.float64, np.float32, np.float16)):
                    record[key] = float(value)
                elif isinstance(value, np.bool_):
                    record[key] = bool(value)
                elif isinstance(value, (pd.Int64Dtype, pd.Float64Dtype)):
                    record[key] = float(value) if pd.notna(value) else None
        
        # Для диаграмм используем все данные
        full_data_dict = df.to_dict(orient='records')
        for record in full_data_dict:
            for key, value in record.items():
                if pd.isna(value):
                    record[key] = None
                elif isinstance(value, (pd.Timestamp, datetime)):
                    record[key] = value.isoformat()
                elif isinstance(value, (np.integer, np.int64, np.int32, np.int16, np.int8)):
                    record[key] = int(value)
                elif isinstance(value, (np.floating, np.float64, np.float32, np.float16)):
                    record[key] = float(value)
                elif isinstance(value, np.bool_):
                    record[key] = bool(value)
                elif isinstance(value, (pd.Int64Dtype, pd.Float64Dtype)):
                    record[key] = float(value) if pd.notna(value) else None
        
        # Сохраняем полный DataFrame в памяти
        file_id = str(uuid.uuid4())
        data_storage[file_id] = {
            'df': df,
            'full_data': full_data_dict,
            'columns': list(df.columns),
            'data_types': data_types,
            'statistics': statistics,
            'suggested_charts': suggested_charts
        }
        
        result = {
            'columns': list(df.columns),
            'data': data_dict,
            'total_rows': len(df),
            'data_types': data_types,
            'statistics': statistics,
            'suggested_charts': suggested_charts,
            'filename': safe_filename,
            'file_id': file_id
        }
        
        return jsonify(result)
    
    except Exception as e:
        return jsonify({'error': f'Ошибка при загрузке файла: {str(e)}'}), 500


@app.route('/upload', methods=['POST'])
def upload_file():
    """Обрабатывает загрузку файла."""
    if 'file' not in request.files:
        return jsonify({'error': 'Файл не найден'}), 400
    
    file = request.files['file']
    
    if file.filename == '':
        return jsonify({'error': 'Файл не выбран'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'error': 'Неподдерживаемый формат файла. Разрешены: xlsx, xls, csv, pdf'}), 400
    
    try:
        filename = secure_filename(file.filename)
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(file_path)
        
        # Определяем расширение файла
        file_extension = filename.rsplit('.', 1)[1].lower()
        
        # Читаем файл
        df = read_file(file_path, file_extension)
        
        # Определяем типы данных
        data_types = detect_data_types(df)
        
        # Вычисляем статистику
        statistics = calculate_statistics(df, data_types)
        
        # Предлагаем диаграммы
        suggested_charts = suggest_charts(df, data_types)
        
        # Преобразуем DataFrame в JSON (первые 100 строк)
        df_head = df.head(100)
        
        # Заменяем NaN на None для JSON и преобразуем numpy типы
        data_dict = df_head.to_dict(orient='records')
        for record in data_dict:
            for key, value in record.items():
                if pd.isna(value):
                    record[key] = None
                elif isinstance(value, (pd.Timestamp, datetime)):
                    record[key] = value.isoformat()
                elif isinstance(value, (np.integer, np.int64, np.int32, np.int16, np.int8)):
                    record[key] = int(value)
                elif isinstance(value, (np.floating, np.float64, np.float32, np.float16)):
                    record[key] = float(value)
                elif isinstance(value, np.bool_):
                    record[key] = bool(value)
                elif isinstance(value, (pd.Int64Dtype, pd.Float64Dtype)):
                    record[key] = float(value) if pd.notna(value) else None
        
        # Для диаграмм используем все данные, а не только первые 100 строк
        # Преобразуем весь DataFrame для группировки
        full_data_dict = df.to_dict(orient='records')
        for record in full_data_dict:
            for key, value in record.items():
                if pd.isna(value):
                    record[key] = None
                elif isinstance(value, (pd.Timestamp, datetime)):
                    record[key] = value.isoformat()
                elif isinstance(value, (np.integer, np.int64, np.int32, np.int16, np.int8)):
                    record[key] = int(value)
                elif isinstance(value, (np.floating, np.float64, np.float32, np.float16)):
                    record[key] = float(value)
                elif isinstance(value, np.bool_):
                    record[key] = bool(value)
                elif isinstance(value, (pd.Int64Dtype, pd.Float64Dtype)):
                    record[key] = float(value) if pd.notna(value) else None
        
        # Сохраняем полный DataFrame в памяти для пагинации
        file_id = str(uuid.uuid4())
        data_storage[file_id] = {
            'df': df,
            'full_data': full_data_dict,  # Сохраняем все данные для диаграмм
            'columns': list(df.columns),
            'data_types': data_types,
            'statistics': statistics,
            'suggested_charts': suggested_charts
        }
        
        result = {
            'columns': list(df.columns),
            'data': data_dict,
            'total_rows': len(df),
            'data_types': data_types,
            'statistics': statistics,
            'suggested_charts': suggested_charts,
            'filename': filename,
            'file_id': file_id
        }
        
        # Удаляем временный файл
        try:
            os.remove(file_path)
        except:
            pass
        
        return jsonify(result)
    
    except Exception as e:
        return jsonify({'error': f'Ошибка при обработке файла: {str(e)}'}), 500


@app.route('/get_chart_data', methods=['POST'])
def get_chart_data():
    """Возвращает все данные для построения диаграмм."""
    data = request.json
    file_id = data.get('file_id')
    
    if not file_id:
        return jsonify({'error': 'ID файла не указан'}), 400
    
    if file_id not in data_storage:
        return jsonify({'error': 'Данные файла не найдены. Пожалуйста, загрузите файл снова.'}), 404
    
    try:
        stored_data = data_storage[file_id]
        return jsonify({
            'all_data': stored_data.get('full_data', [])
        })
    except Exception as e:
        return jsonify({'error': f'Ошибка при получении данных: {str(e)}'}), 500


@app.route('/get_more_rows', methods=['POST'])
def get_more_rows():
    """Возвращает следующие строки данных."""
    data = request.json
    file_id = data.get('file_id')
    start_row = data.get('start_row', 0)
    count = data.get('count', 100)
    
    if not file_id:
        return jsonify({'error': 'ID файла не указан'}), 400
    
    if file_id not in data_storage:
        return jsonify({'error': 'Данные файла не найдены. Пожалуйста, загрузите файл снова.'}), 404
    
    try:
        stored_data = data_storage[file_id]
        df = stored_data['df']
        
        # Получаем следующие строки
        end_row = min(start_row + count, len(df))
        df_slice = df.iloc[start_row:end_row]
        
        # Преобразуем в JSON
        data_dict = df_slice.to_dict(orient='records')
        for record in data_dict:
            for key, value in record.items():
                if pd.isna(value):
                    record[key] = None
                elif isinstance(value, (pd.Timestamp, datetime)):
                    record[key] = value.isoformat()
                elif isinstance(value, (np.integer, np.int64, np.int32, np.int16, np.int8)):
                    record[key] = int(value)
                elif isinstance(value, (np.floating, np.float64, np.float32, np.float16)):
                    record[key] = float(value)
                elif isinstance(value, np.bool_):
                    record[key] = bool(value)
                elif isinstance(value, (pd.Int64Dtype, pd.Float64Dtype)):
                    record[key] = float(value) if pd.notna(value) else None
        
        return jsonify({
            'data': data_dict,
            'start_row': start_row,
            'end_row': end_row,
            'total_rows': len(df)
        })
    
    except Exception as e:
        return jsonify({'error': f'Ошибка при получении данных: {str(e)}'}), 500


@app.route('/analyze_with_ai', methods=['POST'])
def analyze_with_ai():
    """Анализирует данные таблицы через Яндекс.GPT."""
    try:
        if not YANDEX_GPT_AVAILABLE:
            return jsonify({
                'error': 'Модуль Яндекс.GPT не доступен. Убедитесь, что установлены все зависимости и настроены переменные окружения.'
            }), 503
        
        data = request.get_json()
        
        if not data or 'table_rows' not in data:
            return jsonify({'error': 'Не переданы данные таблицы'}), 400
        
        table_rows = data['table_rows']
        
        if not isinstance(table_rows, list) or len(table_rows) == 0:
            return jsonify({'error': 'Данные таблицы должны быть непустым массивом'}), 400
        
        # Получаем выбранную модель (по умолчанию yandexgpt)
        model = data.get('model', 'yandexgpt')
        if model not in ['yandexgpt', 'yandexgpt-lite']:
            model = 'yandexgpt'
        
        # Получаем клиент Яндекс.GPT
        gpt_client = get_yandex_gpt_client()
        
        if not gpt_client:
            return jsonify({
                'error': 'Яндекс.GPT не настроен. Установите переменные окружения YANDEX_GPT_API_KEY и YANDEX_FOLDER_ID.'
            }), 503
        
        # Анализируем данные с выбранной моделью
        analysis_result = gpt_client.analyze_table_data(table_rows, max_rows=15, model=model)
        
        return jsonify({
            'analysis': analysis_result,
            'success': True
        })
    
    except Exception as e:
        return jsonify({
            'error': f'Ошибка при анализе данных: {str(e)}',
            'success': False
        }), 500


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
