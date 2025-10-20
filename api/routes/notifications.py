"""
API для управления подписками на уведомления
"""
from fastapi import APIRouter, HTTPException, Query
from typing import List, Optional
from api.models import NotificationSubscription
from utils.json_utils import JSONManager
from datetime import datetime
import json

router = APIRouter(prefix="/api/notifications", tags=["notifications"])
json_manager = JSONManager()


@router.post("/subscribe")
async def subscribe_to_notifications(user_id: str, product_id: str):
    """Подписка на уведомления о поступлении товара"""
    try:
        # Загружаем существующие подписки
        subscriptions = json_manager.load_json("notifications.json")
        
        # Проверяем, есть ли уже подписка
        subscription_key = f"{user_id}_{product_id}"
        if subscription_key in subscriptions:
            return {"message": "Вы уже подписаны на уведомления об этом товаре", "subscribed": True}
        
        # Создаем новую подписку
        subscription = NotificationSubscription(
            user_id=user_id,
            product_id=product_id
        )
        
        subscriptions[subscription_key] = subscription.dict()
        json_manager.save_json("notifications.json", subscriptions)
        
        return {"message": "Вы успешно подписались на уведомления о поступлении товара!", "subscribed": True}
        
    except Exception as e:
        print(f"Ошибка подписки на уведомления: {e}")
        raise HTTPException(status_code=500, detail="Ошибка подписки на уведомления")


@router.delete("/unsubscribe")
async def unsubscribe_from_notifications(user_id: str, product_id: str):
    """Отписка от уведомлений о поступлении товара"""
    try:
        # Загружаем существующие подписки
        subscriptions = json_manager.load_json("notifications.json")
        
        # Удаляем подписку
        subscription_key = f"{user_id}_{product_id}"
        if subscription_key in subscriptions:
            del subscriptions[subscription_key]
            json_manager.save_json("notifications.json", subscriptions)
            return {"message": "Вы отписались от уведомлений об этом товаре", "subscribed": False}
        else:
            return {"message": "Подписка не найдена", "subscribed": False}
        
    except Exception as e:
        print(f"Ошибка отписки от уведомлений: {e}")
        raise HTTPException(status_code=500, detail="Ошибка отписки от уведомлений")


@router.get("/user/{user_id}")
async def get_user_subscriptions(user_id: str):
    """Получение подписок пользователя"""
    try:
        subscriptions = json_manager.load_json("notifications.json")
        
        user_subscriptions = []
        for key, subscription in subscriptions.items():
            if subscription.get("user_id") == user_id and subscription.get("is_active", True):
                user_subscriptions.append(subscription)
        
        return {"subscriptions": user_subscriptions}
        
    except Exception as e:
        print(f"Ошибка получения подписок: {e}")
        return {"subscriptions": []}


@router.get("/product/{product_id}")
async def get_product_subscribers(product_id: str):
    """Получение подписчиков на товар"""
    try:
        subscriptions = json_manager.load_json("notifications.json")
        
        subscribers = []
        for key, subscription in subscriptions.items():
            if subscription.get("product_id") == product_id and subscription.get("is_active", True):
                subscribers.append(subscription)
        
        return {"subscribers": subscribers}
        
    except Exception as e:
        print(f"Ошибка получения подписчиков: {e}")
        return {"subscribers": []}
