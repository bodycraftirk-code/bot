"""
Утилита для просмотра содержимого базы данных списков.
"""

import sqlite3
from datetime import datetime
from pathlib import Path
from db_manager import DatabaseManager
from lists import DiaryListType


def view_database(db_path: str = "bot_lists.db"):
    """
    Выводит содержимое базы данных в читаемом формате.
    
    Args:
        db_path: Путь к файлу базы данных
    """
    if not Path(db_path).exists():
        print(f"❌ База данных {db_path} не найдена.")
        return
    
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    try:
        # Получаем общую статистику
        cursor.execute("SELECT COUNT(*) as total FROM list_items")
        total = cursor.fetchone()["total"]
        
        cursor.execute("SELECT COUNT(DISTINCT chat_id) as users FROM list_items")
        users_count = cursor.fetchone()["users"]
        
        print("=" * 80)
        print(f"📊 СТАТИСТИКА БАЗЫ ДАННЫХ: {db_path}")
        print("=" * 80)
        print(f"Всего записей: {total}")
        print(f"Уникальных пользователей: {users_count}")
        print()
        
        if total == 0:
            print("База данных пуста.")
            return
        
        # Группируем по пользователям
        cursor.execute("""
            SELECT chat_id, COUNT(*) as count
            FROM list_items
            GROUP BY chat_id
            ORDER BY count DESC
        """)
        
        users = cursor.fetchall()
        
        for user_row in users:
            chat_id = user_row["chat_id"]
            items_count = user_row["count"]
            
            print("=" * 80)
            print(f"👤 ПОЛЬЗОВАТЕЛЬ: chat_id = {chat_id} ({items_count} записей)")
            print("=" * 80)
            
            # Группируем по спискам для этого пользователя
            cursor.execute("""
                SELECT list_code, COUNT(*) as count
                FROM list_items
                WHERE chat_id = ?
                GROUP BY list_code
                ORDER BY count DESC
            """, (chat_id,))
            
            lists = cursor.fetchall()
            
            for list_row in lists:
                list_code = list_row["list_code"]
                count = list_row["count"]
                
                # Получаем название списка
                list_type = DiaryListType.get_by_code(list_code)
                list_name = list_type.display_name if list_type else list_code
                
                print(f"\n📋 {list_name} ({list_code}) - {count} записей")
                print("-" * 80)
                
                # Получаем все записи этого списка
                cursor.execute("""
                    SELECT id, text, timestamp, created_at
                    FROM list_items
                    WHERE chat_id = ? AND list_code = ?
                    ORDER BY timestamp DESC
                """, (chat_id, list_code))
                
                items = cursor.fetchall()
                
                for i, item in enumerate(items, 1):
                    item_text = item["text"]
                    timestamp = item["timestamp"]
                    
                    # Ограничиваем длину текста для читаемости
                    if len(item_text) > 60:
                        display_text = item_text[:60] + "..."
                    else:
                        display_text = item_text
                    
                    # Парсим timestamp
                    try:
                        dt = datetime.fromisoformat(timestamp)
                        time_str = dt.strftime("%Y-%m-%d %H:%M:%S")
                    except:
                        time_str = timestamp
                    
                    print(f"  {i}. {display_text}")
                    print(f"     ID: {item['id'][:8]}... | Время: {time_str}")
            
            print()
        
        print("=" * 80)
        print("✅ Просмотр завершен.")
        print("=" * 80)
        
    except Exception as e:
        print(f"❌ Ошибка при чтении базы данных: {e}")
    finally:
        conn.close()


def export_to_text(db_path: str = "bot_lists.db", output_file: str = "db_export.txt"):
    """
    Экспортирует содержимое базы данных в текстовый файл.
    
    Args:
        db_path: Путь к файлу базы данных
        output_file: Путь к выходному файлу
    """
    if not Path(db_path).exists():
        print(f"❌ База данных {db_path} не найдена.")
        return
    
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    try:
        with open(output_file, "w", encoding="utf-8") as f:
            # Получаем общую статистику
            cursor.execute("SELECT COUNT(*) as total FROM list_items")
            total = cursor.fetchone()["total"]
            
            cursor.execute("SELECT COUNT(DISTINCT chat_id) as users FROM list_items")
            users_count = cursor.fetchone()["users"]
            
            f.write("=" * 80 + "\n")
            f.write(f"📊 СТАТИСТИКА БАЗЫ ДАННЫХ: {db_path}\n")
            f.write("=" * 80 + "\n")
            f.write(f"Всего записей: {total}\n")
            f.write(f"Уникальных пользователей: {users_count}\n")
            f.write("\n")
            
            if total == 0:
                f.write("База данных пуста.\n")
                return
            
            # Группируем по пользователям
            cursor.execute("""
                SELECT chat_id, COUNT(*) as count
                FROM list_items
                GROUP BY chat_id
                ORDER BY count DESC
            """)
            
            users = cursor.fetchall()
            
            for user_row in users:
                chat_id = user_row["chat_id"]
                items_count = user_row["count"]
                
                f.write("=" * 80 + "\n")
                f.write(f"👤 ПОЛЬЗОВАТЕЛЬ: chat_id = {chat_id} ({items_count} записей)\n")
                f.write("=" * 80 + "\n")
                
                # Группируем по спискам для этого пользователя
                cursor.execute("""
                    SELECT list_code, COUNT(*) as count
                    FROM list_items
                    WHERE chat_id = ?
                    GROUP BY list_code
                    ORDER BY count DESC
                """, (chat_id,))
                
                lists = cursor.fetchall()
                
                for list_row in lists:
                    list_code = list_row["list_code"]
                    count = list_row["count"]
                    
                    # Получаем название списка
                    list_type = DiaryListType.get_by_code(list_code)
                    list_name = list_type.display_name if list_type else list_code
                    
                    f.write(f"\n📋 {list_name} ({list_code}) - {count} записей\n")
                    f.write("-" * 80 + "\n")
                    
                    # Получаем все записи этого списка
                    cursor.execute("""
                        SELECT id, text, timestamp, created_at
                        FROM list_items
                        WHERE chat_id = ? AND list_code = ?
                        ORDER BY timestamp DESC
                    """, (chat_id, list_code))
                    
                    items = cursor.fetchall()
                    
                    for i, item in enumerate(items, 1):
                        item_text = item["text"]
                        timestamp = item["timestamp"]
                        
                        # Парсим timestamp
                        try:
                            dt = datetime.fromisoformat(timestamp)
                            time_str = dt.strftime("%Y-%m-%d %H:%M:%S")
                        except:
                            time_str = timestamp
                        
                        f.write(f"  {i}. {item_text}\n")
                        f.write(f"     ID: {item['id']} | Время: {time_str}\n")
                        f.write("\n")
                
                f.write("\n")
            
            f.write("=" * 80 + "\n")
            f.write("✅ Экспорт завершен.\n")
            f.write("=" * 80 + "\n")
        
        print(f"✅ Данные экспортированы в файл: {output_file}")
        
    except Exception as e:
        print(f"❌ Ошибка при экспорте: {e}")
    finally:
        conn.close()


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "export":
        # Экспорт в файл
        output_file = sys.argv[2] if len(sys.argv) > 2 else "db_export.txt"
        export_to_text(output_file=output_file)
    else:
        # Просмотр в консоли
        view_database()
