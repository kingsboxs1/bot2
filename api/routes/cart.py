"""
API маршруты для корзины
"""
from fastapi import APIRouter, HTTPException
from typing import List, Dict, Any
import json
from utils.json_utils import JSONManager

router = APIRouter(prefix="/api/cart", tags=["cart"])
json_manager = JSONManager()

@router.get("/{user_id}", response_model=dict)
async def get_cart(user_id: str):
    """Получение корзины пользователя"""
    try:
        cart_data = json_manager.load_json("cart.json")
        
        # Если файл не существует или пустой, возвращаем пустую корзину
        if not cart_data or user_id not in cart_data:
            return {
                "success": True,
                "cart": []
            }
        
        return {
            "success": True,
            "cart": cart_data.get(user_id, [])
        }
        
    except Exception as e:
        print(f"Ошибка получения корзины: {e}")
        return {
            "success": True,
            "cart": []
        }

@router.post("/{user_id}", response_model=dict)
async def save_cart(user_id: str, cart_items: List[Dict[str, Any]]):
    """Сохранение корзины пользователя"""
    try:
        cart_data = json_manager.load_json("cart.json")
        
        if not cart_data:
            cart_data = {}
        
        cart_data[user_id] = cart_items
        
        json_manager.save_json("cart.json", cart_data)
        
        return {
            "success": True,
            "message": "Корзина сохранена"
        }
        
    except Exception as e:
        print(f"Ошибка сохранения корзины: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка сохранения корзины: {str(e)}")

@router.delete("/{user_id}", response_model=dict)
async def clear_cart(user_id: str):
    """Очистка корзины пользователя"""
    try:
        cart_data = json_manager.load_json("cart.json")
        
        if cart_data and user_id in cart_data:
            del cart_data[user_id]
            json_manager.save_json("cart.json", cart_data)
        
        return {
            "success": True,
            "message": "Корзина очищена"
        }
        
    except Exception as e:
        print(f"Ошибка очистки корзины: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка очистки корзины: {str(e)}")

