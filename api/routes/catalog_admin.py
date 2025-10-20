from fastapi import APIRouter, HTTPException, UploadFile, File, Form, Query
from fastapi.responses import FileResponse
from typing import Optional
import json
import uuid
import shutil
import tempfile
import os
import pandas as pd
import time
from datetime import datetime
from pathlib import Path
from collections import defaultdict
from utils.json_utils import JSONManager

router = APIRouter(prefix="/api/catalog/admin", tags=["catalog-admin"])
json_manager = JSONManager()

def get_next_brand_id():
    """Получает следующий доступный brand ID"""
    try:
        brand_mapping = json_manager.load_json("brand_mapping.json")
        
        # Ищем максимальный номер brand
        max_num = 0
        for brand_id in brand_mapping.keys():
            if brand_id.startswith("brand") and brand_id[5:].isdigit():
                num = int(brand_id[5:])
                if num > max_num:
                    max_num = num
        
        return f"brand{max_num + 1:02d}"
    except:
        return "brand01"

def transliterate_cyrillic(text: str) -> str:
    """Транслитерация кириллицы в латиницу"""
    cyrillic_to_latin = {
        'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'yo',
        'ж': 'zh', 'з': 'z', 'и': 'i', 'й': 'y', 'к': 'k', 'л': 'l', 'м': 'm',
        'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's', 'т': 't', 'у': 'u',
        'ф': 'f', 'х': 'h', 'ц': 'ts', 'ч': 'ch', 'ш': 'sh', 'щ': 'sch',
        'ъ': '', 'ы': 'y', 'ь': '', 'э': 'e', 'ю': 'yu', 'я': 'ya',
        'А': 'A', 'Б': 'B', 'В': 'V', 'Г': 'G', 'Д': 'D', 'Е': 'E', 'Ё': 'Yo',
        'Ж': 'Zh', 'З': 'Z', 'И': 'I', 'Й': 'Y', 'К': 'K', 'Л': 'L', 'М': 'M',
        'Н': 'N', 'О': 'O', 'П': 'P', 'Р': 'R', 'С': 'S', 'Т': 'T', 'У': 'U',
        'Ф': 'F', 'Х': 'H', 'Ц': 'Ts', 'Ч': 'Ch', 'Ш': 'Sh', 'Щ': 'Sch',
        'Ъ': '', 'Ы': 'Y', 'Ь': '', 'Э': 'E', 'Ю': 'Yu', 'Я': 'Ya'
    }
    
    result = ""
    for char in text:
        if char in cyrillic_to_latin:
            result += cyrillic_to_latin[char]
        elif char.isalnum():
            result += char
        elif char == ' ':
            result += '_'
        else:
            result += '_'
    
    return result.lower()

@router.post("/brands", response_model=dict)
async def create_brand(
    name: str = Form(...),
    description: str = Form(None),
    category_id: str = Form(...),
    strength: str = Form(None),
    image_url: str = Form(None)
):
    """Создание нового бренда с автоматическим ID"""
    try:
        # Загружаем данные
        catalog = json_manager.load_json("catalog.json")
        brand_mapping = json_manager.load_json("brand_mapping.json")
        
        # Получаем следующий brand ID
        brand_id = get_next_brand_id()
        
        # Добавляем в brand_mapping
        brand_mapping[brand_id] = name
        json_manager.save_json("brand_mapping.json", brand_mapping)
        
        # Создаем структуру бренда
        brand_data = {
            "name": name,
            "description": description or f"Бренд {name}",
            "strength": strength,
            "image_url": image_url or "/static/images/brands/placeholder.svg",
            "products": []
        }
        
        # Добавляем в каталог
        if category_id not in catalog:
            catalog[category_id] = {}
        
        catalog[category_id][brand_id] = brand_data
        
        # Сохраняем каталог
        success = json_manager.save_json("catalog.json", catalog)
        
        if success:
            return {
                "success": True,
                "message": f"Бренд '{name}' успешно создан с ID {brand_id}",
                "brand_id": brand_id
            }
        else:
            raise HTTPException(status_code=500, detail="Ошибка сохранения каталога")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка создания бренда: {str(e)}")

@router.post("/categories", response_model=dict)
async def create_category(
    name: str = Form(...),
    description: str = Form(None),
    icon: str = Form("📦")
):
    """Создание новой категории с автоматическим ID"""
    try:
        # Загружаем данные
        catalog = json_manager.load_json("catalog.json")
        category_mapping = json_manager.load_json("category_mapping.json")
        
        # Генерируем ID категории из названия
        category_id = transliterate_cyrillic(name)
        
        # Проверяем, не существует ли уже такая категория
        if category_id in catalog:
            raise HTTPException(status_code=400, detail="Категория с таким именем уже существует")
        
        # Добавляем в category_mapping
        category_mapping[category_id] = name
        json_manager.save_json("category_mapping.json", category_mapping)
        
        # Создаем пустую категорию
        catalog[category_id] = {}
        
        # Сохраняем каталог
        success = json_manager.save_json("catalog.json", catalog)
        
        if success:
            return {
                "success": True,
                "message": f"Категория '{name}' успешно создана с ID {category_id}",
                "category_id": category_id
            }
        else:
            raise HTTPException(status_code=500, detail="Ошибка сохранения каталога")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка создания категории: {str(e)}")

@router.put("/brands/{brand_id}", response_model=dict)
async def update_brand(
    brand_id: str,
    name: str = Form(None),
    description: str = Form(None),
    strength: str = Form(None),
    image_url: str = Form(None)
):
    """Обновление бренда"""
    try:
        # Загружаем данные
        catalog = json_manager.load_json("catalog.json")
        brand_mapping = json_manager.load_json("brand_mapping.json")
        
        # Ищем бренд в каталоге
        brand_found = False
        for category_name, category_data in catalog.items():
            if isinstance(category_data, dict) and brand_id in category_data:
                brand_data = category_data[brand_id]
                
                # Обновляем поля
                if name is not None:
                    brand_data["name"] = name
                    # Обновляем маппинг
                    brand_mapping[brand_id] = name
                    json_manager.save_json("brand_mapping.json", brand_mapping)
                
                if description is not None:
                    brand_data["description"] = description
                
                if strength is not None:
                    brand_data["strength"] = strength
                
                if image_url is not None:
                    brand_data["image_url"] = image_url
                
                brand_found = True
                break
        
        if not brand_found:
            raise HTTPException(status_code=404, detail="Бренд не найден")
        
        # Сохраняем каталог
        success = json_manager.save_json("catalog.json", catalog)
        
        if success:
            return {
                "success": True,
                "message": "Бренд успешно обновлен"
            }
        else:
            raise HTTPException(status_code=500, detail="Ошибка сохранения каталога")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка обновления бренда: {str(e)}")

@router.put("/categories/{category_id}", response_model=dict)
async def update_category(
    category_id: str,
    name: str = Form(None),
    description: str = Form(None),
    icon: str = Form(None)
):
    """Обновление категории"""
    try:
        # Декодируем category_id из URL
        import urllib.parse
        decoded_category_id = urllib.parse.unquote(category_id)
        
        # Загружаем данные
        catalog = json_manager.load_json("catalog.json")
        category_mapping = json_manager.load_json("category_mapping.json")
        
        # Ищем категорию
        actual_category_id = None
        if decoded_category_id in catalog:
            actual_category_id = decoded_category_id
        else:
            # Ищем по маппингу
            for tech_id, display_name in category_mapping.items():
                if display_name == decoded_category_id or tech_id == decoded_category_id:
                    actual_category_id = tech_id
                    break
        
        if not actual_category_id or actual_category_id not in catalog:
            raise HTTPException(status_code=404, detail="Категория не найдена")
        
        # Переименовываем категорию если нужно
        if name is not None and name != actual_category_id:
            new_category_id = transliterate_cyrillic(name)
            
            if new_category_id in catalog:
                raise HTTPException(status_code=400, detail="Категория с таким именем уже существует")
            
            # Копируем данные категории
            catalog[new_category_id] = catalog[actual_category_id]
            del catalog[actual_category_id]
            
            # Обновляем маппинг
            if actual_category_id in category_mapping:
                del category_mapping[actual_category_id]
            category_mapping[new_category_id] = name
            json_manager.save_json("category_mapping.json", category_mapping)
            
            actual_category_id = new_category_id
        
        # Сохраняем каталог
        success = json_manager.save_json("catalog.json", catalog)
        
        if success:
            return {
                "success": True,
                "message": f"Категория успешно обновлена"
            }
        else:
            raise HTTPException(status_code=500, detail="Ошибка сохранения категории")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка обновления категории: {str(e)}")

@router.post("/upload-image", response_model=dict)
async def upload_image(file: UploadFile = File(...)):
    """Загрузка изображения"""
    try:
        # Проверяем тип файла
        if not file.content_type.startswith('image/'):
            raise HTTPException(status_code=400, detail="Файл должен быть изображением")
        
        # Создаем директорию для изображений
        upload_dir = Path("webapp/images/brands")
        upload_dir.mkdir(parents=True, exist_ok=True)
        
        # Генерируем уникальное имя файла
        file_extension = file.filename.split('.')[-1] if '.' in file.filename else 'jpg'
        filename = f"{uuid.uuid4()}.{file_extension}"
        filepath = upload_dir / filename
        
        # Сохраняем файл
        with open(filepath, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        # Возвращаем URL изображения
        image_url = f"/static/images/brands/{filename}"
        
        return {
            "success": True,
            "message": "Изображение успешно загружено",
            "image_url": image_url
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка загрузки изображения: {str(e)}")

@router.put("/brands/{brand_id}/image", response_model=dict)
async def update_brand_image(brand_id: str, image_url: str = Form(...)):
    """Обновление изображения бренда"""
    try:
        # Загружаем каталог
        catalog = json_manager.load_json("catalog.json")
        
        # Ищем бренд в каталоге
        brand_found = False
        for category_name, category_data in catalog.items():
            if isinstance(category_data, dict) and brand_id in category_data:
                # Обновляем URL изображения
                category_data[brand_id]["image_url"] = image_url
                brand_found = True
                break
        
        if not brand_found:
            raise HTTPException(status_code=404, detail="Бренд не найден")
        
        # Сохраняем обновленный каталог
        success = json_manager.save_json("catalog.json", catalog)
        
        if success:
            return {
                "success": True,
                "message": "Изображение бренда успешно обновлено"
            }
        else:
            raise HTTPException(status_code=500, detail="Ошибка сохранения каталога")
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка обновления изображения: {str(e)}")

@router.post("/products", response_model=dict)
async def create_product(
    name: str = Form(...),
    description: str = Form(...),
    price: float = Form(...),
    stock: int = Form(0),
    category_id: str = Form(...),
    brand_id: str = Form(...),
    flavor: str = Form(None),
    strength: str = Form(None),
    volume: str = Form(None),
    pg_vg: str = Form(None)
):
    """Создание нового товара"""
    try:
        # Загружаем каталог
        catalog = json_manager.load_json("catalog.json")
        
        # Проверяем существование категории и бренда
        if category_id not in catalog:
            raise HTTPException(status_code=404, detail="Категория не найдена")
        
        if brand_id not in catalog[category_id]:
            raise HTTPException(status_code=404, detail="Бренд не найден")
        
        # Генерируем ID товара
        product_id = f"p{uuid.uuid4().hex[:8]}"
        
        # Создаем товар
        product = {
            "id": product_id,
            "name": name,
            "desc": description,
            "price": price,
            "stock": stock,
            "flavor": flavor,
            "strength": strength,
            "volume": volume,
            "pg_vg": pg_vg
        }
        
        # Добавляем товар в каталог
        if "products" not in catalog[category_id][brand_id]:
            catalog[category_id][brand_id]["products"] = []
        
        catalog[category_id][brand_id]["products"].append(product)
        
        # Сохраняем каталог
        success = json_manager.save_json("catalog.json", catalog)
        
        if success:
            return {
                "success": True,
                "message": f"Товар '{name}' успешно создан",
                "product_id": product_id
            }
        else:
            raise HTTPException(status_code=500, detail="Ошибка сохранения каталога")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка создания товара: {str(e)}")

@router.put("/products/{product_id}", response_model=dict)
async def update_product(
    product_id: str,
    name: str = Form(None),
    description: str = Form(None),
    price: float = Form(None),
    stock: int = Form(None),
    category_id: str = Form(None),
    brand_id: str = Form(None),
    flavor: str = Form(None),
    strength: str = Form(None),
    volume: str = Form(None),
    pg_vg: str = Form(None)
):
    """Обновление товара"""
    try:
        # Загружаем каталог
        catalog = json_manager.load_json("catalog.json")
        
        # Ищем товар в каталоге
        product_found = False
        for category_name, category_data in catalog.items():
            if isinstance(category_data, dict):
                for brand_id_key, brand_data in category_data.items():
                    if isinstance(brand_data, dict) and 'products' in brand_data:
                        for product in brand_data['products']:
                            if product.get('id') == product_id:
                                # Обновляем товар
                                if name is not None:
                                    product['name'] = name
                                if description is not None:
                                    product['desc'] = description
                                if price is not None:
                                    product['price'] = price
                                if stock is not None:
                                    product['stock'] = stock
                                if flavor is not None:
                                    product['flavor'] = flavor
                                if strength is not None:
                                    product['strength'] = strength
                                if volume is not None:
                                    product['volume'] = volume
                                if pg_vg is not None:
                                    product['pg_vg'] = pg_vg
                                
                                product_found = True
                                break
                        if product_found:
                            break
                if product_found:
                    break
        
        if not product_found:
            raise HTTPException(status_code=404, detail="Товар не найден")
        
        # Сохраняем каталог
        success = json_manager.save_json("catalog.json", catalog)
        
        if success:
            return {
                "success": True,
                "message": "Товар успешно обновлен"
            }
        else:
            raise HTTPException(status_code=500, detail="Ошибка сохранения товара")
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка обновления товара: {str(e)}")

@router.get("/export")
async def export_catalog(format: str = Query(..., description="Формат экспорта: json или excel")):
    """Экспорт каталога в JSON или Excel (как в bot.py)"""
    try:
        # Загружаем каталог в оригинальной структуре
        catalog = json_manager.load_json("catalog.json")
        brand_mapping = json_manager.load_json("brand_mapping.json")
        category_mapping = json_manager.load_json("category_mapping.json")
        
        if format.lower() == "json":
            return await export_catalog_to_json(catalog, brand_mapping, category_mapping)
        elif format.lower() == "excel":
            return await export_catalog_to_excel(catalog, brand_mapping, category_mapping)
        else:
            raise HTTPException(status_code=400, detail="Неподдерживаемый формат. Используйте 'json' или 'excel'")
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка экспорта: {str(e)}")

async def export_catalog_to_json(catalog, brand_mapping, category_mapping):
    """Экспорт каталога в JSON формат"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"catalog_export_{timestamp}.json"
    
    # Подготавливаем данные для экспорта
    export_data = {
        "catalog": catalog,
        "brand_mapping": brand_mapping,
        "category_mapping": category_mapping,
        "exported_at": datetime.now().isoformat()
    }

    # Создаем временный файл
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as temp_file:
        json.dump(export_data, temp_file, ensure_ascii=False, indent=2)
        temp_file_path = temp_file.name
    
    # Возвращаем файл для скачивания
    return FileResponse(
        path=temp_file_path,
        filename=filename,
        media_type='application/json',
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )
            
async def export_catalog_to_excel(catalog, brand_mapping, category_mapping):
    """Экспорт каталога в Excel формат (как в bot.py)"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"catalog_export_{timestamp}.xlsx"
    
    # Создаем список для данных
    catalog_data = []
    
    # Проходим по всем категориям, брендам и товарам
    for category_key, brands in catalog.items():
        for brand_key, brand_data in brands.items():
            brand_name = brand_mapping.get(brand_key, brand_key)
            strength = brand_data.get("strength", "medium")
            brand_in_reserve = "True" if brand_data.get('in_reserve', False) else "False"
            
            for product in brand_data.get("products", []):
                # Преобразуем булевы значения в строки для корректного отображения в Excel
                in_reserve = "True" if product.get('in_reserve', False) else "False"
                
                catalog_data.append({
                    'product_id': product.get('id', ''),
                    'category': category_key,
                    'brand_name': brand_name,
                    'product_name': product.get('name', ''),
                    'price': product.get('price', 0),
                    'desc': product.get('desc', ''),
                    'stock': product.get('stock', 0),
                    'strength': strength,
                    'in_reserve': in_reserve,
                    'brand_in_reserve': brand_in_reserve,
                    'flavor': product.get('flavor', ''),
                    'volume': product.get('volume', ''),
                    'pg_vg': product.get('pg_vg', '')
                })
    
    # Создаем DataFrame
    df = pd.DataFrame(catalog_data)
    
    # Сортируем по ID товара, категории, бренду и названию товара
    if not df.empty:
        df = df.sort_values(['product_id', 'category', 'brand_name', 'product_name'])
    
    # Создаем временный файл
    with tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as temp_file:
        temp_file_path = temp_file.name
    
    # Сохраняем в Excel
    df.to_excel(temp_file_path, index=False)
    
    # Возвращаем Excel файл для скачивания
    return FileResponse(
        path=temp_file_path,
        filename=filename,
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@router.post("/import")
async def import_catalog(file: UploadFile = File(...), format: str = Form(...)):
    """Импорт каталога из JSON или Excel (как в bot.py)"""
    try:
        # Создаем резервную копию
        current_catalog = json_manager.load_json("catalog.json")
        json_manager.save_json("catalog_backup.json", current_catalog)
        
        # Читаем файл
        content = await file.read()
        
        if format.lower() == "json":
            return await import_catalog_from_json(content)
        elif format.lower() == "excel":
            return await import_catalog_from_excel(content)
        else:
            raise HTTPException(status_code=400, detail="Неподдерживаемый формат. Используйте 'json' или 'excel'")

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка импорта: {str(e)}")

async def import_catalog_from_json(content):
    """Импорт каталога из JSON"""
    import_data = json.loads(content.decode('utf-8'))
    
    # Обновляем данные
    if "catalog" in import_data:
        json_manager.save_json("catalog.json", import_data["catalog"])
    
    if "brand_mapping" in import_data:
        json_manager.save_json("brand_mapping.json", import_data["brand_mapping"])
    
    if "category_mapping" in import_data:
        json_manager.save_json("category_mapping.json", import_data["category_mapping"])
    
    return {
        "success": True,
        "message": "Каталог успешно импортирован из JSON"
    }

async def import_catalog_from_excel(content):
    """Импорт каталога из Excel (как в bot.py)"""
    start_time = time.time()
    
    # Сохраняем содержимое во временный файл
    with tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as temp_file:
        temp_file.write(content)
        temp_file_path = temp_file.name
    
    try:
        # Загружаем данные из Excel
        df = pd.read_excel(temp_file_path)
        
        # Проверяем обязательные столбцы
        required_columns = ['category', 'brand_name', 'product_name', 'price']
        missing_columns = [col for col in required_columns if col not in df.columns]
        
        if missing_columns:
            return {
                "success": False,
                "message": f"В файле отсутствуют обязательные столбцы: {', '.join(missing_columns)}"
            }
        
        # Проверяем наличие столбца product_id
        use_id_search = 'product_id' in df.columns
        
        # Загружаем текущий каталог и маппинг брендов
        catalog = json_manager.load_json("catalog.json")
        brand_mapping = json_manager.load_json("brand_mapping.json")
        reverse_mapping = {v: k for k, v in brand_mapping.items()}
        
        # Получаем следующий ID для новых товаров
        next_id = get_next_product_id_from_catalog(catalog)
        
        updated_count = 0
        moved_count = 0
        new_products_count = 0
        skipped_products = 0
        errors = []
        changes_details = []
        
        # Обрабатываем каждую строку
        for index, row in df.iterrows():
            try:
                category = str(row['category']).strip() if pd.notna(row['category']) else None
                brand_name = str(row['brand_name']).strip() if pd.notna(row['brand_name']) else None
                product_name = str(row['product_name']).strip() if pd.notna(row['product_name']) else None
                
                if not all([category, brand_name, product_name]):
                    errors.append(f"Строка {index + 1}: пропущены обязательные поля")
                    continue
                
                # Получаем или создаем brand_id
                brand_id = reverse_mapping.get(brand_name)
                if not brand_id:
                    new_brand_number = len(brand_mapping) + 1
                    brand_id = f"brand{new_brand_number:02d}"
                    brand_mapping[brand_id] = brand_name
                    reverse_mapping[brand_name] = brand_id
                    changes_details.append(f"🏷️ Создан новый бренд: {brand_name}")
                
                # Создаем категорию если не существует
                if category not in catalog:
                    catalog[category] = {}
                    changes_details.append(f"📁 Создана новая категория: {category}")
                
                # Создаем бренд если не существует
                if brand_id not in catalog[category]:
                    strength = 'medium'
                    if 'strength' in df.columns and pd.notna(row.get('strength')):
                        strength = str(row['strength']).strip()
                    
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
                    changes_details.append(f"🏷️ Добавлен бренд {brand_name} в категорию {category}")
                else:
                    # Обновляем существующий бренд, если есть поле brand_in_reserve
                    if 'brand_in_reserve' in df.columns and pd.notna(row.get('brand_in_reserve')):
                        brand_in_reserve_value = str(row['brand_in_reserve']).strip().lower()
                        new_brand_in_reserve = brand_in_reserve_value in ['true', '1', 'yes', 'да']
                        old_brand_in_reserve = catalog[category][brand_id].get("in_reserve", False)
                        
                        if old_brand_in_reserve != new_brand_in_reserve:
                            catalog[category][brand_id]["in_reserve"] = new_brand_in_reserve
                            old_status = "в резерве" if old_brand_in_reserve else "не в резерве"
                            new_status = "в резерве" if new_brand_in_reserve else "не в резерве"
                            changes_details.append(f"🏷️ Бренд {brand_name}: статус резерва изменен: {old_status} → {new_status}")
                
                # Проверяем существующий товар
                existing_product = None
                old_category = None
                old_brand_id = None
                old_brand_name = None
                
                if use_id_search and pd.notna(row.get('product_id')):
                    # Поиск по ID с возможностью перемещения
                    product_id = str(row['product_id']).strip()
                    for cat_key, brands_in_category in catalog.items():
                        for brand_key, brand_data in brands_in_category.items():
                            if isinstance(brand_data, dict) and 'products' in brand_data:
                                for product in brand_data['products']:
                                    if product.get('id') == product_id:
                                        existing_product = product
                                        old_category = cat_key
                                        old_brand_id = brand_key
                                        old_brand_name = brand_mapping.get(brand_key, brand_key)
                                        break
                            if existing_product:
                                break
                        if existing_product:
                            break
                else:
                    # Поиск по названию товара в том же бренде
                    if brand_id in catalog.get(category, {}):
                        brand_data = catalog[category][brand_id]
                        if isinstance(brand_data, dict) and 'products' in brand_data:
                            for product in brand_data['products']:
                                if product.get('name') == product_name:
                                    existing_product = product
                                    old_category = category
                                    old_brand_id = brand_id
                                    old_brand_name = brand_mapping.get(brand_id, brand_id)
                                    break
                
                # Обрабатываем товар
                if existing_product:
                    # Проверяем, нужно ли переместить товар
                    if old_category != category or old_brand_id != brand_id:
                        # Перемещаем товар
                        catalog[old_category][old_brand_id]['products'].remove(existing_product)
                        catalog[category][brand_id]['products'].append(existing_product)
                        moved_count += 1
                        changes_details.append(f"📦 Товар '{product_name}' перемещен: {old_category}/{old_brand_name} → {category}/{brand_name}")
                    
                    # Обновляем данные товара
                    price = float(row['price']) if pd.notna(row['price']) else existing_product.get('price', 0)
                    stock = int(row['stock']) if pd.notna(row['stock']) else existing_product.get('stock', 0)
                    
                    existing_product['name'] = product_name
                    existing_product['price'] = price
                    existing_product['stock'] = stock
                    
                    if 'desc' in df.columns and pd.notna(row.get('desc')):
                        existing_product['desc'] = str(row['desc']).strip()
                    
                    if 'in_reserve' in df.columns and pd.notna(row.get('in_reserve')):
                        in_reserve_value = str(row['in_reserve']).strip().lower()
                        existing_product['in_reserve'] = in_reserve_value in ['true', '1', 'yes', 'да']
                    
                    if 'flavor' in df.columns and pd.notna(row.get('flavor')):
                        existing_product['flavor'] = str(row['flavor']).strip()
                    
                    if 'volume' in df.columns and pd.notna(row.get('volume')):
                        existing_product['volume'] = str(row['volume']).strip()
                    
                    if 'pg_vg' in df.columns and pd.notna(row.get('pg_vg')):
                        existing_product['pg_vg'] = str(row['pg_vg']).strip()
                    
                    updated_count += 1
                else:
                    # Создаем новый товар
                    if use_id_search and pd.notna(row.get('product_id')):
                        # Используем указанный ID
                        product_id = str(row['product_id']).strip()
                    else:
                        # Генерируем новый ID
                        product_id = get_next_product_id_from_catalog(catalog)
                        next_id = product_id  # Обновляем next_id для следующих товаров
                    
                    price = float(row['price']) if pd.notna(row['price']) else 0
                    stock = int(row['stock']) if pd.notna(row['stock']) else 0
                    
                    new_product = {
                        'id': product_id,
                        'name': product_name,
                        'price': price,
                        'stock': stock,
                        'desc': str(row['desc']).strip() if 'desc' in df.columns and pd.notna(row.get('desc')) else '',
                        'in_reserve': False,
                        'flavor': str(row['flavor']).strip() if 'flavor' in df.columns and pd.notna(row.get('flavor')) else '',
                        'volume': str(row['volume']).strip() if 'volume' in df.columns and pd.notna(row.get('volume')) else '',
                        'pg_vg': str(row['pg_vg']).strip() if 'pg_vg' in df.columns and pd.notna(row.get('pg_vg')) else ''
                    }
                    
                    if 'in_reserve' in df.columns and pd.notna(row.get('in_reserve')):
                        in_reserve_value = str(row['in_reserve']).strip().lower()
                        new_product['in_reserve'] = in_reserve_value in ['true', '1', 'yes', 'да']
                    
                    catalog[category][brand_id]['products'].append(new_product)
                    new_products_count += 1
                    changes_details.append(f"📦 Создан новый товар: '{product_name}' в {category}/{brand_name}")

            except Exception as e:
                errors.append(f"Строка {index + 1}: {str(e)}")
                continue
        
        # Сохраняем обновленные данные
        json_manager.save_json("catalog.json", catalog)
        json_manager.save_json("brand_mapping.json", brand_mapping)
        
        # Формируем результат
        end_time = time.time()
        processing_time = round(end_time - start_time, 2)
        
        result_message = f"Импорт завершен за {processing_time} секунд:\n"
        result_message += f"✅ Обновлено товаров: {updated_count}\n"
        result_message += f"📦 Перемещено товаров: {moved_count}\n"
        result_message += f"🆕 Создано новых товаров: {new_products_count}\n"
        result_message += f"⚠️ Пропущено строк: {len(errors)}"
        
        if changes_details:
            result_message += f"\n\nДетали изменений:\n" + "\n".join(changes_details[:10])  # Показываем только первые 10
            if len(changes_details) > 10:
                result_message += f"\n... и еще {len(changes_details) - 10} изменений"
        
        if errors:
            result_message += f"\n\nОшибки:\n" + "\n".join(errors[:5])  # Показываем только первые 5 ошибок
            if len(errors) > 5:
                result_message += f"\n... и еще {len(errors) - 5} ошибок"
        
        return {
            "success": True,
            "message": result_message,
            "stats": {
                "updated": updated_count,
                "moved": moved_count,
                "new": new_products_count,
                "errors": len(errors),
                "processing_time": processing_time
            }
        }
        
    finally:
        # Удаляем временный файл
        if os.path.exists(temp_file_path):
            os.unlink(temp_file_path)

@router.put("/products/{product_id}/reserve", response_model=dict)
async def toggle_product_reserve(product_id: str, in_reserve: str = Form(...)):
    """Перевод товара в резерв или из резерва"""
    try:
        # Преобразуем строку в булево значение
        in_reserve_bool = in_reserve.lower() in ['true', '1', 'yes', 'да']
        print(f"toggle_product_reserve: product_id={product_id}, in_reserve={in_reserve}, in_reserve_bool={in_reserve_bool}")
        
        # Загружаем каталог
        catalog = json_manager.load_json("catalog.json")
        
        # Ищем товар в каталоге
        product_found = False
        for category_name, category_data in catalog.items():
            if isinstance(category_data, dict):
                for brand_id_key, brand_data in category_data.items():
                    if isinstance(brand_data, dict) and 'products' in brand_data:
                        for product in brand_data['products']:
                            if product.get('id') == product_id:
                                # Переключаем статус резерва
                                product['in_reserve'] = in_reserve_bool
                                product_found = True
                                break
                        if product_found:
                            break
                if product_found:
                    break
        
        if not product_found:
            raise HTTPException(status_code=404, detail="Товар не найден")
        
        # Сохраняем каталог
        success = json_manager.save_json("catalog.json", catalog)
        
        if success:
            status_text = "в резерве" if in_reserve else "не в резерве"
            return {
                "success": True,
                "message": f"Товар успешно переведен {status_text}"
            }
        else:
            raise HTTPException(status_code=500, detail="Ошибка сохранения каталога")
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка изменения статуса товара: {str(e)}")

# ==================== УПРАВЛЕНИЕ ЗАКАЗАМИ ====================

@router.get("/orders/stats", response_model=dict)
async def get_orders_statistics():
    """Получение статистики заказов"""
    try:
        orders_data = json_manager.load_json("orders.json")
        
        # Обрабатываем заказы независимо от формата (список или словарь)
        orders_list = []
        if isinstance(orders_data, list):
            orders_list = orders_data
        else:
            orders_list = list(orders_data.values())
        
        stats = {
            "total_orders": len(orders_list),
            "pending": 0,
            "processing": 0,
            "shipped": 0,
            "delivered": 0,
            "cancelled": 0,
            "total_revenue": 0
        }
        
        for order_data in orders_list:
            status = order_data.get("status", "pending")
            stats[status] = stats.get(status, 0) + 1
            
            if status == "delivered":
                stats["total_revenue"] += order_data.get("total", 0)
        
        return {
            "success": True,
            "stats": stats
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка получения статистики заказов: {str(e)}")

@router.get("/orders", response_model=dict)
async def get_all_orders_admin(
    status: Optional[str] = Query(None, description="Фильтр по статусу"),
    limit: int = Query(50, description="Количество заказов"),
    page: int = Query(1, description="Номер страницы")
):
    """Получение всех заказов для админ-панели"""
    try:
        orders_data = json_manager.load_json("orders.json")
        users_data = json_manager.load_json("users.json")
        
        # Обрабатываем заказы независимо от формата
        orders_list = []
        if isinstance(orders_data, list):
            orders_list = orders_data
        else:
            orders_list = list(orders_data.values())
        
        # Фильтруем заказы
        filtered_orders = []
        for order_data in orders_list:
            if status and order_data.get("status") != status:
                continue
            
            # Получаем информацию о пользователе
            user_id = order_data.get("user_id", "")
            user_info = users_data.get(user_id, {})
            
            order_info = {
                "id": order_data.get("id", ""),
                "user_id": user_id,
                "user_name": f"{user_info.get('first_name', '')} {user_info.get('last_name', '')}".strip() or "Неизвестный пользователь",
                "username": user_info.get("username", ""),
                "items": order_data.get("items", []),
                "total": order_data.get("total", 0),
                "status": order_data.get("status", "pending"),
                "created_at": order_data.get("created_at", ""),
                "updated_at": order_data.get("updated_at", "")
            }
            filtered_orders.append(order_info)
        
        # Сортируем по дате создания (новые сначала)
        filtered_orders.sort(key=lambda x: x.get("created_at", ""), reverse=True)
        
        # Пагинация
        total_orders = len(filtered_orders)
        start_index = (page - 1) * limit
        end_index = start_index + limit
        paginated_orders = filtered_orders[start_index:end_index]
        
        return {
            "success": True,
            "orders": paginated_orders,
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total_orders,
                "pages": (total_orders + limit - 1) // limit
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка получения заказов: {str(e)}")

@router.get("/orders/{order_id}", response_model=dict)
async def get_order_details_admin(order_id: str):
    """Получение детальной информации о заказе"""
    try:
        orders_data = json_manager.load_json("orders.json")
        users_data = json_manager.load_json("users.json")
        
        # Ищем заказ в списке
        order_data = None
        if isinstance(orders_data, list):
            for order in orders_data:
                if order.get("id") == order_id:
                    order_data = order
                    break
        else:
            order_data = orders_data.get(order_id)
        
        if not order_data:
            raise HTTPException(status_code=404, detail="Заказ не найден")
        user_id = order_data.get("user_id", "")
        user_info = users_data.get(user_id, {})
        
        order_details = {
            "id": order_id,
            "user_id": user_id,
            "user_info": {
                "name": f"{user_info.get('first_name', '')} {user_info.get('last_name', '')}".strip() or "Неизвестный пользователь",
                "username": user_info.get("username", ""),
                "phone": user_info.get("phone", ""),
                "email": user_info.get("email", "")
            },
            "items": order_data.get("items", []),
            "total": order_data.get("total", 0),
            "status": order_data.get("status", "pending"),
            "created_at": order_data.get("created_at", ""),
            "updated_at": order_data.get("updated_at", ""),
            "notes": order_data.get("notes", "")
        }
        
        return {
            "success": True,
            "order": order_details
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка получения заказа: {str(e)}")

@router.put("/orders/{order_id}/status", response_model=dict)
async def update_order_status_admin(
    order_id: str,
    status: str = Form(...),
    notes: str = Form(None)
):
    """Обновление статуса заказа администратором"""
    try:
        orders_data = json_manager.load_json("orders.json")
        users_data = json_manager.load_json("users.json")
        
        # Ищем заказ в списке
        order_found = False
        if isinstance(orders_data, list):
            for order in orders_data:
                if order.get("id") == order_id:
                    order["status"] = status
                    order["updated_at"] = datetime.now().isoformat()
                    if notes:
                        order["notes"] = notes
                    order_found = True
                    break
        else:
            if order_id in orders_data:
                orders_data[order_id]["status"] = status
                orders_data[order_id]["updated_at"] = datetime.now().isoformat()
                if notes:
                    orders_data[order_id]["notes"] = notes
                order_found = True
        
        if not order_found:
            raise HTTPException(status_code=404, detail="Заказ не найден")
        
        # Валидация статуса
        valid_statuses = ["pending", "processing", "shipped", "delivered", "cancelled"]
        if status not in valid_statuses:
            raise HTTPException(status_code=400, detail=f"Недопустимый статус. Доступные: {', '.join(valid_statuses)}")
        
        # Сохраняем изменения
        json_manager.save_json("orders.json", orders_data)
        
        # Отправляем уведомление пользователю
        order_data = None
        if isinstance(orders_data, list):
            for order in orders_data:
                if order.get("id") == order_id:
                    order_data = order
                    break
        else:
            order_data = orders_data.get(order_id)
        
        if order_data:
            user_id = order_data.get("user_id", "")
            user_info = users_data.get(user_id, {})
        
        status_text = {
            "pending": "Ожидает обработки",
            "processing": "В обработке", 
            "shipped": "Отправлен",
            "delivered": "Доставлен",
            "cancelled": "Отменен"
        }
        
        if user_id and user_info:
            message = f"Статус заказа #{order_id} изменен\n\n"
            message += f"Новый статус: {status_text.get(status, status)}\n"
            if notes:
                message += f"Комментарий: {notes}\n"
            message += f"\nСпасибо за ваш заказ!"
            
            # Здесь можно добавить отправку уведомления в Telegram
            print(f"Уведомление для пользователя {user_id}: {message}")
        
        return {
            "success": True,
            "message": f"Статус заказа #{order_id} обновлен на '{status}'"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка обновления статуса заказа: {str(e)}")

@router.delete("/orders/{order_id}", response_model=dict)
async def delete_order_admin(order_id: str):
    """Удаление заказа администратором"""
    try:
        orders_data = json_manager.load_json("orders.json")
        
        # Удаляем заказ из списка
        original_length = len(orders_data) if isinstance(orders_data, list) else len(orders_data.keys())
        
        if isinstance(orders_data, list):
            orders_data = [order for order in orders_data if order.get("id") != order_id]
        else:
            if order_id in orders_data:
                del orders_data[order_id]
            else:
                raise HTTPException(status_code=404, detail="Заказ не найден")
        
        new_length = len(orders_data) if isinstance(orders_data, list) else len(orders_data.keys())
        if new_length >= original_length:
            raise HTTPException(status_code=404, detail="Заказ не найден")
        
        # Сохраняем изменения
        json_manager.save_json("orders.json", orders_data)
        
        return {
            "success": True,
            "message": f"Заказ #{order_id} удален"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка удаления заказа: {str(e)}")

# ==================== АНАЛИТИКА ====================

@router.get("/analytics/dashboard", response_model=dict)
async def get_dashboard_analytics():
    """Получение данных для дашборда аналитики"""
    try:
        # Загружаем данные
        orders_data = json_manager.load_json("orders.json")
        users_data = json_manager.load_json("users.json")
        catalog_data = json_manager.load_json("catalog.json")
        
        # Обрабатываем заказы
        orders_list = []
        if isinstance(orders_data, list):
            orders_list = orders_data
        else:
            orders_list = list(orders_data.values())
        
        # Обрабатываем пользователей
        users_list = []
        if isinstance(users_data, list):
            users_list = users_data
        else:
            users_list = list(users_data.values())
        
        # Статистика заказов
        orders_stats = {
            "total": len(orders_list),
            "pending": 0,
            "processing": 0,
            "shipped": 0,
            "delivered": 0,
            "cancelled": 0,
            "total_revenue": 0,
            "average_order_value": 0
        }
        
        total_revenue = 0
        for order in orders_list:
            status = order.get("status", "pending")
            orders_stats[status] = orders_stats.get(status, 0) + 1
            
            if status == "delivered":
                total_revenue += order.get("total", 0)
        
        orders_stats["total_revenue"] = total_revenue
        orders_stats["average_order_value"] = total_revenue / max(orders_stats["delivered"], 1)
        
        # Статистика пользователей
        users_stats = {
            "total": len(users_list),
            "active_users": 0,
            "new_users_today": 0,
            "new_users_week": 0,
            "new_users_month": 0
        }
        
        from datetime import datetime, timedelta
        today = datetime.now().date()
        week_ago = today - timedelta(days=7)
        month_ago = today - timedelta(days=30)
        
        for user in users_list:
            # Считаем активных пользователей (которые делали заказы)
            user_id = user.get("id", "")
            user_orders = [o for o in orders_list if o.get("user_id") == user_id]
            if user_orders:
                users_stats["active_users"] += 1
            
            # Считаем новых пользователей
            created_at = user.get("created_at", "")
            if created_at:
                try:
                    user_date = datetime.fromisoformat(created_at).date()
                    if user_date == today:
                        users_stats["new_users_today"] += 1
                    elif user_date >= week_ago:
                        users_stats["new_users_week"] += 1
                    elif user_date >= month_ago:
                        users_stats["new_users_month"] += 1
                except:
                    pass
        
        # Статистика товаров
        products_stats = {
            "total": 0,
            "in_stock": 0,
            "out_of_stock": 0,
            "in_reserve": 0,
            "categories": 0,
            "brands": 0
        }
        
        if isinstance(catalog_data, dict):
            products_stats["categories"] = len(catalog_data)
            for category_data in catalog_data.values():
                if isinstance(category_data, dict):
                    products_stats["brands"] += len(category_data)
                    for brand_data in category_data.values():
                        if isinstance(brand_data, dict) and 'products' in brand_data:
                            for product in brand_data['products']:
                                products_stats["total"] += 1
                                stock = product.get("stock", 0)
                                if stock > 0:
                                    products_stats["in_stock"] += 1
                                else:
                                    products_stats["out_of_stock"] += 1
                                if product.get("in_reserve", False):
                                    products_stats["in_reserve"] += 1
        
        return {
            "success": True,
            "analytics": {
                "orders": orders_stats,
                "users": users_stats,
                "products": products_stats
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка получения аналитики: {str(e)}")

@router.get("/analytics/sales", response_model=dict)
async def get_sales_analytics(
    period: str = Query("week", description="Период: day, week, month, year"),
    limit: int = Query(30, description="Количество точек данных")
):
    """Получение аналитики продаж по периодам"""
    try:
        orders_data = json_manager.load_json("orders.json")
        
        # Обрабатываем заказы
        orders_list = []
        if isinstance(orders_data, list):
            orders_list = orders_data
        else:
            orders_list = list(orders_data.values())
        
        from datetime import datetime, timedelta
        from collections import defaultdict
        
        # Фильтруем заказы по периоду
        now = datetime.now()
        if period == "day":
            start_date = now - timedelta(days=limit)
            date_format = "%Y-%m-%d"
        elif period == "week":
            start_date = now - timedelta(weeks=limit)
            date_format = "%Y-W%U"
        elif period == "month":
            start_date = now - timedelta(days=limit*30)
            date_format = "%Y-%m"
        else:  # year
            start_date = now - timedelta(days=limit*365)
            date_format = "%Y"
        
        # Группируем заказы по датам
        sales_by_date = defaultdict(lambda: {"orders": 0, "revenue": 0, "items": 0})
        
        for order in orders_list:
            if order.get("status") != "delivered":
                continue
                
            created_at = order.get("created_at", "")
            if not created_at:
                continue
                
            try:
                order_date = datetime.fromisoformat(created_at)
                if order_date < start_date:
                    continue
                    
                if period == "day":
                    date_key = order_date.strftime(date_format)
                elif period == "week":
                    date_key = order_date.strftime(date_format)
                elif period == "month":
                    date_key = order_date.strftime(date_format)
                else:
                    date_key = order_date.strftime(date_format)
                
                sales_by_date[date_key]["orders"] += 1
                sales_by_date[date_key]["revenue"] += order.get("total", 0)
                sales_by_date[date_key]["items"] += sum(item.get("quantity", 0) for item in order.get("items", []))
                
            except:
                continue
        
        # Преобразуем в список и сортируем
        sales_data = []
        for date, data in sales_by_date.items():
            sales_data.append({
                "date": date,
                "orders": data["orders"],
                "revenue": data["revenue"],
                "items": data["items"]
            })
        
        sales_data.sort(key=lambda x: x["date"])
        
        return {
            "success": True,
            "period": period,
            "data": sales_data
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка получения аналитики продаж: {str(e)}")

@router.get("/analytics/products", response_model=dict)
async def get_products_analytics():
    """Получение аналитики по товарам"""
    try:
        orders_data = json_manager.load_json("orders.json")
        catalog_data = json_manager.load_json("catalog.json")
        
        # Обрабатываем заборы
        orders_list = []
        if isinstance(orders_data, list):
            orders_list = orders_data
        else:
            orders_list = list(orders_data.values())
        
        # Считаем продажи по товарам
        product_sales = defaultdict(lambda: {"quantity": 0, "revenue": 0, "orders": 0})
        
        for order in orders_list:
            if order.get("status") != "delivered":
                continue
                
            for item in order.get("items", []):
                product_id = item.get("id", "")
                quantity = item.get("quantity", 0)
                price = item.get("price", 0)
                
                product_sales[product_id]["quantity"] += quantity
                product_sales[product_id]["revenue"] += price * quantity
                product_sales[product_id]["orders"] += 1
        
        # Получаем информацию о товарах
        products_info = {}
        if isinstance(catalog_data, dict):
            for category_data in catalog_data.values():
                if isinstance(category_data, dict):
                    for brand_data in category_data.values():
                        if isinstance(brand_data, dict) and 'products' in brand_data:
                            for product in brand_data['products']:
                                product_id = product.get("id", "")
                                products_info[product_id] = {
                                    "name": product.get("name", ""),
                                    "category": category_data.get("name", ""),
                                    "brand": brand_data.get("name", ""),
                                    "price": product.get("price", 0),
                                    "stock": product.get("stock", 0)
                                }
        
        # Объединяем данные
        top_products = []
        for product_id, sales_data in product_sales.items():
            if product_id in products_info:
                product_info = products_info[product_id]
                top_products.append({
                    "id": product_id,
                    "name": product_info["name"],
                    "category": product_info["category"],
                    "brand": product_info["brand"],
                    "price": product_info["price"],
                    "stock": product_info["stock"],
                    "sold_quantity": sales_data["quantity"],
                    "revenue": sales_data["revenue"],
                    "orders": sales_data["orders"]
                })
        
        # Сортируем по выручке
        top_products.sort(key=lambda x: x["revenue"], reverse=True)
        
        return {
            "success": True,
            "top_products": top_products[:20],  # Топ 20 товаров
            "total_products": len(products_info),
            "total_sales": sum(sales["revenue"] for sales in product_sales.values())
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка получения аналитики товаров: {str(e)}")

@router.get("/analytics/users", response_model=dict)
async def get_users_analytics():
    """Получение аналитики по пользователям"""
    try:
        orders_data = json_manager.load_json("orders.json")
        users_data = json_manager.load_json("users.json")
        
        # Обрабатываем данные
        orders_list = []
        if isinstance(orders_data, list):
            orders_list = orders_data
        else:
            orders_list = list(orders_data.values())
        
        users_list = []
        if isinstance(users_data, list):
            users_list = users_data
        else:
            users_list = list(users_data.values())
        
        # Анализ пользователей
        user_analytics = defaultdict(lambda: {
            "orders": 0,
            "revenue": 0,
            "last_order": None,
            "first_order": None
        })
        
        for order in orders_list:
            user_id = order.get("user_id", "")
            if not user_id:
                continue
                
            user_analytics[user_id]["orders"] += 1
            if order.get("status") == "delivered":
                user_analytics[user_id]["revenue"] += order.get("total", 0)
            
            order_date = order.get("created_at", "")
            if order_date:
                if not user_analytics[user_id]["first_order"] or order_date < user_analytics[user_id]["first_order"]:
                    user_analytics[user_id]["first_order"] = order_date
                if not user_analytics[user_id]["last_order"] or order_date > user_analytics[user_id]["last_order"]:
                    user_analytics[user_id]["last_order"] = order_date
        
        # Объединяем с информацией о пользователях
        top_users = []
        for user_id, analytics in user_analytics.items():
            user_info = next((u for u in users_list if u.get("id") == user_id), {})
            if user_info:
                top_users.append({
                    "id": user_id,
                    "name": f"{user_info.get('first_name', '')} {user_info.get('last_name', '')}".strip() or "Неизвестный",
                    "username": user_info.get("username", ""),
                    "orders": analytics["orders"],
                    "revenue": analytics["revenue"],
                    "first_order": analytics["first_order"],
                    "last_order": analytics["last_order"]
                })
        
        # Сортируем по выручке
        top_users.sort(key=lambda x: x["revenue"], reverse=True)
        
        return {
            "success": True,
            "top_users": top_users[:20],  # Топ 20 пользователей
            "total_users": len(users_list),
            "active_users": len([u for u in user_analytics.values() if u["orders"] > 0])
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка получения аналитики пользователей: {str(e)}")

def get_next_product_id_from_catalog(catalog, current_id=None):
    """Получает следующий доступный product ID из каталога"""
    try:
        max_num = 0
        
        # Ищем максимальный номер product ID
        for category_data in catalog.values():
            if isinstance(category_data, dict):
                for brand_data in category_data.values():
                    if isinstance(brand_data, dict) and 'products' in brand_data:
                        for product in brand_data['products']:
                            product_id = product.get('id', '')
                            if product_id.startswith('p') and product_id[1:].isdigit():
                                num = int(product_id[1:])
                                if num > max_num:
                                    max_num = num
        
        return f"p{max_num + 1:08d}"
    except:
        return "p00000001"
