"""
API маршруты для заказов
"""
from fastapi import APIRouter, HTTPException, Depends
from typing import List, Optional
from datetime import datetime
import uuid
import requests
import os
from api.models import Order, CartItem, OrderCreate, OrderUpdate
from utils.json_utils import JSONManager

router = APIRouter(prefix="/api/orders", tags=["orders"])
json_manager = JSONManager()

# ID администратора для уведомлений
ADMIN_CHAT_ID = 6234715858
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")

async def update_product_stocks(items: List[CartItem], quantity_change: int):
    """Обновление остатков товаров"""
    try:
        # Загружаем каталог
        catalog = json_manager.load_json("catalog.json")
        if not catalog:
            print("Ошибка загрузки каталога")
            return
        
        # Обновляем остатки для каждого товара
        for item in items:
            product_found = False
            for category_key, category_data in catalog.items():
                for brand_key, brand_data in category_data.items():
                    if "products" in brand_data:
                        products = brand_data["products"]
                        for product in products:
                            if product.get("id") == item.id:
                                # Обновляем остатки
                                current_stock = product.get("stock", 0)
                                new_stock = max(0, current_stock + (quantity_change * item.quantity))
                                product["stock"] = new_stock
                                
                                # Если остатки стали 0, переводим в резерв
                                if new_stock == 0:
                                    product["in_reserve"] = True
                                else:
                                    product["in_reserve"] = False
                                
                                product_found = True
                                print(f"Обновлен остаток товара {item.id}: {current_stock} -> {new_stock}")
                                break
                        if product_found:
                            break
                    if product_found:
                        break
                if product_found:
                    break
        
        # Сохраняем обновленный каталог
        json_manager.save_json("catalog.json", catalog)
        
    except Exception as e:
        print(f"Ошибка обновления остатков: {e}")

def send_telegram_notification(chat_id: int, text: str):
    """Отправляет уведомление в Telegram"""
    try:
        if not BOT_TOKEN:
            print("BOT_TOKEN не настроен, уведомление не отправлено")
            return False
            
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        data = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML"
        }
        
        response = requests.post(url, json=data)
        result = response.json()
        
        if result.get("ok"):
            print(f"Уведомление отправлено в чат {chat_id}")
            return True
        else:
            print(f"Ошибка отправки уведомления: {result}")
            return False
            
    except Exception as e:
        print(f"Ошибка при отправке уведомления: {e}")
        return False

@router.post("/create", response_model=dict)
async def create_order(order_data: OrderCreate):
    """Создание нового заказа"""
    try:
        # Загружаем существующие заказы
        orders_data = json_manager.load_json("orders.json")
        if isinstance(orders_data, list):
            # Конвертируем список в словарь
            orders = {}
            for order in orders_data:
                if isinstance(order, dict) and "id" in order:
                    orders[order["id"]] = order
        else:
            orders = orders_data if isinstance(orders_data, dict) else {}
        
        # Генерируем ID заказа
        order_id = str(uuid.uuid4())[:8]
        
        # Создаем заказ
        order = {
            "id": order_id,
            "user_id": order_data.user_id,
            "items": [item.dict() for item in order_data.items],
            "total": order_data.total,
            "status": "pending",
            "phone": order_data.phone,
            "payment_method": order_data.payment_method,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat()
        }
        
        # Сохраняем заказ
        orders[order_id] = order
        
        # Конвертируем обратно в список для совместимости
        orders_list = list(orders.values())
        json_manager.save_json("orders.json", orders_list)
        
        # Уменьшаем остатки товаров
        await update_product_stocks(order_data.items, -1)
        
        # Отправляем уведомление в Telegram
        try:
            # Получаем информацию о пользователе
            user_data = json_manager.get_user_data(order_data.user_id)
            user_name = "Неизвестный пользователь"
            if user_data:
                first_name = user_data.get("first_name", "")
                last_name = user_data.get("last_name", "")
                username = user_data.get("username", "")
                user_name = f"{first_name} {last_name}".strip()
                if username:
                    user_name += f" (@{username})"
            
            # Формируем список товаров
            items_text = ""
            for item in order_data.items:
                items_text += f"• {item.name} - {item.quantity} шт. ({item.price}₽)\n"
            
            # Формируем сообщение
            phone_text = f"📞 <b>Телефон:</b> {order_data.phone}\n" if order_data.phone else ""
            payment_text = f"💳 <b>Оплата:</b> {order_data.payment_method}\n" if order_data.payment_method else ""
            
            message = f"""🛒 <b>Новый заказ #{order_id}</b>

👤 <b>Покупатель:</b> {user_name}
📅 <b>Дата:</b> {datetime.now().strftime('%d.%m.%Y %H:%M')}
💰 <b>Сумма:</b> {order_data.total}₽
{phone_text}{payment_text}
📦 <b>Товары:</b>
{items_text}

🔄 <b>Статус:</b> Ожидает обработки"""
            
            # Отправляем уведомление
            send_telegram_notification(ADMIN_CHAT_ID, message)
            
        except Exception as e:
            print(f"Ошибка отправки уведомления о заказе: {e}")
        
        return {
            "success": True,
            "order_id": order_id,
            "message": "Заказ успешно создан"
        }
        
    except Exception as e:
        print(f"Error creating order: {e}")
        raise HTTPException(status_code=500, detail=f"Error creating order: {str(e)}")

@router.get("/user/{user_id}", response_model=List[Order])
async def get_user_orders(user_id: str):
    """Получение заказов пользователя"""
    try:
        orders_data = json_manager.load_json("orders.json")
        user_orders = []
        
        # Обрабатываем как список или словарь
        if isinstance(orders_data, list):
            orders = orders_data
        else:
            orders = list(orders_data.values())
        
        for order_data in orders:
            if isinstance(order_data, dict) and order_data.get("user_id") == user_id:
                # Преобразуем items обратно в CartItem объекты
                items = []
                items_data = order_data.get("items", [])
                
                if isinstance(items_data, list):
                    # Новый формат - список объектов
                    for item_data in items_data:
                        if isinstance(item_data, dict):
                            items.append(CartItem(**item_data))
                elif isinstance(items_data, dict):
                    # Старый формат - словарь {product_id: quantity}
                    for item_id, quantity in items_data.items():
                        items.append(CartItem(
                            id=item_id,
                            name=f"Product {item_id}",
                            price=0,  # Цена неизвестна в старом формате
                            quantity=quantity
                        ))
                
                order = Order(
                    id=order_data.get("id", "unknown"),
                    user_id=order_data.get("user_id"),
                    items=items,
                    total=order_data.get("total", 0),
                    status=order_data.get("status", "pending"),
                    phone=order_data.get("phone"),
                    payment_method=order_data.get("payment_method"),
                    created_at=datetime.fromisoformat(order_data.get("created_at", datetime.now().isoformat())),
                    updated_at=datetime.fromisoformat(order_data.get("updated_at", datetime.now().isoformat()))
                )
                user_orders.append(order)
        
        # Сортируем по дате создания (новые сначала)
        user_orders.sort(key=lambda x: x.created_at, reverse=True)
        
        return user_orders
        
    except Exception as e:
        print(f"Ошибка получения заказов пользователя: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка получения заказов: {str(e)}")

@router.get("/{order_id}")
async def get_order(order_id: str):
    """Получение информации о заказе по ID"""
    try:
        orders = json_manager.load_json("orders.json")
        if not orders:
            raise HTTPException(status_code=404, detail="Order not found")
        
        # Если заказы хранятся как список
        if isinstance(orders, list):
            for order in orders:
                if order.get("id") == order_id:
                    return order
        # Если заказы хранятся как словарь по user_id
        else:
            for user_id, user_orders in orders.items():
                if isinstance(user_orders, list):
                    for order in user_orders:
                        if order.get("id") == order_id:
                            return order
                elif isinstance(user_orders, dict) and user_orders.get("id") == order_id:
                    return user_orders
        
        raise HTTPException(status_code=404, detail="Order not found")
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error getting order: {e}")
        raise HTTPException(status_code=500, detail=f"Error getting order: {str(e)}")

@router.put("/{order_id}/status", response_model=dict)
async def update_order_status(order_id: str, status: str):
    """Обновление статуса заказа"""
    try:
        orders = json_manager.load_json("orders.json")
        
        if order_id not in orders:
            raise HTTPException(status_code=404, detail="Заказ не найден")
        
        # Валидация статуса
        valid_statuses = ["pending", "processing", "shipped", "delivered", "cancelled"]
        if status not in valid_statuses:
            raise HTTPException(status_code=400, detail=f"Недопустимый статус. Доступные: {', '.join(valid_statuses)}")
        
        # Обновляем статус
        orders[order_id]["status"] = status
        orders[order_id]["updated_at"] = datetime.now().isoformat()
        
        json_manager.save_json("orders.json", orders)
        
        # Отправляем уведомление об изменении статуса
        try:
            order_data = orders[order_id]
            user_data = json_manager.get_user_data(order_data.get("user_id", ""))
            user_name = "Неизвестный пользователь"
            if user_data:
                first_name = user_data.get("first_name", "")
                last_name = user_data.get("last_name", "")
                username = user_data.get("username", "")
                user_name = f"{first_name} {last_name}".strip()
                if username:
                    user_name += f" (@{username})"
            
            status_text = {
                "pending": "⏳ Ожидает обработки",
                "processing": "🔄 В обработке", 
                "shipped": "🚚 Отправлен",
                "delivered": "✅ Доставлен",
                "cancelled": "❌ Отменен"
            }.get(status, status)
            
            message = f"""📋 <b>Обновление заказа #{order_id}</b>

👤 <b>Покупатель:</b> {user_name}
💰 <b>Сумма:</b> {order_data.get('total', 0)}₽
🔄 <b>Новый статус:</b> {status_text}
📅 <b>Обновлено:</b> {datetime.now().strftime('%d.%m.%Y %H:%M')}"""
            
            send_telegram_notification(ADMIN_CHAT_ID, message)
            
        except Exception as e:
            print(f"Ошибка отправки уведомления об изменении статуса: {e}")
        
        return {
            "success": True,
            "order_id": order_id,
            "status": status,
            "message": "Статус заказа обновлен"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Ошибка обновления статуса заказа: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка обновления статуса: {str(e)}")

@router.post("/{order_id}/cancel", response_model=dict)
async def cancel_order(order_id: str):
    """Отмена заказа"""
    try:
        orders = json_manager.load_json("orders.json")
        
        if not orders:
            raise HTTPException(status_code=404, detail="Заказ не найден")
        
        # Ищем заказ по ID
        order_found = False
        if isinstance(orders, list):
            for order in orders:
                if order.get("id") == order_id:
                    # Проверяем, можно ли отменить заказ
                    if order.get("status") in ["shipped", "delivered", "cancelled"]:
                        raise HTTPException(status_code=400, detail="Заказ нельзя отменить")
                    
                    # Отменяем заказ
                    order["status"] = "cancelled"
                    order["updated_at"] = datetime.now().isoformat()
                    order_found = True
                    break
        else:
            # Если заказы хранятся как словарь по user_id
            for user_id, user_orders in orders.items():
                if isinstance(user_orders, list):
                    for order in user_orders:
                        if order.get("id") == order_id:
                            # Проверяем, можно ли отменить заказ
                            if order.get("status") in ["shipped", "delivered", "cancelled"]:
                                raise HTTPException(status_code=400, detail="Заказ нельзя отменить")
                            
                            # Отменяем заказ
                            order["status"] = "cancelled"
                            order["updated_at"] = datetime.now().isoformat()
                            order_found = True
                            break
                    if order_found:
                        break
                elif isinstance(user_orders, dict) and user_orders.get("id") == order_id:
                    # Проверяем, можно ли отменить заказ
                    if user_orders.get("status") in ["shipped", "delivered", "cancelled"]:
                        raise HTTPException(status_code=400, detail="Заказ нельзя отменить")
                    
                    # Отменяем заказ
                    user_orders["status"] = "cancelled"
                    user_orders["updated_at"] = datetime.now().isoformat()
                    order_found = True
                    break
        
        if not order_found:
            raise HTTPException(status_code=404, detail="Заказ не найден")
        
        json_manager.save_json("orders.json", orders)
        
        return {
            "success": True,
            "order_id": order_id,
            "message": "Заказ отменен"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Ошибка отмены заказа: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка отмены заказа: {str(e)}")

@router.get("/", response_model=List[Order])
async def get_all_orders(
    limit: int = 100,
    status: Optional[str] = None
):
    """Получение всех заказов (для админа)"""
    try:
        orders = json_manager.load_json("orders.json")
        orders_list = []
        
        for order_id, order_data in orders.items():
            # Фильтр по статусу
            if status and order_data.get("status") != status:
                continue
            
            # Преобразуем items обратно в CartItem объекты
            items = []
            for item_data in order_data.get("items", []):
                items.append(CartItem(**item_data))
            
            order = Order(
                id=order_id,
                user_id=order_data.get("user_id"),
                items=items,
                total=order_data.get("total", 0),
                status=order_data.get("status", "pending"),
                phone=order_data.get("phone"),
                payment_method=order_data.get("payment_method"),
                created_at=datetime.fromisoformat(order_data.get("created_at", datetime.now().isoformat())),
                updated_at=datetime.fromisoformat(order_data.get("updated_at", datetime.now().isoformat()))
            )
            orders_list.append(order)
        
        # Сортируем по дате создания (новые сначала)
        orders_list.sort(key=lambda x: x.created_at, reverse=True)
        
        return orders_list[:limit]
        
    except Exception as e:
        print(f"Ошибка получения всех заказов: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка получения заказов: {str(e)}")

@router.post("/{order_id}/update", response_model=dict)
async def update_order(order_id: str, update_data: dict):
    """Обновление заказа"""
    try:
        orders_data = json_manager.load_json("orders.json")
        
        # Находим заказ
        if isinstance(orders_data, list):
            orders = orders_data
        else:
            orders = list(orders_data.values())
        
        order_found = False
        for order in orders:
            if order.get("id") == order_id:
                # Обновляем заказ
                order["items"] = update_data.get("items", order.get("items", []))
                order["total"] = update_data.get("total", order.get("total", 0))
                order["updated_at"] = datetime.now().isoformat()
                order_found = True
                break
        
        if not order_found:
            raise HTTPException(status_code=404, detail="Order not found")
        
        # Сохраняем обновленные данные
        if isinstance(orders_data, list):
            json_manager.save_json("orders.json", orders)
        else:
            orders_dict = {}
            for order in orders:
                if isinstance(order, dict) and "id" in order:
                    orders_dict[order["id"]] = order
            json_manager.save_json("orders.json", orders_dict)
        
        return {"success": True, "message": "Order updated successfully"}
        
    except Exception as e:
        print(f"Error updating order: {e}")
        raise HTTPException(status_code=500, detail=f"Error updating order: {str(e)}")

