"""
Основной файл FastAPI приложения
"""
import os
import sys
from pathlib import Path

# Добавляем корневую директорию в путь Python
root_dir = Path(__file__).parent.parent
sys.path.insert(0, str(root_dir))

from fastapi import FastAPI, Request, HTTPException, Depends
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import uvicorn
from dotenv import load_dotenv

# Загружаем переменные окружения
load_dotenv("config.env")

# Импортируем маршруты
from api.routes import catalog, favorites, orders, admin, users, notifications, cart
from api.models import TelegramInitData, AuthResponse, User, WebAppConfig
from utils.json_utils import JSONManager
import hashlib
import hmac
import json
import urllib.parse
from datetime import datetime
import requests
import socket

# Создаем экземпляр менеджера
json_manager = JSONManager()

# Функция для получения публичного IP
def get_public_ip():
    """Получает публичный IP адрес"""
    try:
        response = requests.get("http://ifconfig.me/ip", timeout=5)
        if response.status_code == 200:
            return response.text.strip()
    except:
        pass
    return "НЕ_НАЙДЕН"

# Функция для получения локального IP
def get_local_ip():
    """Получает локальный IP адрес"""
    try:
        hostname = socket.gethostname()
        local_ips = socket.gethostbyname_ex(hostname)[2]
        
        for ip in local_ips:
            if ip.startswith('192.168.') or ip.startswith('10.'):
                return ip
        
        if local_ips:
            return local_ips[0]
        
        return "localhost"
    except Exception:
        return "localhost"

# Получаем IP адреса
public_ip = get_public_ip()
local_ip = get_local_ip()
public_url = f"http://{public_ip}:8001"
local_url = f"http://{local_ip}:8001"

# Глобальные переменные
WEBAPP_URL = public_url  # Используем публичный IP
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")


def update_admin_users(user_id: str, user_data: dict):
    """Обновляет admin_users.json при входе пользователя"""
    try:
        # Загружаем текущих пользователей админки
        admin_users = []
        if os.path.exists("data/admin_users.json"):
            with open("data/admin_users.json", "r", encoding="utf-8") as f:
                admin_users = json.load(f)
        
        # Ищем пользователя в списке
        user_found = False
        for i, admin_user in enumerate(admin_users):
            if admin_user.get("id") == user_id:
                # Обновляем существующего пользователя
                admin_users[i].update({
                    "username": user_data.get("username", admin_user.get("username", "")),
                    "first_name": user_data.get("first_name", admin_user.get("first_name", "")),
                    "last_name": user_data.get("last_name", admin_user.get("last_name", "")),
                    "last_activity": datetime.now().isoformat(),
                    "updated_at": datetime.now().isoformat()
                })
                user_found = True
                break
        
        if not user_found:
            # Добавляем нового пользователя
            new_admin_user = {
                "id": user_id,
                "username": user_data.get("username", ""),
                "first_name": user_data.get("first_name", ""),
                "last_name": user_data.get("last_name", ""),
                "last_activity": datetime.now().isoformat(),
                "is_active": True,
                "orders_count": 0,
                "total_spent": 0,
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat()
            }
            admin_users.append(new_admin_user)
        
        # Сохраняем обновленный список
        with open("data/admin_users.json", "w", encoding="utf-8") as f:
            json.dump(admin_users, f, ensure_ascii=False, indent=2)
            
        print(f"Admin users updated: {user_id}")
        
    except Exception as e:
        print(f"Error updating admin users: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Управление жизненным циклом приложения"""
    
    # Запуск при инициализации
    print("=== ЗАПУСК ПРИЛОЖЕНИЯ ===")
    print(f"Публичный IP: {public_ip}")
    print(f"Локальный IP: {local_ip}")
    print(f"Публичный URL: {public_url}")
    print(f"Локальный URL: {local_url}")
    
    # Обновляем config.env
    config_path = Path("config.env")
    if config_path.exists():
        content = config_path.read_text(encoding='utf-8')
        lines = content.split('\n')
        for i, line in enumerate(lines):
            if line.startswith('WEBAPP_URL='):
                lines[i] = f'WEBAPP_URL={public_url}'
                break
        config_path.write_text('\n'.join(lines), encoding='utf-8')
        print("Обновлен config.env с публичным URL")
    
    print("=" * 60)
    print("СЕРВЕР ЗАПУЩЕН!")
    print("=" * 60)
    print(f"Публичный доступ: {public_url}/webapp")
    print(f"Локальный доступ: {local_url}/webapp")
    print("=" * 60)
    print("ВАЖНО - НАСТРОЙТЕ РОУТЕР:")
    print("1. Войдите в настройки роутера: http://192.168.31.1")
    print("2. Найдите 'Port Forwarding' или 'Проброс портов'")
    print("3. Добавьте правило:")
    print(f"   - Внутренний IP: {local_ip}")
    print("   - Порт: 8001")
    print("   - Протокол: TCP")
    print("4. Сохраните и примените изменения.")
    print("5. После настройки, ваше приложение будет доступно по публичному IP.")
    print("=" * 60)
    
    yield
    
    # Остановка при завершении
    print("Остановка FastAPI приложения...")


# Создаем приложение FastAPI
app = FastAPI(
    title="Telegram Mini-App API",
    description="API для Telegram Mini-App каталога жидкостей",
    version="1.0.0",
    lifespan=lifespan
)

# Настройка CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # В продакшене укажите конкретные домены
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Подключение маршрутов
app.include_router(catalog.router)
app.include_router(favorites.router)
app.include_router(orders.router)
app.include_router(admin.router)
app.include_router(users.router)
# app.include_router(catalog_admin.router)  # Временно отключено из-за проблем с pandas
app.include_router(notifications.router)
app.include_router(cart.router)

# Подключение статических файлов
app.mount("/webapp", StaticFiles(directory="webapp"), name="webapp")

# Маршруты для статических файлов
@app.get("/style.css")
async def get_css():
    """Возвращает CSS файл"""
    return FileResponse("webapp/style.css", media_type="text/css")

@app.get("/app.js")
async def get_js():
    """Возвращает JavaScript файл"""
    return FileResponse("webapp/app.js", media_type="application/javascript")


def send_telegram_message(chat_id: int, text: str, reply_markup=None):
    """Отправляет сообщение в Telegram"""
    try:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        data = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML"
        }
        
        if reply_markup:
            data["reply_markup"] = reply_markup
            
        response = requests.post(url, json=data)
        result = response.json()
        
        if result.get("ok"):
            print(f"Сообщение отправлено в чат {chat_id}")
            return True
        else:
            print(f"Ошибка отправки сообщения: {result}")
            return False
            
    except Exception as e:
        print(f"Ошибка при отправке сообщения: {e}")
        return False


def verify_telegram_data(init_data: str, bot_token: str) -> dict:
    """
    Проверка данных инициализации Telegram
    
    Args:
        init_data: Строка initData от Telegram
        bot_token: Токен бота
        
    Returns:
        Словарь с данными пользователя или None
    """
    try:
        # Парсим данные
        parsed_data = urllib.parse.parse_qs(init_data)
        
        # Извлекаем хеш
        received_hash = parsed_data.get('hash', [None])[0]
        if not received_hash:
            return None
        
        # Создаем строку для проверки
        data_check_string = []
        for key, value in parsed_data.items():
            if key != 'hash':
                data_check_string.append(f"{key}={value[0]}")
        
        data_check_string.sort()
        data_check_string = '\n'.join(data_check_string)
        
        # Создаем секретный ключ
        secret_key = hmac.new(
            "WebAppData".encode(),
            bot_token.encode(),
            hashlib.sha256
        ).digest()
        
        # Вычисляем хеш
        calculated_hash = hmac.new(
            secret_key,
            data_check_string.encode(),
            hashlib.sha256
        ).hexdigest()
        
        # Проверяем хеш
        if calculated_hash != received_hash:
            return None
        
        # Извлекаем данные пользователя
        user_data = parsed_data.get('user', [None])[0]
        if user_data:
            return json.loads(user_data)
        
        return None
    
    except Exception as e:
        print(f"Ошибка проверки Telegram данных: {e}")
        return None


@app.get("/", response_class=HTMLResponse)
async def root():
    """Главная страница - редирект на WebApp"""
    return HTMLResponse("""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Telegram Mini-App</title>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>
            body {
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
                background: #f8f9fa;
                margin: 0;
                padding: 20px;
                display: flex;
                justify-content: center;
                align-items: center;
                min-height: 100vh;
            }
            .container {
                text-align: center;
                background: white;
                padding: 40px;
                border-radius: 12px;
                box-shadow: 0 4px 20px rgba(0,0,0,0.1);
                max-width: 400px;
            }
            h1 {
                color: #2a2f33;
                margin-bottom: 20px;
            }
            p {
                color: #6c757d;
                margin-bottom: 30px;
            }
            .btn {
                display: inline-block;
                padding: 12px 24px;
                background: #007bff;
                color: white;
                text-decoration: none;
                border-radius: 6px;
                font-weight: 500;
                transition: background 0.2s;
            }
            .btn:hover {
                background: #0056b3;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>Telegram Mini-App</h1>
            <p>Каталог жидкостей для электронных сигарет</p>
            <a href="/webapp" class="btn">Открыть приложение</a>
        </div>
    </body>
    </html>
    """)


@app.get("/webapp", response_class=HTMLResponse)
async def webapp():
    """WebApp интерфейс"""
    try:
        with open("webapp/index.html", "r", encoding="utf-8") as file:
            content = file.read()
        
        # Заменяем плейсхолдеры
        content = content.replace("{{WEBAPP_URL}}", WEBAPP_URL)
        content = content.replace("{{API_URL}}", f"{WEBAPP_URL}/api")
        
        return HTMLResponse(content)
    except FileNotFoundError:
        return HTMLResponse("""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Ошибка</title>
            <meta charset="utf-8">
        </head>
        <body>
            <h1>Файл webapp/index.html не найден</h1>
            <p>Убедитесь, что файл существует в правильной директории.</p>
        </body>
        </html>
        """)
    except Exception as e:
        return HTMLResponse(f"<h1>Ошибка загрузки WebApp: {str(e)}</h1>")


@app.get("/public", response_class=HTMLResponse)
async def public_access():
    """Публичный доступ к приложению"""
    try:
        with open("webapp/simple_public.html", "r", encoding="utf-8") as file:
            content = file.read()
        
        # Заменяем плейсхолдеры
        content = content.replace("{{WEBAPP_URL}}", WEBAPP_URL)
        content = content.replace("{{API_URL}}", f"{WEBAPP_URL}/api")
        
        return HTMLResponse(content)
    except FileNotFoundError:
        return HTMLResponse("""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Ошибка</title>
            <meta charset="utf-8">
        </head>
        <body>
            <h1>Файл webapp/simple_public.html не найден</h1>
            <p>Убедитесь, что файл существует в правильной директории.</p>
        </body>
        </html>
        """)
    except Exception as e:
        return HTMLResponse(f"<h1>Ошибка загрузки публичной страницы: {str(e)}</h1>")


@app.post("/api/auth", response_model=AuthResponse)
async def authenticate(request: Request):
    """Аутентификация через Telegram initData"""
    try:
        body = await request.body()
        data = json.loads(body)
        init_data = data.get("initData", "")
        
        if not init_data:
            return AuthResponse(
                success=False,
                message="Отсутствуют данные инициализации"
            )
        
        # Для тестирования принимаем тестовые данные
        if "test_hash" in init_data:
            print("Используются тестовые данные для аутентификации")
            import time
            user_data = {
                "id": int(time.time() * 1000) % 10000000000,  # Используем timestamp для уникальности
                "first_name": "Test",
                "last_name": "User", 
                "username": "testuser",
                "language_code": "ru"
            }
        else:
            # Проверяем данные Telegram
            user_data = verify_telegram_data(init_data, BOT_TOKEN)
        
        if not user_data:
            return AuthResponse(
                success=False,
                message="Неверные данные инициализации"
            )
        
        # Создаем или обновляем пользователя
        user_id = str(user_data.get("id"))
        existing_user = json_manager.get_user_data(user_id)
        
        if not existing_user:
            # Создаем нового пользователя
            new_user = {
                "id": user_id,
                "username": user_data.get("username"),
                "first_name": user_data.get("first_name"),
                "last_name": user_data.get("last_name"),
                "photo_url": user_data.get("photo_url"),
                "is_premium": user_data.get("is_premium", False),
                "created_at": datetime.now().isoformat(),
                "last_activity": datetime.now().isoformat()
            }
            
            json_manager.save_user_data(user_id, new_user)
            user = User(**new_user)
        else:
            # Обновляем активность существующего пользователя
            existing_user["id"] = user_id  # Добавляем ID в данные пользователя
            existing_user["last_activity"] = datetime.now().isoformat()
            json_manager.save_user_data(user_id, existing_user)
            user = User(**existing_user)
        
        # Обновляем admin_users.json
        update_admin_users(user_id, user_data)
        
        return AuthResponse(
            success=True,
            user=user,
            message="Аутентификация успешна"
        )
    
    except Exception as e:
        return AuthResponse(
            success=False,
            message=f"Ошибка аутентификации: {str(e)}"
        )


@app.post("/api/bot/start")
async def bot_start(request: Request):
    """Обработка команды /start от бота"""
    try:
        body = await request.body()
        data = json.loads(body)
        
        user_id = str(data.get("user_id"))
        user_data = data.get("user_data", {})
        
        if not user_id:
            return {"success": False, "message": "Отсутствует user_id"}
        
        # Создаем или обновляем пользователя
        existing_user = json_manager.get_user_data(user_id)
        
        if not existing_user:
            # Создаем нового пользователя
            new_user = {
                "id": user_id,
                "username": user_data.get("username", ""),
                "first_name": user_data.get("first_name", ""),
                "last_name": user_data.get("last_name", ""),
                "created_at": datetime.now().isoformat(),
                "last_activity": datetime.now().isoformat()
            }
            
            json_manager.save_user_data(user_id, new_user)
            print(f"Новый пользователь добавлен: {user_id}")
        else:
            # Обновляем активность существующего пользователя
            existing_user["last_activity"] = datetime.now().isoformat()
            json_manager.save_user_data(user_id, existing_user)
            print(f"Пользователь обновлен: {user_id}")
        
        return {"success": True, "message": "Пользователь обработан"}
        
    except Exception as e:
        print(f"Ошибка обработки /start: {e}")
        return {"success": False, "message": f"Ошибка: {str(e)}"}


@app.get("/api/config", response_model=WebAppConfig)
async def get_config():
    """Получение конфигурации WebApp"""
    return WebAppConfig(
        bot_username="your_bot_username",  # Замените на реальное имя бота
        webapp_url=WEBAPP_URL,
        api_url=f"{WEBAPP_URL}/api",
        version="1.0.0"
    )

@app.get("/webapp", response_class=HTMLResponse)
async def serve_webapp():
    """Служит веб-приложение"""
    try:
        with open("webapp/index.html", "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    except FileNotFoundError:
        return HTMLResponse(content="<h1>WebApp not found</h1>", status_code=404)

@app.get("/test", response_class=HTMLResponse)
async def test_mobile():
    """Тестовая страница для мобильных устройств"""
    try:
        with open("test_mobile.html", "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    except FileNotFoundError:
        return HTMLResponse(content="<h1>Test page not found</h1>", status_code=404)

@app.get("/health")
async def health_check():
    """Проверка здоровья приложения"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "webapp_url": WEBAPP_URL
    }


@app.get("/api/server-info")
async def get_server_info():
    """Получение информации о сервере"""
    return {
        "public_url": public_url,
        "local_url": local_url,
        "public_ip": public_ip,
        "local_ip": local_ip,
        "status": "active"
    }


@app.post("/webhook/{bot_token}")
async def webhook_handler(bot_token: str, request: Request):
    """Обработчик webhook'а от Telegram"""
    try:
        # Проверяем токен бота
        if bot_token != BOT_TOKEN:
            raise HTTPException(status_code=403, detail="Неверный токен бота")
        
        # Получаем данные от Telegram
        body = await request.json()
        
        # Логируем полученные данные (для отладки)
        try:
            # Используем безопасное логирование
            safe_body = json.dumps(body, ensure_ascii=True, indent=2)
            print(f"Webhook получен: {safe_body}")
        except Exception as e:
            print(f"Webhook получен: [ошибка логирования: {e}]")
        
        # Обрабатываем различные типы обновлений
        if "message" in body:
            message = body["message"]
            chat_id = message["chat"]["id"]
            text = message.get("text", "")
            
            # Простой ответ на команды
            if text == "/start":
                response_text = "Добро пожаловать! Нажмите кнопку для открытия магазина:"
                
                # Создаем кнопку для открытия Mini-App
                reply_markup = {
                    "inline_keyboard": [[
                        {
                            "text": "🛒 Открыть магазин",
                            "web_app": {"url": f"{WEBAPP_URL}/webapp"}
                        }
                    ]]
                }
                
                send_telegram_message(chat_id, response_text, reply_markup)
                
            elif text == "/catalog":
                response_text = f"📱 <b>Каталог жидкостей</b>\n\nОткройте Mini-App для просмотра товаров: {WEBAPP_URL}/webapp"
                reply_markup = {
                    "inline_keyboard": [[
                        {
                            "text": "📱 Открыть каталог",
                            "web_app": {"url": f"{WEBAPP_URL}/webapp"}
                        }
                    ]]
                }
                send_telegram_message(chat_id, response_text, reply_markup)
                
            elif text == "/favorites":
                response_text = f"❤️ <b>Избранные товары</b>\n\nОткройте Mini-App для просмотра избранного: {WEBAPP_URL}/webapp"
                reply_markup = {
                    "inline_keyboard": [[
                        {
                            "text": "📱 Открыть избранное",
                            "web_app": {"url": f"{WEBAPP_URL}/webapp"}
                        }
                    ]]
                }
                send_telegram_message(chat_id, response_text, reply_markup)
                
            elif text == "/orders":
                response_text = f"📦 <b>Мои заказы</b>\n\nОткройте Mini-App для просмотра заказов: {WEBAPP_URL}/webapp"
                reply_markup = {
                    "inline_keyboard": [[
                        {
                            "text": "📱 Открыть заказы",
                            "web_app": {"url": f"{WEBAPP_URL}/webapp"}
                        }
                    ]]
                }
                send_telegram_message(chat_id, response_text, reply_markup)
                
            elif text == "/help":
                response_text = f"""ℹ️ <b>Помощь по использованию бота</b>

<b>Доступные команды:</b>
• /start - Главное меню
• /catalog - Каталог товаров
• /favorites - Избранные товары
• /orders - Мои заказы
• /help - Эта справка

<b>Ссылки:</b>
• Mini-App: {WEBAPP_URL}/webapp
• Публичный доступ: {WEBAPP_URL}/public

<b>Поддержка:</b> Обратитесь к администратору при возникновении проблем."""
                send_telegram_message(chat_id, response_text)
                
            else:
                response_text = f"❓ Неизвестная команда. Используйте /start для начала работы."
                send_telegram_message(chat_id, response_text)
        
        elif "callback_query" in body:
            callback_query = body["callback_query"]
            # Обработка callback query (нажатия на кнопки)
            pass
        
        return {"ok": True}
    
    except Exception as e:
        print(f"Ошибка обработки webhook: {e}")
        raise HTTPException(status_code=500, detail="Ошибка обработки webhook")


if __name__ == "__main__":
    # Запуск сервера
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", 8000))
    
    print(f"Запуск сервера на {host}:{port}")
    print(f"WebApp URL: {WEBAPP_URL}")
    
    uvicorn.run(
        "api.main:app",
        host=host,
        port=port,
        reload=True,
        log_level="info"
    )
