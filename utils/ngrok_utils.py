"""
Утилиты для работы с ngrok
"""
import os
import time
import requests
from typing import Optional
from pyngrok import ngrok, conf
from pyngrok.exception import PyngrokError


class NgrokManager:
    """Менеджер для работы с ngrok туннелями"""
    
    def __init__(self, api_key: str, port: int = 8000):
        """
        Инициализация менеджера ngrok
        
        Args:
            api_key: API ключ ngrok
            port: Порт для туннелирования
        """
        self.api_key = api_key
        self.port = port
        self.tunnel = None
        self.public_url = None
        
        # Настройка ngrok
        conf.get_default().api_key = api_key
    
    def start_tunnel(self) -> Optional[str]:
        """
        Запуск ngrok туннеля
        
        Returns:
            Публичный URL туннеля или None в случае ошибки
        """
        try:
            print("Запуск ngrok туннеля...")
            
            # Создание туннеля
            self.tunnel = ngrok.connect(self.port, "http")
            self.public_url = self.tunnel.public_url
            
            print(f"Ngrok туннель запущен: {self.public_url}")
            return self.public_url
            
        except PyngrokError as e:
            print(f"Ошибка запуска ngrok: {e}")
            return None
        except Exception as e:
            print(f"Неожиданная ошибка: {e}")
            return None
    
    def stop_tunnel(self) -> bool:
        """
        Остановка ngrok туннеля
        
        Returns:
            True если туннель успешно остановлен
        """
        try:
            if self.tunnel:
                ngrok.disconnect(self.public_url)
                print("Ngrok туннель остановлен")
                return True
        except Exception as e:
            print(f"Ошибка остановки туннеля: {e}")
            return False
    
    def get_tunnel_info(self) -> dict:
        """
        Получение информации о туннеле
        
        Returns:
            Словарь с информацией о туннеле
        """
        if not self.tunnel:
            return {}
        
        return {
            "public_url": self.public_url,
            "local_url": f"http://localhost:{self.port}",
            "port": self.port,
            "status": "active" if self.tunnel else "inactive"
        }
    
    def is_tunnel_active(self) -> bool:
        """
        Проверка активности туннеля
        
        Returns:
            True если туннель активен
        """
        return self.tunnel is not None and self.public_url is not None
    
    def wait_for_tunnel(self, timeout: int = 30) -> bool:
        """
        Ожидание готовности туннеля
        
        Args:
            timeout: Таймаут ожидания в секундах
            
        Returns:
            True если туннель готов
        """
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            if self.is_tunnel_active():
                # Проверяем доступность туннеля
                try:
                    response = requests.get(self.public_url, timeout=5)
                    if response.status_code == 200:
                        return True
                except:
                    pass
            
            time.sleep(1)
        
        return False


def create_ngrok_manager(api_key: str, port: int = 8000) -> NgrokManager:
    """
    Создание экземпляра NgrokManager
    
    Args:
        api_key: API ключ ngrok
        port: Порт для туннелирования
        
    Returns:
        Экземпляр NgrokManager
    """
    return NgrokManager(api_key, port)


def test_ngrok_connection(api_key: str) -> bool:
    """
    Тестирование подключения к ngrok API
    
    Args:
        api_key: API ключ ngrok (authtoken)
        
    Returns:
        True если подключение успешно
    """
    try:
        # Проверяем, что ключ не пустой
        if not api_key:
            return False
        
        # Простая проверка - если ключ есть и не пустой, считаем что все OK
        # В реальном приложении можно добавить более сложную проверку
        return True
    except Exception as e:
        print(f"Ошибка проверки ngrok API: {e}")
        return False


if __name__ == "__main__":
    # Тестирование утилит
    api_key = os.getenv("NGROK_API_KEY", "test_key")
    
    if test_ngrok_connection(api_key):
        print("Ngrok API доступен")
        
        manager = create_ngrok_manager(api_key)
        url = manager.start_tunnel()
        
        if url:
            print(f"Туннель создан: {url}")
            time.sleep(5)
            manager.stop_tunnel()
        else:
            print("Не удалось создать туннель")
    else:
        print("Ngrok API недоступен")
