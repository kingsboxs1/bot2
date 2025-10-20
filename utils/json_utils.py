"""
Утилиты для работы с JSON файлами
"""
import json
import os
from typing import Any, Dict, List, Optional, Union
from datetime import datetime


class JSONManager:
    """Менеджер для работы с JSON файлами"""
    
    def __init__(self, data_dir: str = "data"):
        """
        Инициализация менеджера JSON
        
        Args:
            data_dir: Директория с JSON файлами
        """
        self.data_dir = data_dir
        self.ensure_data_dir()
    
    def ensure_data_dir(self) -> None:
        """Создание директории для данных если она не существует"""
        if not os.path.exists(self.data_dir):
            os.makedirs(self.data_dir)
            print(f"Создана директория: {self.data_dir}")
    
    def load_json(self, filename: str) -> Dict[str, Any]:
        """
        Загрузка данных из JSON файла
        
        Args:
            filename: Имя файла (с расширением .json)
            
        Returns:
            Словарь с данными или пустой словарь если файл не найден
        """
        filepath = os.path.join(self.data_dir, filename)
        
        try:
            if os.path.exists(filepath):
                with open(filepath, 'r', encoding='utf-8') as file:
                    data = json.load(file)
                    print(f"Загружен файл: {filename}")
                    return data
            else:
                print(f"Файл не найден: {filename}, создаю пустой")
                return {}
        except json.JSONDecodeError as e:
            print(f"Ошибка парсинга JSON в файле {filename}: {e}")
            return {}
        except Exception as e:
            print(f"Ошибка загрузки файла {filename}: {e}")
            return {}
    
    def save_json(self, filename: str, data: Union[Dict[str, Any], List[Any]]) -> bool:
        """
        Сохранение данных в JSON файл
        
        Args:
            filename: Имя файла (с расширением .json)
            data: Данные для сохранения
            
        Returns:
            True если сохранение успешно
        """
        filepath = os.path.join(self.data_dir, filename)
        
        try:
            with open(filepath, 'w', encoding='utf-8') as file:
                json.dump(data, file, ensure_ascii=False, indent=2)
                print(f"Сохранен файл: {filename}")
                return True
        except Exception as e:
            print(f"Ошибка сохранения файла {filename}: {e}")
            return False
    
    def get_user_data(self, user_id: Union[str, int]) -> Dict[str, Any]:
        """
        Получение данных пользователя
        
        Args:
            user_id: ID пользователя
            
        Returns:
            Данные пользователя или пустой словарь
        """
        users = self.load_json("users.json")
        user_data = users.get(str(user_id), {})
        if user_data:
            user_data["id"] = str(user_id)  # Добавляем ID в данные пользователя
        return user_data
    
    def save_user_data(self, user_id: Union[str, int], user_data: Dict[str, Any]) -> bool:
        """
        Сохранение данных пользователя
        
        Args:
            user_id: ID пользователя
            user_data: Данные пользователя
            
        Returns:
            True если сохранение успешно
        """
        users = self.load_json("users.json")
        users[str(user_id)] = user_data
        return self.save_json("users.json", users)
    
    def get_catalog(self) -> Dict[str, Any]:
        """Получение каталога товаров - ОТКЛЮЧЕНО АВТОПРЕОБРАЗОВАНИЕ"""
        try:
            # Просто возвращаем оригинальную структуру каталога БЕЗ преобразования
            catalog = self.load_json("catalog.json")
            
            # Если каталог содержит метаданные импорта, очищаем их
            if "success" in catalog or "message" in catalog or "imported_at" in catalog:
                print("Обнаружены метаданные импорта в каталоге, очищаем каталог")
                empty_catalog = {}
                self.save_json("catalog.json", empty_catalog)
                return {}
            
            # Возвращаем каталог как есть, без преобразования
            return catalog
            
        except Exception as e:
            print(f"Ошибка в get_catalog: {e}")
            # Возвращаем пустой каталог в случае ошибки
            return {}
    
    def get_brand_indicators(self) -> Dict[str, Any]:
        """Получение индикаторов брендов"""
        return self.load_json("brand_indicators.json")
    
    def get_orders(self) -> Union[Dict[str, Any], List[Any]]:
        """Получение заказов"""
        return self.load_json("orders.json")
    
    def save_order(self, order_id: str, order_data: Dict[str, Any]) -> bool:
        """
        Сохранение заказа
        
        Args:
            order_id: ID заказа
            order_data: Данные заказа
            
        Returns:
            True если сохранение успешно
        """
        orders_data = self.get_orders()
        
        # Конвертируем список в словарь для обновления
        if isinstance(orders_data, list):
            orders = {}
            for order in orders_data:
                if isinstance(order, dict) and "id" in order:
                    orders[order["id"]] = order
        else:
            orders = orders_data
            
        orders[order_id] = order_data
        
        # Конвертируем обратно в список
        orders_list = list(orders.values())
        return self.save_json("orders.json", orders_list)
    
    def get_favorites(self) -> Dict[str, Any]:
        """Получение избранного"""
        return self.load_json("favorites.json")
    
    def add_to_favorites(self, user_id: Union[str, int], product_id: str) -> bool:
        """
        Добавление товара в избранное
        
        Args:
            user_id: ID пользователя
            product_id: ID товара
            
        Returns:
            True если добавление успешно
        """
        favorites = self.get_favorites()
        user_id_str = str(user_id)
        
        if user_id_str not in favorites:
            favorites[user_id_str] = []
        
        if product_id not in favorites[user_id_str]:
            favorites[user_id_str].append(product_id)
            return self.save_json("favorites.json", favorites)
        
        return True
    
    def remove_from_favorites(self, user_id: Union[str, int], product_id: str) -> bool:
        """
        Удаление товара из избранного
        
        Args:
            user_id: ID пользователя
            product_id: ID товара
            
        Returns:
            True если удаление успешно
        """
        favorites = self.get_favorites()
        user_id_str = str(user_id)
        
        if user_id_str in favorites and product_id in favorites[user_id_str]:
            favorites[user_id_str].remove(product_id)
            return self.save_json("favorites.json", favorites)
        
        return True
    
    def get_user_favorites(self, user_id: Union[str, int]) -> List[str]:
        """
        Получение избранных товаров пользователя
        
        Args:
            user_id: ID пользователя
            
        Returns:
            Список ID избранных товаров
        """
        favorites = self.get_favorites()
        return favorites.get(str(user_id), [])
    
    def is_in_favorites(self, user_id: Union[str, int], product_id: str) -> bool:
        """
        Проверка наличия товара в избранном
        
        Args:
            user_id: ID пользователя
            product_id: ID товара
            
        Returns:
            True если товар в избранном
        """
        user_favorites = self.get_user_favorites(user_id)
        return product_id in user_favorites
    
    def get_product_by_id(self, product_id: str) -> Optional[Dict[str, Any]]:
        """
        Получение товара по ID
        
        Args:
            product_id: ID товара
            
        Returns:
            Данные товара или None
        """
        catalog = self.get_catalog()
        return catalog.get("products", {}).get(product_id)
    
    def get_brand_by_id(self, brand_id: str) -> Optional[Dict[str, Any]]:
        """
        Получение бренда по ID
        
        Args:
            brand_id: ID бренда
            
        Returns:
            Данные бренда или None
        """
        catalog = self.get_catalog()
        return catalog.get("brands", {}).get(brand_id)
    
    def get_category_by_id(self, category_id: str) -> Optional[Dict[str, Any]]:
        """
        Получение категории по ID
        
        Args:
            category_id: ID категории
            
        Returns:
            Данные категории или None
        """
        catalog = self.get_catalog()
        return catalog.get("categories", {}).get(category_id)
    
    def search_products(self, query: str) -> List[Dict[str, Any]]:
        """
        Поиск товаров по запросу
        
        Args:
            query: Поисковый запрос
            
        Returns:
            Список найденных товаров
        """
        catalog = self.get_catalog()
        products = catalog.get("products", {})
        query_lower = query.lower()
        
        results = []
        for product_id, product in products.items():
            # Поиск по названию, описанию и вкусу
            searchable_text = f"{product.get('name', '')} {product.get('description', '')} {product.get('flavor', '')}".lower()
            
            if query_lower in searchable_text:
                results.append({
                    "id": product_id,
                    **product
                })
        
        return results
    
    def get_products_by_category(self, category_id: str) -> List[Dict[str, Any]]:
        """
        Получение товаров по категории
        
        Args:
            category_id: ID категории
            
        Returns:
            Список товаров категории
        """
        catalog = self.get_catalog()
        products = catalog.get("products", {})
        
        results = []
        for product_id, product in products.items():
            if product.get("category_id") == category_id:
                results.append({
                    "id": product_id,
                    **product
                })
        
        return results
    
    def get_products_by_brand(self, brand_id: str) -> List[Dict[str, Any]]:
        """
        Получение товаров по бренду
        
        Args:
            brand_id: ID бренда
            
        Returns:
            Список товаров бренда
        """
        catalog = self.get_catalog()
        products = catalog.get("products", {})
        
        results = []
        for product_id, product in products.items():
            if product.get("brand_id") == brand_id:
                results.append({
                    "id": product_id,
                    **product
                })
        
        return results
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Получение статистики
        
        Returns:
            Словарь со статистикой
        """
        # Загружаем пользователей из users.json
        users = self.load_json("users.json")
            
        orders = self.get_orders()
        favorites = self.get_favorites()
        catalog = self.get_catalog()
        
        # Подсчет статистики
        total_users = len(users)
        
        # Обрабатываем заказы как список или словарь
        if isinstance(orders, list):
            total_orders = len(orders)
        else:
            total_orders = len(orders)
            
        total_products = len(catalog.get("products", {}))
        
        # Популярные товары
        popular_products = []
        for product_id, product in catalog.get("products", {}).items():
            popular_products.append({
                "id": product_id,
                "name": product.get("name", ""),
                "popularity": product.get("popularity", 0)
            })
        
        popular_products.sort(key=lambda x: x["popularity"], reverse=True)
        
        # Общая сумма заказов
        total_revenue = 0
        # Обрабатываем заказы как список или словарь
        if isinstance(orders, list):
            orders_list = orders
        else:
            orders_list = list(orders.values())
            
        for order in orders_list:
            total_revenue += order.get("total", 0)
        
        return {
            "total_users": total_users,
            "total_orders": total_orders,
            "total_products": total_products,
            "total_revenue": total_revenue,
            "popular_products": popular_products[:10],  # Топ 10
            "generated_at": datetime.now().isoformat()
        }


def create_json_manager(data_dir: str = "data") -> JSONManager:
    """
    Создание экземпляра JSONManager
    
    Args:
        data_dir: Директория с JSON файлами
        
    Returns:
        Экземпляр JSONManager
    """
    return JSONManager(data_dir)


if __name__ == "__main__":
    # Тестирование утилит
    manager = create_json_manager()
    
    # Тест загрузки каталога
    catalog = manager.get_catalog()
    print(f"📦 Загружено товаров: {len(catalog.get('products', {}))}")
    
    # Тест поиска
    results = manager.search_products("клубника")
    print(f"🔍 Найдено товаров по запросу 'клубника': {len(results)}")
    
    # Тест статистики
    stats = manager.get_statistics()
    print(f"📊 Статистика: {stats}")
