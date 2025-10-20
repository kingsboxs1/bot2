"""
API маршруты для пользователей
"""
from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from api.models import User
from utils.json_utils import JSONManager
import json
from datetime import datetime

router = APIRouter(prefix="/api/users", tags=["users"])

# Создаем экземпляр менеджера JSON
json_manager = JSONManager()


@router.post("/update", response_model=dict)
async def update_user(
    user_id: str = Query(..., description="ID пользователя"),
    first_name: Optional[str] = Query(None, description="Имя"),
    last_name: Optional[str] = Query(None, description="Фамилия"),
    username: Optional[str] = Query(None, description="Username")
):
    """Обновление данных пользователя"""
    try:
        users = json_manager.load_json("users.json")
        
        if user_id not in users:
            raise HTTPException(status_code=404, detail="Пользователь не найден")
        
        # Обновляем данные
        user_data = users[user_id]
        if first_name is not None:
            user_data["first_name"] = first_name
        if last_name is not None:
            user_data["last_name"] = last_name
        if username is not None:
            user_data["username"] = username
        
        user_data["updated_at"] = datetime.now().isoformat()
        
        # Сохраняем обновленные данные
        users[user_id] = user_data
        success = json_manager.save_json("users.json", users)
        
        if success:
            return {
                "success": True,
                "message": "Профиль обновлен",
                "user": user_data
            }
        else:
            return {
                "success": False,
                "message": "Ошибка сохранения профиля"
            }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка обновления профиля: {str(e)}")


@router.get("/profile", response_model=User)
async def get_user_profile(user_id: str = Query(..., description="ID пользователя")):
    """Получение профиля пользователя"""
    try:
        users = json_manager.load_json("users.json")
        
        if user_id not in users:
            raise HTTPException(status_code=404, detail="Пользователь не найден")
        
        user_data = users[user_id]
        return User(**user_data)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка получения профиля: {str(e)}")


@router.get("/check-status", response_model=dict)
async def check_user_status(user_id: str = Query(..., description="ID пользователя")):
    """Проверка статуса пользователя (заблокирован или нет)"""
    try:
        users = json_manager.load_json("users.json")
        
        if user_id not in users:
            return {
                "exists": False,
                "is_blocked": False,
                "message": "Пользователь не найден"
            }
        
        user_data = users[user_id]
        is_blocked = user_data.get("is_blocked", False)
        
        return {
            "exists": True,
            "is_blocked": is_blocked,
            "message": "Пользователь заблокирован" if is_blocked else "Пользователь активен"
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка проверки статуса: {str(e)}")


@router.get("/list", response_model=dict)
async def get_users_list(
    page: int = Query(1, description="Номер страницы"),
    limit: int = Query(20, description="Количество пользователей на странице"),
    search: str = Query("", description="Поиск по имени или username")
):
    """Получение списка пользователей с пагинацией и поиском"""
    try:
        users = json_manager.load_json("users.json")
        users_list = []
        
        # Преобразуем в список
        for user_id, user_data in users.items():
            users_list.append({
                "id": user_id,
                "username": user_data.get("username", ""),
                "first_name": user_data.get("first_name", ""),
                "last_name": user_data.get("last_name", ""),
                "last_activity": user_data.get("last_activity", ""),
                "created_at": user_data.get("created_at", ""),
                "is_blocked": user_data.get("is_blocked", False)
            })
        
        # Фильтрация по поиску
        if search:
            search_lower = search.lower()
            users_list = [
                user for user in users_list
                if (search_lower in user["first_name"].lower() or
                    search_lower in user["last_name"].lower() or
                    search_lower in user["username"].lower())
            ]
        
        # Сортировка по дате последней активности (новые сначала)
        users_list.sort(key=lambda x: x["last_activity"], reverse=True)
        
        # Пагинация
        total_users = len(users_list)
        start_index = (page - 1) * limit
        end_index = start_index + limit
        paginated_users = users_list[start_index:end_index]
        
        return {
            "users": paginated_users,
            "total": total_users,
            "page": page,
            "limit": limit,
            "pages": (total_users + limit - 1) // limit
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка получения списка пользователей: {str(e)}")


@router.post("/block", response_model=dict)
async def block_user(user_id: str = Query(..., description="ID пользователя")):
    """Блокировка пользователя"""
    try:
        users = json_manager.load_json("users.json")
        
        if user_id not in users:
            raise HTTPException(status_code=404, detail="Пользователь не найден")
        
        users[user_id]["is_blocked"] = True
        users[user_id]["blocked_at"] = datetime.now().isoformat()
        
        success = json_manager.save_json("users.json", users)
        
        if success:
            return {
                "success": True,
                "message": "Пользователь заблокирован"
            }
        else:
            return {
                "success": False,
                "message": "Ошибка блокировки пользователя"
            }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка блокировки пользователя: {str(e)}")


@router.post("/unblock", response_model=dict)
async def unblock_user(user_id: str = Query(..., description="ID пользователя")):
    """Разблокировка пользователя"""
    try:
        users = json_manager.load_json("users.json")
        
        if user_id not in users:
            raise HTTPException(status_code=404, detail="Пользователь не найден")
        
        users[user_id]["is_blocked"] = False
        users[user_id].pop("blocked_at", None)
        
        success = json_manager.save_json("users.json", users)
        
        if success:
            return {
                "success": True,
                "message": "Пользователь разблокирован"
            }
        else:
            return {
                "success": False,
                "message": "Ошибка разблокировки пользователя"
            }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка разблокировки пользователя: {str(e)}")


@router.delete("/delete", response_model=dict)
async def delete_user(user_id: str = Query(..., description="ID пользователя")):
    """Удаление пользователя (только для админа)"""
    try:
        users = json_manager.load_json("users.json")
        
        if user_id not in users:
            raise HTTPException(status_code=404, detail="Пользователь не найден")
        
        # Удаляем пользователя
        del users[user_id]
        success = json_manager.save_json("users.json", users)
        
        if success:
            return {
                "success": True,
                "message": "Пользователь удален"
            }
        else:
            return {
                "success": False,
                "message": "Ошибка удаления пользователя"
            }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка удаления пользователя: {str(e)}")

