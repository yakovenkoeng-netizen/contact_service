import os
from app.models.contact import ContactRequest
from app.database import engine, Base

print("🚀 Начинаю создание таблиц в базе данных...")

Base.metadata.create_all(bind=engine)

print("✅ Таблицы успешно созданы!")
print(f"🗄️ База данных находится по пути: {os.path.abspath('./dev.db')}")
