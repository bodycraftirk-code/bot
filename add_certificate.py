#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Скрипт для добавления российского корневого сертификата в certifi."""

import urllib.request
import certifi
import ssl

def add_russian_cert():
    """Добавляет российский корневой сертификат в файл certifi."""
    cert_file = certifi.where()
    cert_url = "https://gu-st.ru/content/lending/russian_trusted_root_ca_pem.crt"
    
    print(f"Путь к файлу сертификатов: {cert_file}")
    print(f"Загружаем сертификат с: {cert_url}")
    
    try:
        # Загружаем сертификат
        context = ssl._create_unverified_context()
        with urllib.request.urlopen(cert_url, context=context) as response:
            new_cert = response.read().decode('utf-8')
        
        print(f"Сертификат загружен (размер: {len(new_cert)} символов)")
        
        # Читаем существующий файл
        with open(cert_file, 'r', encoding='utf-8') as f:
            existing_certs = f.read()
        
        # Проверяем, не добавлен ли уже этот сертификат
        if 'Russian Trusted Root CA' in existing_certs or 'gu-st.ru' in existing_certs:
            print("Сертификат уже присутствует в файле.")
            return
        
        # Добавляем новый сертификат в конец файла
        with open(cert_file, 'a', encoding='utf-8') as f:
            f.write('\n')
            f.write('# Russian Trusted Root CA\n')
            f.write(new_cert)
            f.write('\n')
        
        print(f"✅ Сертификат успешно добавлен в {cert_file}")
        
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    add_russian_cert()
