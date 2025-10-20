"""
Модели данных для API
"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime


class User(BaseModel):
    """Модель пользователя"""
    id: str
    username: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    photo_url: Optional[str] = None
    is_premium: Optional[bool] = False
    created_at: datetime = Field(default_factory=datetime.now)
    last_activity: datetime = Field(default_factory=datetime.now)


class NotificationSubscription(BaseModel):
    """Модель подписки на уведомления"""
    user_id: str
    product_id: str
    created_at: datetime = Field(default_factory=datetime.now)
    is_active: bool = True


class Product(BaseModel):
    """Модель товара"""
    id: str
    name: str
    brand_id: str
    category_id: str
    description: str
    flavor: str
    strength: str
    price: int
    image: str
    volume: str
    pg_vg: str
    in_stock: bool
    popularity: int = 0


class Brand(BaseModel):
    """Модель бренда"""
    id: str
    name: str
    category_id: str
    description: str
    image: str


class Category(BaseModel):
    """Модель категории"""
    id: str
    name: str
    description: str
    image: str


class CartItem(BaseModel):
    """Модель элемента корзины"""
    id: str
    name: str
    price: int
    quantity: int


class Order(BaseModel):
    """Модель заказа"""
    id: str
    user_id: str
    items: List[CartItem]
    total: int
    status: str = "pending"
    phone: Optional[str] = None
    payment_method: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)


class OrderCreate(BaseModel):
    """Модель для создания заказа"""
    user_id: str
    items: List[CartItem]
    total: int
    phone: Optional[str] = None
    payment_method: Optional[str] = None


class OrderUpdate(BaseModel):
    """Модель для обновления заказа"""
    status: str


class FavoriteItem(BaseModel):
    """Модель избранного"""
    user_id: str
    product_id: str
    added_at: datetime = Field(default_factory=datetime.now)


class SearchRequest(BaseModel):
    """Модель поискового запроса"""
    query: str
    category_id: Optional[str] = None
    brand_id: Optional[str] = None
    min_price: Optional[int] = None
    max_price: Optional[int] = None
    in_stock_only: bool = True


class SearchResponse(BaseModel):
    """Модель ответа поиска"""
    products: List[Product]
    total: int
    page: int = 1
    per_page: int = 20


class Statistics(BaseModel):
    """Модель статистики"""
    total_users: int
    total_orders: int
    total_products: int
    total_revenue: int
    popular_products: List[Dict[str, Any]]
    generated_at: datetime


class TelegramInitData(BaseModel):
    """Модель данных инициализации Telegram"""
    query_id: Optional[str] = None
    user: Optional[Dict[str, Any]] = None
    auth_date: Optional[int] = None
    hash: Optional[str] = None


class AuthResponse(BaseModel):
    """Модель ответа авторизации"""
    success: bool
    user: Optional[User] = None
    message: Optional[str] = None


class ApiResponse(BaseModel):
    """Базовая модель ответа API"""
    success: bool
    message: Optional[str] = None
    data: Optional[Any] = None


class ErrorResponse(BaseModel):
    """Модель ошибки API"""
    success: bool = False
    error: str
    details: Optional[str] = None


class WebAppConfig(BaseModel):
    """Модель конфигурации WebApp"""
    bot_username: str
    webapp_url: str
    api_url: str
    version: str = "1.0.0"


class BrandIndicator(BaseModel):
    """Модель индикатора бренда"""
    name: str
    indicator: str
    color: str
    description: str


class ProductWithDetails(Product):
    """Модель товара с деталями"""
    brand: Optional[Brand] = None
    category: Optional[Category] = None
    brand_indicator: Optional[BrandIndicator] = None
    is_favorite: bool = False


class UserProfile(BaseModel):
    """Модель профиля пользователя"""
    user: User
    total_orders: int = 0
    total_spent: int = 0
    favorite_products: List[Product] = []
    recent_orders: List[Order] = []


class AdminStats(BaseModel):
    """Модель статистики для админа"""
    users: Statistics
    orders: List[Order]
    recent_orders: List[Order]
    top_products: List[Product]
    revenue_by_month: Dict[str, int]
    user_growth: List[Dict[str, Any]]


class ExportRequest(BaseModel):
    """Модель запроса экспорта"""
    format: str = "json"  # json или csv
    data_type: str = "orders"  # orders, users, products
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None


class ExportResponse(BaseModel):
    """Модель ответа экспорта"""
    success: bool
    file_url: Optional[str] = None
    filename: Optional[str] = None
    message: Optional[str] = None
