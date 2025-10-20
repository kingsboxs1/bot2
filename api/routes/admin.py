"""
API маршруты для админ-панели
"""
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Query, Depends, UploadFile, File
from api.models import Statistics, AdminStats, ExportRequest, ExportResponse, User, Order
from utils.json_utils import JSONManager
# from api.import_catalog import import_catalog_from_excel
import csv
import io
import json
import os
import tempfile
from datetime import datetime, timedelta

router = APIRouter(prefix="/api/admin", tags=["admin"])

# Создаем экземпляр менеджера JSON
json_manager = JSONManager()

# Простая проверка админа (в реальном проекте используйте JWT или другую аутентификацию)
ADMIN_ID = "6234715858"  # ID администратора


def verify_admin(user_id: str = Query(ADMIN_ID, description="ID пользователя")):
    """Проверка прав администратора"""
    if user_id != ADMIN_ID:
        raise HTTPException(status_code=403, detail="Доступ запрещен")
    return user_id


@router.get("/stats", response_model=Statistics)
async def get_statistics(admin_id: str = Depends(verify_admin)):
    """Получение общей статистики"""
    try:
        stats = json_manager.get_statistics()
        return Statistics(**stats)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка получения статистики: {str(e)}")


@router.get("/orders", response_model=List[Order])
async def get_all_orders(
    admin_id: str = Depends(verify_admin),
    status: Optional[str] = Query(None, description="Фильтр по статусу"),
    limit: int = Query(100, description="Количество заказов")
):
    """Получение всех заказов"""
    try:
        orders = json_manager.get_orders()
        order_list = []
        
        for order_id, order_data in orders.items():
            # Фильтр по статусу
            if status and order_data.get("status") != status:
                continue
            
            # Преобразуем items обратно в CartItem объекты
            items = []
            for item_data in order_data.get("items", []):
                from api.models import CartItem
                items.append(CartItem(**item_data))
            
            order = Order(
                id=order_id,
                user_id=order_data.get("user_id"),
                items=items,
                total=order_data.get("total", 0),
                status=order_data.get("status", "pending"),
                created_at=datetime.fromisoformat(order_data.get("created_at", datetime.now().isoformat())),
                updated_at=datetime.fromisoformat(order_data.get("updated_at", datetime.now().isoformat()))
            )
            order_list.append(order)
        
        # Сортируем по дате создания (новые сначала)
        order_list.sort(key=lambda x: x.created_at, reverse=True)
        
        return order_list[:limit]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка получения заказов: {str(e)}")


@router.get("/users", response_model=List[User])
async def get_all_users(
    admin_id: str = Depends(verify_admin),
    limit: int = Query(100, description="Количество пользователей")
):
    """Получение всех пользователей"""
    try:
        # Загружаем пользователей из users.json
        users = json_manager.get_user_data("")
        user_list = []
        
        for user_id, user_data in users.items():
            user = User(**user_data)
            user_list.append(user)
        
        # Сортируем по дате последней активности (новые сначала)
        user_list.sort(key=lambda x: x.last_activity, reverse=True)
        
        return user_list[:limit]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка получения пользователей: {str(e)}")


@router.get("/recent-orders", response_model=List[Order])
async def get_recent_orders(
    admin_id: str = Depends(verify_admin),
    hours: int = Query(24, description="Количество часов назад")
):
    """Получение недавних заказов"""
    try:
        orders = json_manager.get_orders()
        cutoff_time = datetime.now() - timedelta(hours=hours)
        recent_orders = []
        
        for order_id, order_data in orders.items():
            created_at = datetime.fromisoformat(order_data.get("created_at", datetime.now().isoformat()))
            
            if created_at >= cutoff_time:
                # Преобразуем items обратно в CartItem объекты
                items = []
                for item_data in order_data.get("items", []):
                    from api.models import CartItem
                    items.append(CartItem(**item_data))
                
                order = Order(
                    id=order_id,
                    user_id=order_data.get("user_id"),
                    items=items,
                    total=order_data.get("total", 0),
                    status=order_data.get("status", "pending"),
                    created_at=created_at,
                    updated_at=datetime.fromisoformat(order_data.get("updated_at", datetime.now().isoformat()))
                )
                recent_orders.append(order)
        
        # Сортируем по дате создания (новые сначала)
        recent_orders.sort(key=lambda x: x.created_at, reverse=True)
        
        return recent_orders
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка получения недавних заказов: {str(e)}")


@router.get("/top-products", response_model=List[dict])
async def get_top_products(
    admin_id: str = Depends(verify_admin),
    limit: int = Query(10, description="Количество товаров")
):
    """Получение топ товаров по популярности"""
    try:
        catalog = json_manager.get_catalog()
        products = []
        
        for product_id, product_data in catalog.get("products", {}).items():
            products.append({
                "id": product_id,
                "name": product_data.get("name", ""),
                "popularity": product_data.get("popularity", 0),
                "price": product_data.get("price", 0),
                "in_stock": product_data.get("in_stock", True)
            })
        
        # Сортируем по популярности
        products.sort(key=lambda x: x["popularity"], reverse=True)
        
        return products[:limit]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка получения топ товаров: {str(e)}")


@router.get("/revenue", response_model=dict)
async def get_revenue_stats(
    admin_id: str = Depends(verify_admin),
    days: int = Query(30, description="Количество дней")
):
    """Получение статистики доходов"""
    try:
        orders = json_manager.get_orders()
        cutoff_date = datetime.now() - timedelta(days=days)
        
        total_revenue = 0
        daily_revenue = {}
        status_revenue = {}
        
        for order_data in orders.values():
            created_at = datetime.fromisoformat(order_data.get("created_at", datetime.now().isoformat()))
            
            if created_at >= cutoff_date:
                total = order_data.get("total", 0)
                total_revenue += total
                
                # Доход по дням
                date_key = created_at.strftime("%Y-%m-%d")
                daily_revenue[date_key] = daily_revenue.get(date_key, 0) + total
                
                # Доход по статусам
                status = order_data.get("status", "pending")
                status_revenue[status] = status_revenue.get(status, 0) + total
        
        return {
            "total_revenue": total_revenue,
            "daily_revenue": daily_revenue,
            "status_revenue": status_revenue,
            "period_days": days
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка получения статистики доходов: {str(e)}")


@router.post("/export", response_model=ExportResponse)
async def export_data(
    export_request: ExportRequest,
    admin_id: str = Depends(verify_admin)
):
    """Экспорт данных в CSV или JSON"""
    try:
        if export_request.data_type == "orders":
            data = json_manager.get_orders()
        elif export_request.data_type == "users":
            data = json_manager.load_json("users.json")
        elif export_request.data_type == "products":
            data = json_manager.get_catalog().get("products", {})
        else:
            raise HTTPException(status_code=400, detail="Неподдерживаемый тип данных")
        
        # Применяем фильтры по дате если указаны
        if export_request.date_from or export_request.date_to:
            filtered_data = {}
            for key, value in data.items():
                if "created_at" in value:
                    created_at = datetime.fromisoformat(value["created_at"])
                    if export_request.date_from and created_at < export_request.date_from:
                        continue
                    if export_request.date_to and created_at > export_request.date_to:
                        continue
                    filtered_data[key] = value
            data = filtered_data
        
        if export_request.format == "csv":
            # Экспорт в CSV
            output = io.StringIO()
            if data:
                # Получаем все ключи для заголовков
                all_keys = set()
                for item in data.values():
                    all_keys.update(item.keys())
                
                writer = csv.DictWriter(output, fieldnames=sorted(all_keys))
                writer.writeheader()
                for item in data.values():
                    writer.writerow(item)
            
            filename = f"{export_request.data_type}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            return ExportResponse(
                success=True,
                file_url=f"/api/admin/download/{filename}",
                filename=filename,
                message="Данные экспортированы в CSV"
            )
        
        elif export_request.format == "json":
            # Экспорт в JSON
            filename = f"{export_request.data_type}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            return ExportResponse(
                success=True,
                file_url=f"/api/admin/download/{filename}",
                filename=filename,
                message="Данные экспортированы в JSON"
            )
        
        else:
            raise HTTPException(status_code=400, detail="Неподдерживаемый формат экспорта")
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка экспорта данных: {str(e)}")


@router.post("/update-catalog", response_model=dict)
async def update_catalog(admin_id: str = Depends(verify_admin)):
    """Обновление каталога товаров"""
    try:
        # В реальном проекте здесь может быть логика обновления из внешнего API
        # или базы данных
        catalog = json_manager.get_catalog()
        
        # Обновляем время последнего обновления
        catalog["last_updated"] = datetime.now().isoformat()
        
        success = json_manager.save_json("catalog.json", catalog)
        
        if success:
            return {
                "success": True,
                "message": "Каталог обновлен",
                "last_updated": catalog["last_updated"]
            }
        else:
            return {
                "success": False,
                "message": "Ошибка обновления каталога"
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка обновления каталога: {str(e)}")


@router.get("/dashboard", response_model=AdminStats)
async def get_dashboard_data(admin_id: str = Depends(verify_admin)):
    """Получение данных для админ-панели"""
    try:
        # Общая статистика
        stats = json_manager.get_statistics()
        
        # Недавние заказы
        recent_orders = []
        orders = json_manager.get_orders()
        cutoff_time = datetime.now() - timedelta(hours=24)
        
        for order_id, order_data in orders.items():
            created_at = datetime.fromisoformat(order_data.get("created_at", datetime.now().isoformat()))
            if created_at >= cutoff_time:
                from api.models import CartItem
                items = [CartItem(**item) for item in order_data.get("items", [])]
                recent_orders.append(Order(
                    id=order_id,
                    user_id=order_data.get("user_id"),
                    items=items,
                    total=order_data.get("total", 0),
                    status=order_data.get("status", "pending"),
                    created_at=created_at,
                    updated_at=datetime.fromisoformat(order_data.get("updated_at", datetime.now().isoformat()))
                ))
        
        recent_orders.sort(key=lambda x: x.created_at, reverse=True)
        
        # Топ товары
        catalog = json_manager.get_catalog()
        top_products = []
        for product_id, product_data in catalog.get("products", {}).items():
            from api.models import Product
            top_products.append(Product(
                id=product_id,
                **product_data
            ))
        
        top_products.sort(key=lambda x: x.popularity, reverse=True)
        
        # Доходы по месяцам (упрощенная версия)
        revenue_by_month = {}
        for order_data in orders.values():
            created_at = datetime.fromisoformat(order_data.get("created_at", datetime.now().isoformat()))
            month_key = created_at.strftime("%Y-%m")
            revenue_by_month[month_key] = revenue_by_month.get(month_key, 0) + order_data.get("total", 0)
        
        # Рост пользователей (упрощенная версия)
        users = json_manager.load_json("users.json")
        user_growth = []
        for user_id, user_data in users.items():
            created_at = datetime.fromisoformat(user_data.get("created_at", datetime.now().isoformat()))
            user_growth.append({
                "date": created_at.strftime("%Y-%m-%d"),
                "count": 1
            })
        
        return AdminStats(
            users=Statistics(**stats),
            orders=list(orders.values())[:10],  # Последние 10 заказов
            recent_orders=recent_orders[:5],
            top_products=top_products[:10],
            revenue_by_month=revenue_by_month,
            user_growth=user_growth
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка получения данных панели: {str(e)}")


@router.post("/import-catalog")
async def import_catalog(
    file: UploadFile = File(..., description="Excel файл с каталогом"),
    admin_id: str = Depends(verify_admin)
):
    """Импорт каталога из Excel файла"""
    try:
        # Проверяем тип файла
        if not file.filename.endswith(('.xlsx', '.xls')):
            raise HTTPException(status_code=400, detail="Поддерживаются только Excel файлы (.xlsx, .xls)")
        
        # Создаем временный файл
        with tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx') as temp_file:
            content = await file.read()
            temp_file.write(content)
            temp_file_path = temp_file.name
        
        try:
            # Импортируем каталог
            result = import_catalog_from_excel(
                excel_file=temp_file_path,
                catalog_file="data/catalog.json",
                mapping_file="data/brand_mapping.json"
            )
            
            return result
            
        finally:
            # Удаляем временный файл
            if os.path.exists(temp_file_path):
                os.unlink(temp_file_path)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка импорта каталога: {str(e)}")


@router.get("/catalog-info")
async def get_catalog_info(admin_id: str = Depends(verify_admin)):
    """Получение информации о каталоге"""
    try:
        catalog = json_manager.get_catalog()
        brand_mapping = json_manager.load_json("brand_mapping.json")
        
        # Подсчитываем статистику
        total_products = 0
        total_brands = 0
        total_categories = 0
        
        for category_name, category_data in catalog.items():
            total_categories += 1
            for brand_id, brand_data in category_data.items():
                if isinstance(brand_data, dict) and 'products' in brand_data:
                    total_brands += 1
                    total_products += len(brand_data['products'])
        
        return {
            "success": True,
            "catalog_info": {
                "total_categories": total_categories,
                "total_brands": total_brands,
                "total_products": total_products,
                "brand_mapping_count": len(brand_mapping),
                "last_updated": catalog.get("last_updated", "Неизвестно")
            }
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка получения информации о каталоге: {str(e)}")
