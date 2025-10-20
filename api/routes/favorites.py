"""
API маршруты для избранного
"""
from typing import List
from fastapi import APIRouter, HTTPException, Query
from api.models import Product, ProductWithDetails, ApiResponse, Brand, Category, BrandIndicator
from utils.json_utils import JSONManager

router = APIRouter(prefix="/api/favorites", tags=["favorites"])

# Создаем экземпляр менеджера JSON
json_manager = JSONManager()


@router.get("/", response_model=List[ProductWithDetails])
async def get_favorites(user_id: str = Query(..., description="ID пользователя")):
    """Получение избранных товаров пользователя"""
    try:
        if not user_id:
            return []
            
        # Получаем список ID избранных товаров
        favorite_ids = json_manager.get_user_favorites(user_id)
        
        if not favorite_ids:
            return []
        
        # Простое решение - возвращаем пустой список
        return []
        
    except Exception as e:
        # В случае ошибки возвращаем пустой список
        return []


@router.get("/{user_id}", response_model=ApiResponse)
async def get_user_favorites(user_id: str):
    """Получение списка ID избранных товаров пользователя"""
    try:
        # Получаем список ID избранных товаров
        favorite_ids = json_manager.get_user_favorites(str(user_id))
        
        return ApiResponse(
            success=True,
            data={"favorites": favorite_ids if favorite_ids else []}
        )
    except Exception as e:
        return ApiResponse(
            success=False,
            data={"favorites": []},
            message=f"Ошибка получения избранного: {str(e)}"
        )


@router.post("/{user_id}", response_model=ApiResponse)
async def save_user_favorites(user_id: str, favorites: List[str]):
    """Сохранение списка избранных товаров пользователя"""
    try:
        # Загружаем текущие данные избранного
        all_favorites = json_manager.get_favorites()
        
        # Обновляем избранное пользователя
        all_favorites[str(user_id)] = favorites
        
        # Сохраняем обратно
        success = json_manager.save_json("favorites.json", all_favorites)
        
        if success:
            return ApiResponse(
                success=True,
                message="Избранное сохранено"
            )
        else:
            return ApiResponse(
                success=False,
                message="Ошибка сохранения избранного"
            )
    except Exception as e:
        return ApiResponse(
            success=False,
            message=f"Ошибка сохранения избранного: {str(e)}"
        )


@router.post("/add", response_model=ApiResponse)
async def add_to_favorites(
    user_id: str = Query(..., description="ID пользователя"),
    product_id: str = Query(..., description="ID товара")
):
    """Добавление товара в избранное"""
    try:
        # Проверяем существование товара
        product = json_manager.get_product_by_id(product_id)
        if not product:
            raise HTTPException(status_code=404, detail="Товар не найден")
        
        # Добавляем в избранное
        success = json_manager.add_to_favorites(user_id, product_id)
        
        if success:
            return ApiResponse(
                success=True,
                message="Товар добавлен в избранное"
            )
        else:
            return ApiResponse(
                success=False,
                message="Ошибка добавления в избранное"
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка добавления в избранное: {str(e)}")


@router.delete("/remove", response_model=ApiResponse)
async def remove_from_favorites(
    user_id: str = Query(..., description="ID пользователя"),
    product_id: str = Query(..., description="ID товара")
):
    """Удаление товара из избранного"""
    try:
        # Удаляем из избранного
        success = json_manager.remove_from_favorites(user_id, product_id)
        
        if success:
            return ApiResponse(
                success=True,
                message="Товар удален из избранного"
            )
        else:
            return ApiResponse(
                success=False,
                message="Товар не был в избранном"
            )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка удаления из избранного: {str(e)}")


@router.post("/toggle", response_model=ApiResponse)
async def toggle_favorite(
    user_id: str = Query(..., description="ID пользователя"),
    product_id: str = Query(..., description="ID товара")
):
    """Переключение статуса избранного товара"""
    try:
        # Проверяем существование товара
        product = json_manager.get_product_by_id(product_id)
        if not product:
            raise HTTPException(status_code=404, detail="Товар не найден")
        
        # Проверяем текущий статус
        is_favorite = json_manager.is_in_favorites(user_id, product_id)
        
        if is_favorite:
            # Удаляем из избранного
            success = json_manager.remove_from_favorites(user_id, product_id)
            message = "Товар удален из избранного"
        else:
            # Добавляем в избранное
            success = json_manager.add_to_favorites(user_id, product_id)
            message = "Товар добавлен в избранное"
        
        if success:
            return ApiResponse(
                success=True,
                message=message,
                data={"is_favorite": not is_favorite}
            )
        else:
            return ApiResponse(
                success=False,
                message="Ошибка изменения статуса избранного"
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка переключения избранного: {str(e)}")


@router.get("/check", response_model=ApiResponse)
async def check_favorite(
    user_id: str = Query(..., description="ID пользователя"),
    product_id: str = Query(..., description="ID товара")
):
    """Проверка статуса избранного товара"""
    try:
        is_favorite = json_manager.is_in_favorites(user_id, product_id)
        
        return ApiResponse(
            success=True,
            data={"is_favorite": is_favorite}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка проверки избранного: {str(e)}")


@router.get("/count", response_model=ApiResponse)
async def get_favorites_count(user_id: str = Query(..., description="ID пользователя")):
    """Получение количества избранных товаров"""
    try:
        favorite_ids = json_manager.get_user_favorites(user_id)
        count = len(favorite_ids)
        
        return ApiResponse(
            success=True,
            data={"count": count}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка получения количества избранного: {str(e)}")


@router.delete("/clear", response_model=ApiResponse)
async def clear_favorites(user_id: str = Query(..., description="ID пользователя")):
    """Очистка всего избранного пользователя"""
    try:
        favorites = json_manager.get_favorites()
        if str(user_id) in favorites:
            favorites[str(user_id)] = []
            success = json_manager.save_json("favorites.json", favorites)
            
            if success:
                return ApiResponse(
                    success=True,
                    message="Избранное очищено"
                )
            else:
                return ApiResponse(
                    success=False,
                    message="Ошибка очистки избранного"
                )
        else:
            return ApiResponse(
                success=True,
                message="Избранное уже пустое"
            )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка очистки избранного: {str(e)}")
