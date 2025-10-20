#!/usr/bin/env python3
"""
Основной скрипт для запуска API сервера
"""
import uvicorn
import os
from pathlib import Path

# Добавляем текущую директорию в путь Python
import sys
sys.path.append(str(Path(__file__).parent))

if __name__ == "__main__":
    print("Запуск Vape Catalog API...")
    print("=" * 50)
    
    # Получаем порт из переменной окружения (для Render)
    port = int(os.environ.get("PORT", 8001))
    
    # Запускаем сервер
    uvicorn.run(
        "api.main:app",
        host="0.0.0.0",
        port=port,
        reload=False,
        log_level="info"
    )