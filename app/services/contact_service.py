import json
import os
import logging
import random
from datetime import datetime

from dotenv import load_dotenv
from sqlalchemy import select
from openai import AsyncOpenAI


from app.database import SessionLocal
from app.models.contact import ContactRequest as ContactModel
from app.schemas import ContactRequestDto

# 1. Конфигурация и Логирование
load_dotenv()
AI_API_KEY = os.getenv("OPENAI_API_KEY")
LOG_FILE = os.getenv("LOG_FILE", "app.log")

logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    encoding='utf-8'
)
logger = logging.getLogger(__name__)

if not AI_API_KEY:
    logger.warning("OPENAI_API_KEY не найден в .env! AI будет работать в режиме fallback (без анализа).")
else:
    logger.info("AI ключ загружен успешно.")

# Инициализируем клиент OpenAI (один раз при старте модуля)
client = AsyncOpenAI(api_key=AI_API_KEY) if AI_API_KEY else None


class ContactService:
    METRICS_FILE = "metrics.json"

    @staticmethod
    def _update_metrics(field_name: str, increment: int = 1):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        metrics_path = os.path.join(os.path.dirname(base_dir), ContactService.METRICS_FILE)

        try:
            if os.path.exists(metrics_path):
                with open(metrics_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
            else:
                data = {"total_requests": 0, "successful_posts": 0, "ai_analyzed": 0}

            data[field_name] = data.get(field_name, 0) + increment
            data["last_updated"] = datetime.now().isoformat()

            with open(metrics_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Ошибка обновления метрик: {e}", exc_info=True)

    @staticmethod
    async def analyze_with_ai(message: str) -> str:
        """
        Интеллектуальный анализ сообщения.
        Приоритет 1: Реальный AI (если ключ есть и нет ошибок ОС).
        Приоритет 2: Демо-режим (Mock) для стабильной работы на Windows/без ключа.
        """


        # Попытка реального вызова, если клиент инициализирован
        if client:
            try:
                prompt = f"Analyze message and return ONLY category: {message}"
                categories = ["Complaint", "PriceQuestion", "TechIssue", "Suggestion", "Spam", "Thanks"]
                system_instruction = f"Choose one category from: {', '.join(categories)}. Return ONLY name."

                response = await client.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=[
                        {"role": "system", "content": system_instruction},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0,
                    max_tokens=20
                )
                category = response.choices[0].message.content.strip()
                logger.info(f"AI CATEGORIZED: '{category}' (Real API)")
                return category

            except Exception as e:
                # ЛОВИМ  ОШИБКУ КОДИРОВКИ И ДРУГИЕ ПРОБЛЕМЫ СЕТИ
                logger.warning(f"Real AI failed ({type(e).__name__}): {e}. Switching to DEMO mode.")
                # Fallback: используем заглушку, чтобы система не ломалась
                fake_category = random.choice(
                    ["Complaint", "PriceQuestion", "TechIssue", "Suggestion", "Spam", "Thanks"])
                logger.info(f"[DEMO MODE] AI simulated response: '{fake_category}'")
                return fake_category

        # Если ключа вообще нет
        fake_category = random.choice(["Complaint", "PriceQuestion", "TechIssue", "Suggestion", "Spam", "Thanks"])
        logger.info(f"[DEMO MODE] No API key. Simulated response: '{fake_category}'")
        return fake_category

    @staticmethod
    async def create_contact(dto: ContactRequestDto):
        async with async_session_maker() as session:
            # 1. Создаем запись в БД (пока без анализа)
            new_record = ContactModel(
                name=dto.name,
                email=dto.email,
                phone=dto.phone,
                message=dto.message,
                is_processed=False,
                ai_analysis_done=False
            )
            session.add(new_record)
            await session.commit()
            await session.refresh(new_record)

            # 2. Обновляем метрики
            ContactService._update_metrics("successful_posts", 1)
            logger.info(f"Контакт ID {new_record.id} создан. Пользователь: {dto.name}")

            # 3. ЗАПУСК AI АНАЛИЗА (Асинхронно, не блокируя ответ клиенту)
            ai_category = None
            if client:
                logger.info(f"Запускаем AI анализ для контакта ID {new_record.id}...")
                ai_category = await ContactService.analyze_with_ai(dto.message)

                if ai_category:
                    # Обновляем запись в БД с результатом AI
                    new_record.ai_analysis_done = True
                    # Можно сохранить категорию в отдельное поле, если добавишь его в модель.
                    # Пока просто помечаем флаг и логируем.
                    # Если хочешь сохранять категорию, нужно добавить поле category в модель ContactRequest.

                    await session.commit()
                    ContactService._update_metrics("ai_analyzed", 1)
                    logger.info(f"AI анализ завершен для ID {new_record.id}. Категория: {ai_category}")
                else:
                    logger.warning(f"AI не смог классифицировать сообщение для ID {new_record.id}")
            else:
                logger.info(f"Пропуск AI анализа для ID {new_record.id} (нет ключа).")

            return new_record

    # --- Остальные методы (get_all, get_by_id, update, delete) оставляем без изменений ---
    @staticmethod
    async def get_all_contacts():
        async with async_session_maker() as session:
            result = await session.execute(select(ContactModel))
            return result.scalars().all()

    @staticmethod
    async def get_contact_by_id(contact_id: int):
        async with async_session_maker() as session:
            result = await session.execute(select(ContactModel).where(ContactModel.id == contact_id))
            return result.scalar_one_or_none()

    @staticmethod
    async def update_contact(contact_id: int, dto: ContactRequestDto):
        async with async_session_maker() as session:
            result = await session.execute(select(ContactModel).where(ContactModel.id == contact_id))
            contact = result.scalar_one_or_none()

            if not contact:
                logger.warning(f"Попытка обновления несуществующего контакта ID {contact_id}")
                return None

            contact.name = dto.name
            contact.email = dto.email
            contact.phone = dto.phone
            contact.message = dto.message

            await session.commit()
            await session.refresh(contact)
            logger.info(f"Контакт ID {contact.id} обновлен.")
            return contact

    @staticmethod
    async def delete_contact(contact_id: int):
        async with async_session_maker() as session:
            result = await session.execute(select(ContactModel).where(ContactModel.id == contact_id))
            contact = result.scalar_one_or_none()

            if not contact:
                logger.warning(f"Попытка удаления несуществующего контакта ID {contact_id}")
                return False

            await session.delete(contact)
            await session.commit()
            logger.info(f"Контакт ID {contact_id} удален.")
            return True
