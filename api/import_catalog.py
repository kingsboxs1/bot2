"""
Модуль для импорта каталога из Excel файлов
"""
import pandas as pd
import json
import os
from typing import Dict, Any, List, Optional
from pathlib import Path
import time

# МАППИНГ НАЗВАНИЙ СТОЛБЦОВ
COLUMN_MAPPING = {
    'category': ['category', 'категория', 'cat'],
    'brand_name': ['brand_name', 'бренд', 'brand', 'название бренда'],
    'product_name': ['product_name', 'товар', 'product', 'название товара', 'вкус'],
    'product_id': ['product_id', 'id', 'product_id', 'товар_id'],
    'price': ['price', 'цена', 'стоимость'],
    'desc': ['desc', 'description', 'описание', 'desc'],
    'stock': ['stock', 'количество', 'count', 'stock_count', 'кол-во'],
    'strength': ['strength', 'крепость', 'сила', 'strength']
}

def find_column_name(df: pd.DataFrame, possible_names: List[str]) -> Optional[str]:
    """Находит название столбца из списка возможных"""
    for name in possible_names:
        if name in df.columns:
            return name
    return None

def get_next_product_id(catalog: Dict[str, Any]) -> int:
    """Получает следующий доступный ID для товара"""
    max_id = 0
    for category, brands in catalog.items():
        if isinstance(brands, dict):
            for brand_id, brand_data in brands.items():
                if isinstance(brand_data, dict) and 'products' in brand_data:
                    for product in brand_data['products']:
                        if isinstance(product, dict) and 'id' in product:
                            try:
                                product_id = int(product['id'][1:])
                                if product_id > max_id:
                                    max_id = product_id
                            except:
                                continue
    return max_id + 1

def load_or_create_json(filename: str, default_data: Optional[Dict] = None) -> Dict:
    """Загружает JSON файл или создает с данными по умолчанию"""
    if default_data is None:
        default_data = {}
    if os.path.exists(filename):
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                content = f.read().strip()
                if content:
                    return json.loads(content)
                else:
                    return default_data
        except json.JSONDecodeError:
            return default_data
    else:
        return default_data

def save_json(data: Dict, filename: str) -> None:
    """Сохраняет данные в JSON файл"""
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def import_catalog_from_excel(excel_file: str, catalog_file: str = "data/catalog.json", mapping_file: str = "data/brand_mapping.json") -> Dict[str, Any]:
    """
    Импортирует каталог из Excel файла
    
    Args:
        excel_file: Путь к Excel файлу
        catalog_file: Путь к файлу каталога
        mapping_file: Путь к файлу маппинга брендов
        
    Returns:
        Словарь с результатами импорта
    """
    try:
        print("Запуск импорта товаров из Excel...")
        start_time = time.time()

        # Загружаем данные
        catalog = load_or_create_json(catalog_file, {})
        brand_mapping = load_or_create_json(mapping_file, {})

        # Если каталог пустой или содержит только метаданные, очищаем его
        if not catalog or "success" in catalog:
            catalog = {}

        next_id = get_next_product_id(catalog)

        if not os.path.exists(excel_file):
            return {
                "success": False,
                "message": f"Файл {excel_file} не найден!",
                "stats": {}
            }

        # Читаем Excel файл
        df = pd.read_excel(excel_file)

        # Определяем названия столбцов
        column_names = {}
        for key, possible_names in COLUMN_MAPPING.items():
            found_name = find_column_name(df, possible_names)
            if found_name:
                column_names[key] = found_name
            elif key in ['category', 'brand_name', 'product_name', 'price']:
                return {
                    "success": False,
                    "message": f"Не найден обязательный столбец: {key}",
                    "stats": {}
                }

        # Проверяем наличие столбца product_id
        use_id_search = 'product_id' in column_names

        reverse_mapping = {v: k for k, v in brand_mapping.items()}

        # Статистика
        updated_count = 0
        new_products_count = 0
        skipped_products = 0
        errors = []
        changes_details = []

        print("Обрабатываем товары из Excel...")

        for index, row in df.iterrows():
            try:
                category = str(row[column_names['category']]).strip() if pd.notna(row[column_names['category']]) else None
                brand_name = str(row[column_names['brand_name']]).strip() if pd.notna(row[column_names['brand_name']]) else None
                product_name = str(row[column_names['product_name']]).strip() if pd.notna(row[column_names['product_name']]) else None

                if not all([category, brand_name, product_name]):
                    continue

                # Получаем или создаем brand_id
                brand_id = reverse_mapping.get(brand_name)
                if not brand_id:
                    new_brand_number = len(brand_mapping) + 1
                    brand_id = f"brand{new_brand_number:02d}"
                    brand_mapping[brand_id] = brand_name
                    reverse_mapping[brand_name] = brand_id
                    changes_details.append(f"Создан новый бренд: {brand_id} = {brand_name}")

                # Создаем категорию если не существует
                if category not in catalog:
                    catalog[category] = {}
                    changes_details.append(f"Создана новая категория: {category}")

                # Создаем бренд если не существует
                if brand_id not in catalog[category]:
                    strength = 'medium'
                    if 'strength' in column_names and pd.notna(row.get(column_names['strength'])):
                        strength = str(row[column_names['strength']]).strip()
                    
                    # Обрабатываем поле brand_in_reserve для бренда
                    brand_in_reserve = False
                    if 'brand_in_reserve' in df.columns and pd.notna(row.get('brand_in_reserve')):
                        brand_in_reserve_value = str(row['brand_in_reserve']).strip().lower()
                        brand_in_reserve = brand_in_reserve_value in ['true', '1', 'yes', 'да']
                    
                    catalog[category][brand_id] = {
                        "products": [],
                        "in_reserve": brand_in_reserve,
                        "strength": strength
                    }
                    changes_details.append(f"Добавлен бренд {brand_name} в категорию {category}")

                # Проверяем существующий товар
                existing_product = None
                
                if use_id_search and pd.notna(row.get(column_names['product_id'])):
                    # Поиск по ID
                    product_id = str(row[column_names['product_id']]).strip()
                    for cat_key, brands_in_category in catalog.items():
                        for brand_key, brand_data in brands_in_category.items():
                            for p in brand_data.get('products', []):
                                if p.get('id') == product_id:
                                    existing_product = p
                                    # Обновляем категорию и бренд из найденного товара
                                    category = cat_key
                                    brand_id = brand_key
                                    brand_name = brand_mapping.get(brand_key, brand_key)
                                    break
                            if existing_product:
                                break
                        if existing_product:
                            break
                else:
                    # Поиск по названию
                    for p in catalog[category][brand_id]['products']:
                        if p['name'].lower() == product_name.lower():
                            existing_product = p
                            break

                if existing_product:
                    # Обновляем существующий товар
                    changed = False
                    changes_list = []
                    
                    try:
                        new_price = int(row[column_names['price']])
                        if existing_product.get("price") != new_price:
                            old_price = existing_product.get("price", 0)
                            existing_product["price"] = new_price
                            changes_list.append(f"цена изменена: {old_price}₽ → {new_price}₽")
                            changed = True
                    except:
                        errors.append(f"Строка {index + 1}: неверная цена")
                        continue
                    
                    if 'desc' in column_names and pd.notna(row.get(column_names['desc'])):
                        new_desc = str(row[column_names['desc']]).strip()
                        if existing_product.get("desc", "") != new_desc:
                            old_desc = existing_product.get("desc", "")
                            existing_product["desc"] = new_desc
                            changes_list.append(f"описание изменено: '{old_desc[:30]}...' → '{new_desc[:30]}...'")
                            changed = True
                    
                    if 'stock' in column_names and pd.notna(row.get(column_names['stock'])):
                        try:
                            new_stock = int(row[column_names['stock']])
                            if existing_product.get("stock") != new_stock:
                                old_stock = existing_product.get("stock", 0)
                                existing_product["stock"] = new_stock
                                changes_list.append(f"количество изменено: {old_stock} → {new_stock}")
                                changed = True
                        except:
                            errors.append(f"Строка {index + 1}: неверное количество")
                            continue
                    
                    # Авто-установка in_reserve по stock
                    if 'stock' in column_names and pd.notna(row.get(column_names['stock'])):
                        try:
                            s = int(row[column_names['stock']])
                            auto_reserve = (s == 0)
                            if existing_product.get('in_reserve', False) != auto_reserve:
                                old_in_reserve = "в резерве" if existing_product.get("in_reserve", False) else "не в резерве"
                                new_in_reserve_str = "в резерве" if auto_reserve else "не в резерве"
                                existing_product['in_reserve'] = auto_reserve
                                changes_list.append(f"статус резерва изменен: {old_in_reserve} → {new_in_reserve_str}")
                                changed = True
                        except Exception:
                            pass
                    
                    if changed:
                        updated_count += 1
                        changes_details.append(f"Обновлен {product_name} ({brand_name}): {', '.join(changes_list)}")
                    else:
                        skipped_products += 1
                else:
                    # Создаем новый товар
                    try:
                        # Определяем ID для нового товара
                        if use_id_search and pd.notna(row.get(column_names['product_id'])):
                            # Используем ID из Excel
                            new_product_id = str(row[column_names['product_id']]).strip()
                            # Проверяем, не существует ли уже товар с таким ID
                            for cat_key, brands_in_category in catalog.items():
                                for brand_key, brand_data in brands_in_category.items():
                                    for p in brand_data.get('products', []):
                                        if p.get('id') == new_product_id:
                                            errors.append(f"Строка {index + 1}: товар с ID {new_product_id} уже существует")
                                            continue
                        else:
                            # Генерируем новый ID
                            new_product_id = f"p{next_id}"
                            next_id += 1
                        
                        new_product = {
                            "id": new_product_id,
                            "name": product_name,
                            "desc": str(row[column_names['desc']]).strip() if 'desc' in column_names and pd.notna(row.get(column_names['desc'])) else '',
                            "price": int(row[column_names['price']]),
                            "category_key": category,
                            "brand_name": brand_name,
                            "brand_key": brand_id
                        }
                        
                        if 'stock' in column_names and pd.notna(row.get(column_names['stock'])):
                            new_product["stock"] = int(row[column_names['stock']])
                        
                        # Авто-установка in_reserve по stock
                        stock_val = new_product.get('stock', 0)
                        new_product['in_reserve'] = (int(stock_val) == 0)
                        
                        catalog[category][brand_id]['products'].append(new_product)
                        new_products_count += 1
                        
                        # Формируем детали нового товара
                        stock_info = f", количество: {new_product.get('stock', 0)}" if 'stock' in new_product else ""
                        desc_info = f", описание: '{new_product['desc'][:30]}...'" if new_product.get('desc') else ""
                        reserve_info = ", в резерве" if new_product.get('in_reserve', False) else ""
                        
                        changes_details.append(f"Добавлен {product_name} ({brand_name}): новый товар за {new_product['price']}₽{stock_info}{desc_info}{reserve_info}")
                        
                        # Увеличиваем счетчик только если генерировали новый ID
                        if not use_id_search or not pd.notna(row.get(column_names['product_id'])):
                            next_id += 1
                    except Exception as e:
                        errors.append(f"Строка {index + 1}: ошибка создания товара - {str(e)}")
                        continue
            except Exception as e:
                errors.append(f"Строка {index + 1}: общая ошибка - {str(e)}")
                continue

        # Сохраняем обновленный каталог и маппинг
        save_json(catalog, catalog_file)
        save_json(brand_mapping, mapping_file)

        # Вычисляем время обработки
        end_time = time.time()
        processing_time = round(end_time - start_time, 2)
        
        # Получаем размер файла
        file_size = os.path.getsize(excel_file)
        file_size_mb = round(file_size / (1024 * 1024), 2)

        # Формируем результат
        result = {
            "success": True,
            "message": "Импорт завершен успешно!",
            "stats": {
                "new_products": new_products_count,
                "updated_products": updated_count,
                "skipped_products": skipped_products,
                "next_id": next_id,
                "processed_rows": len(df),
                "processing_time": processing_time,
                "file_size_mb": file_size_mb,
                "errors_count": len(errors)
            },
            "changes_details": changes_details[:50],  # Ограничиваем количество деталей
            "errors": errors[:20]  # Ограничиваем количество ошибок
        }

        print("\nИмпорт завершен!")
        print(f"Добавлено новых товаров: {new_products_count}")
        print(f"Обновлено существующих: {updated_count}")
        print(f"Пропущено (без изменений): {skipped_products}")
        print(f"Следующий ID: p{next_id}")

        return result

    except Exception as e:
        return {
            "success": False,
            "message": f"Ошибка при импорте: {e}",
            "stats": {}
        }


if __name__ == "__main__":
    # Тестирование функции
    result = import_catalog_from_excel(
        excel_file='catalog_export (43).xlsx',
        catalog_file='data/catalog.json',
        mapping_file='data/brand_mapping.json'
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
