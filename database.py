import os
import asyncpg
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv()

class DatabaseManager:
    def __init__(self):
        self.pg_pool = None
        self.mongo_client = None
        self.mongo_db = None

    async def connect(self):
        """Инициализация подключений к обеим СУБД"""
        self.pg_pool = await asyncpg.create_pool(dsn=os.getenv("PG_LINK"))
        self.mongo_client = AsyncIOMotorClient(os.getenv("MONGO_LINK"))
        self.mongo_db = self.mongo_client['elite_estate_db']

        print("[DB] Успешное подключение к базам данных!")
        
    async def disconnect(self):
        """Корректное закрытие соединений"""
        if self.pg_pool:
            await self.pg_pool.close()
        if self.mongo_client:
            self.mongo_client.close()
        print("[DB] Соединения с базами данных закрыты.")


# Создаем единый объект для импорта в другие модули
db = DatabaseManager()