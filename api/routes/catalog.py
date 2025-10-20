"""
API маршруты для каталога товаров
"""
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Query, Depends
from api.models import (
    Product, Brand, Category, ProductWithDetails, 
    SearchRequest, SearchResponse, BrandIndicator
)
from utils.json_utils import JSONManager

router = APIRouter(prefix="/api/catalog", tags=["catalog"])

# Создаем экземпляр менеджера JSON
json_manager = JSONManager()


@router.get("/", response_model=dict)
async def get_catalog():
    """Получение всего каталога"""
    try:
        catalog_data = json_manager.get_catalog()
        return catalog_data
    except Exception as e:
        print(f"Ошибка загрузки каталога: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка загрузки каталога: {str(e)}")

@router.get("/categories")
async def get_categories():
    """Получение всех категорий"""
    try:
        # Загружаем каталог в старой структуре
        catalog = json_manager.load_json("catalog.json")
        
        # Проверяем, что каталог не содержит метаданные импорта
        if "success" in catalog or "message" in catalog or "imported_at" in catalog:
            print("Обнаружены метаданные импорта в каталоге, очищаем каталог")
            empty_catalog = {}
            json_manager.save_json("catalog.json", empty_catalog)
            return []
        
        # Загружаем маппинг категорий
        category_mapping = json_manager.load_json("category_mapping.json")
        categories = []
        
        # Обрабатываем старую структуру: catalog[category_name] = {brand_id: {products: [...]}}
        for category_name, category_data in catalog.items():
            # Подсчитываем количество товаров в категории
            product_count = 0
            for brand_data in category_data.values():
                if isinstance(brand_data, dict) and 'products' in brand_data:
                    product_count += len(brand_data['products'])
            
            # Получаем читаемое название категории из маппинга
            category_display_name = category_mapping.get(category_name, category_name)
            
            category_obj = {
                "id": category_name,
                "name": category_display_name,
                "description": f"Категория {category_display_name}",
                "icon": "📦",
                "product_count": product_count
            }
            categories.append(category_obj)
        
        return categories
    except Exception as e:
        print(f"Ошибка получения категорий: {e}")
        return []

@router.get("/brands")
async def get_brands(category_id: Optional[str] = Query(None, description="ID категории для фильтрации")):
    """Получение всех брендов или брендов по категории"""
    try:
        # Загружаем каталог и маппинг брендов
        catalog = json_manager.load_json("catalog.json")
        
        # Проверяем, что каталог не содержит метаданные импорта
        if "success" in catalog or "message" in catalog or "imported_at" in catalog:
            print("Обнаружены метаданные импорта в каталоге, очищаем каталог")
            empty_catalog = {}
            json_manager.save_json("catalog.json", empty_catalog)
            return []
        
        brand_mapping = json_manager.load_json("brand_mapping.json")
        brands = []
        
        # Обрабатываем старую структуру
        print(f"Обрабатываем каталог, категорий: {len(catalog)}")
        for category_name, category_data in catalog.items():
            if category_id and category_name != category_id:
                continue
                
            print(f"Обрабатываем категорию: {category_name}, брендов: {len(category_data)}")
            for brand_id, brand_data in category_data.items():
                if isinstance(brand_data, dict) and 'products' in brand_data:
                    # Получаем название бренда из маппинга
                    brand_name = brand_mapping.get(brand_id, brand_id)
                    
                    # Получаем изображение бренда, если есть
                    image_url = brand_data.get("image_url", "/static/images/brands/placeholder.svg")
                    # Исправляем путь, если он неправильный
                    if not image_url.startswith('/static/'):
                        image_url = image_url.replace('/images/', '/static/images/')
                    
                    # Вычисляем среднюю цену товаров бренда
                    products = brand_data.get('products', [])
                    prices = []
                    
                    # Обрабатываем массив товаров
                    if isinstance(products, list):
                        for product in products:
                            if isinstance(product, dict):
                                if 'price' in product and product['price']:
                                    try:
                                        prices.append(float(product['price']))
                                    except (ValueError, TypeError):
                                        pass
                    # Обрабатываем объект товаров (старый формат)
                    elif isinstance(products, dict):
                        for product_id, product_data in products.items():
                            if isinstance(product_data, dict):
                                if 'price' in product_data and product_data['price']:
                                    try:
                                        prices.append(float(product_data['price']))
                                    except (ValueError, TypeError):
                                        pass
                    
                    # Средняя цена
                    avg_price = sum(prices) / len(prices) if prices else 0
                    
                    # Получаем крепость из данных бренда (для жидкостей, снюса и электронных)
                    brand_strength = None
                    if category_name in ['zhidkosti', 'snyus', 'elektronnye']:
                        brand_strength = brand_data.get('strength', 'medium')
                    
                    brand_obj = {
                        "id": brand_id,
                        "name": brand_name,
                        "strength": brand_strength,
                        "avg_price": round(avg_price, 2),
                        "min_price": min(prices) if prices else 0,
                        "max_price": max(prices) if prices else 0,
                        "description": f"Бренд {brand_name}",
                        "product_count": len(products) if isinstance(products, list) else len(brand_data.get('products', {})),
                        "category_id": category_name,
                        "image_url": image_url
                    }
                    brands.append(brand_obj)
                    print(f"Добавлен бренд: {brand_name}, товаров: {len(products) if isinstance(products, list) else len(brand_data.get('products', {}))}")
        
        print(f"Всего брендов найдено: {len(brands)}")
        return brands
    except Exception as e:
        print(f"Ошибка получения брендов: {e}")
        return []

@router.get("/products")
async def get_products(
    category_id: Optional[str] = Query(None, description="ID категории"),
    brand_id: Optional[str] = Query(None, description="ID бренда"),
    in_stock_only: bool = Query(False, description="Только товары в наличии"),
    user_id: Optional[str] = Query(None, description="ID пользователя для проверки избранного")
):
    """Получение товаров с фильтрацией"""
    try:
        # Загружаем каталог и маппинг брендов
        catalog = json_manager.load_json("catalog.json")
        
        # Проверяем, что каталог не содержит метаданные импорта
        if "success" in catalog or "message" in catalog or "imported_at" in catalog:
            print("Обнаружены метаданные импорта в каталоге, очищаем каталог")
            empty_catalog = {}
            json_manager.save_json("catalog.json", empty_catalog)
            return []
        
        brand_mapping = json_manager.load_json("brand_mapping.json")
        products = []
        
        # Обрабатываем старую структуру
        for category_name, category_data in catalog.items():
            if category_id and category_name != category_id:
                continue
                
            for current_brand_id, brand_data in category_data.items():
                if brand_id and current_brand_id != brand_id:
                    continue
                    
                if isinstance(brand_data, dict) and 'products' in brand_data:
                    brand_name = brand_mapping.get(current_brand_id, current_brand_id)
                    
                    for product in brand_data['products']:
                        # Проверяем фильтры
                        if in_stock_only and product.get("stock", 0) <= 0:
                            continue
                        
                        product_obj = {
                            "id": product.get("id", ""),
                            "name": product.get("name", ""),
                            "description": product.get("desc", ""),
                            "price": product.get("price", 0),
                            "stock": product.get("stock", 0),
                            "in_stock": product.get("stock", 0) > 0,
                            "brand_id": current_brand_id,
                            "brand_name": brand_name,
                            "category_id": category_name,
                            "category_name": category_name,
                            "flavor": product.get("name", ""),
                            "strength": brand_data.get("strength", "medium"),
                            "volume": "20ml",
                            "pg_vg": "50/50",
                            "image_url": "/static/images/brands/placeholder.png"
                        }
                        products.append(product_obj)
        
        return products
    except Exception as e:
        print(f"Ошибка получения товаров: {e}")
        return []

@router.get("/products/{product_id}", response_model=ProductWithDetails)
async def get_product(product_id: str, user_id: Optional[str] = Query(None)):
    """Получение товара по ID"""
    try:
        product_data = json_manager.get_product_by_id(product_id)
        if not product_data:
            raise HTTPException(status_code=404, detail="Товар не найден")
        
        catalog = json_manager.get_catalog()
        
        # Получение данных бренда и категории
        brand_data = catalog.get("brands", {}).get(product_data.get("brand_id", ""))
        category_data = catalog.get("categories", {}).get(product_data.get("category_id", ""))
        
        # Получение индикатора бренда
        brand_indicators = json_manager.get_brand_indicators()
        brand_indicator_data = brand_indicators.get(product_data.get("brand_id", ""))
        
        # Проверка избранного
        is_favorite = False
        if user_id:
            is_favorite = json_manager.is_in_favorites(user_id, product_id)
        
        product = ProductWithDetails(
            id=product_id,
            **product_data,
            brand=Brand(id=product_data.get("brand_id", ""), **brand_data) if brand_data else None,
            category=Category(id=product_data.get("category_id", ""), **category_data) if category_data else None,
            brand_indicator=BrandIndicator(**brand_indicator_data) if brand_indicator_data else None,
            is_favorite=is_favorite
        )
        
        return product
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка получения товара: {str(e)}")


@router.post("/search", response_model=SearchResponse)
async def search_products(search_request: SearchRequest, user_id: Optional[str] = Query(None)):
    """Поиск товаров"""
    try:
        # Базовый поиск по тексту
        if search_request.query:
            products_data = json_manager.search_products(search_request.query)
        else:
            # Если нет запроса, получаем все товары
            catalog = json_manager.get_catalog()
            products_data = []
            for product_id, product_data in catalog.get("products", {}).items():
                products_data.append({"id": product_id, **product_data})
        
        # Применяем дополнительные фильтры
        filtered_products = []
        for product_data in products_data:
            # Фильтр по категории
            if search_request.category_id and product_data.get("category_id") != search_request.category_id:
                continue
            
            # Фильтр по бренду
            if search_request.brand_id and product_data.get("brand_id") != search_request.brand_id:
                continue
            
            # Фильтр по цене
            price = product_data.get("price", 0)
            if search_request.min_price and price < search_request.min_price:
                continue
            if search_request.max_price and price > search_request.max_price:
                continue
            
            # Фильтр по наличию
            # Убираем фильтр по наличию - показываем все товары
            
            filtered_products.append(product_data)
        
        # Создаем объекты Product
        products = []
        catalog = json_manager.get_catalog()
        
        for product_data in filtered_products:
            # Получение данных бренда и категории
            brand_data = catalog.get("brands", {}).get(product_data.get("brand_id", ""))
            category_data = catalog.get("categories", {}).get(product_data.get("category_id", ""))
            
            # Получение индикатора бренда
            brand_indicators = json_manager.get_brand_indicators()
            brand_indicator_data = brand_indicators.get(product_data.get("brand_id", ""))
            
            # Проверка избранного
            is_favorite = False
            if user_id:
                is_favorite = json_manager.is_in_favorites(user_id, product_data["id"])
            
            product = ProductWithDetails(
                id=product_data["id"],
                **product_data,
                brand=Brand(id=product_data.get("brand_id", ""), **{k: v for k, v in brand_data.items() if k != 'id'}) if brand_data else None,
                category=Category(id=product_data.get("category_id", ""), **{k: v for k, v in category_data.items() if k != 'id'}) if category_data else None,
                brand_indicator=BrandIndicator(**brand_indicator_data) if brand_indicator_data else None,
                is_favorite=is_favorite
            )
            
            products.append(product)
        
        return SearchResponse(
            products=products,
            total=len(products)
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка поиска: {str(e)}")


@router.get("/brand-indicators", response_model=List[BrandIndicator])
async def get_brand_indicators():
    """Получение индикаторов брендов"""
    try:
        brand_indicators = json_manager.get_brand_indicators()
        indicators = []
        
        for brand_id, indicator_data in brand_indicators.items():
            indicators.append(BrandIndicator(**indicator_data))
        
        return indicators
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка получения индикаторов брендов: {str(e)}")


@router.get("/popular", response_model=List[ProductWithDetails])
async def get_popular_products(limit: int = Query(10, description="Количество товаров")):
    """Получение популярных товаров"""
    try:
        catalog = json_manager.get_catalog()
        products = []
        
        # Получаем все товары и сортируем по популярности
        all_products = []
        for product_id, product_data in catalog.get("products", {}).items():
            all_products.append((product_id, product_data))
        
        # Сортируем по популярности
        all_products.sort(key=lambda x: x[1].get("popularity", 0), reverse=True)
        
        # Берем топ товаров
        for product_id, product_data in all_products[:limit]:
            # Получение данных бренда и категории
            brand_data = catalog.get("brands", {}).get(product_data.get("brand_id", ""))
            category_data = catalog.get("categories", {}).get(product_data.get("category_id", ""))
            
            # Получение индикатора бренда
            brand_indicators = json_manager.get_brand_indicators()
            brand_indicator_data = brand_indicators.get(product_data.get("brand_id", ""))
            
            product = ProductWithDetails(
                id=product_id,
                **product_data,
                brand=Brand(id=product_data.get("brand_id", ""), **{k: v for k, v in brand_data.items() if k != 'id'}) if brand_data else None,
                category=Category(id=product_data.get("category_id", ""), **{k: v for k, v in category_data.items() if k != 'id'}) if category_data else None,
                brand_indicator=BrandIndicator(**brand_indicator_data) if brand_indicator_data else None
            )
            
            products.append(product)
        
        return products
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка получения популярных товаров: {str(e)}")

@router.get("/product")
async def get_product_by_id(product_id: str = Query(..., description="ID товара")):
    """Получение товара по ID (упрощенная версия)"""
    try:
        product_data = json_manager.get_product_by_id(product_id)
        
        if not product_data:
            raise HTTPException(status_code=404, detail="Товар не найден")
        
        return {
            "id": product_id,
            "name": product_data.get("name", "Без названия"),
            "description": product_data.get("description", ""),
            "price": product_data.get("price", 0),
            "brand_id": product_data.get("brand_id", ""),
            "category_id": product_data.get("category_id", ""),
            "in_stock": product_data.get("in_stock", True),
            "stock": product_data.get("stock", 0),
            "image": product_data.get("image", "")
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Ошибка получения товара: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка получения товара: {str(e)}")


@router.post("/update-stock")
async def update_product_stock(request: dict):
    """Обновление остатков товара"""
    try:
        product_id = request.get("product_id")
        quantity_change = request.get("quantity_change", 0)
        
        if not product_id:
            raise HTTPException(status_code=400, detail="Не указан ID товара")
        
        # Загружаем каталог
        catalog = json_manager.load_json("catalog.json")
        if not catalog:
            raise HTTPException(status_code=500, detail="Ошибка загрузки каталога")
        
        # Ищем товар в каталоге
        product_found = False
        for category_key, category_data in catalog.items():
            for brand_key, brand_data in category_data.items():
                if "products" in brand_data:
                    products = brand_data["products"]
                    for product in products:
                        if product.get("id") == product_id:
                            # Обновляем остатки
                            current_stock = product.get("stock", 0)
                            new_stock = max(0, current_stock + quantity_change)
                            product["stock"] = new_stock
                            
                            # Если остатки стали 0, переводим в резерв
                            if new_stock == 0:
                                product["in_reserve"] = True
                            else:
                                product["in_reserve"] = False
                            
                            product_found = True
                            break
                    if product_found:
                        break
                if product_found:
                    break
            if product_found:
                break
        
        if not product_found:
            raise HTTPException(status_code=404, detail="Товар не найден")
        
        # Сохраняем обновленный каталог
        json_manager.save_json("catalog.json", catalog)
        
        return {
            "success": True,
            "message": "Остатки обновлены",
            "product_id": product_id,
            "new_stock": new_stock
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Ошибка обновления остатков: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка обновления остатков: {str(e)}")
