import logging
import random

logger = logging.getLogger(__name__)


def analyze_contact(message: str):
    """
    AI Service Layer.
    Сейчас это MOCK (эмуляция). В продакшене тут будет запрос к OpenAI/Anthropic.
    """
    try:
        # Эмуляция "анализа" текста
        text_lower = message.lower()

        if any(word in text_lower for word in ["купить", "цена", "стоимость", "товар"]):
            category = "sales"
            reply = "Спасибо за интерес к нашим товарам! Менеджер свяжется с вами в течение часа."
        elif any(word in text_lower for word in ["ошибка", "не работает", "баг", "сломалось"]):
            category = "bug"
            reply = "Мы зафиксировали ошибку. Разработчики уже смотрят логи."
        elif any(word in text_lower for word in ["вопрос", "как", "подскажите"]):
            category = "support"
            reply = "Отличный вопрос! Мы подготовили для вас инструкцию."
        else:
            category = "general"
            reply = "Ваше сообщение принято. Мы ответим в ближайшее время."

        logger.info(f"AI Analysis: Category={category}, Message length={len(message)}")
        return {
            "success": True,
            "category": category,
            "reply": reply
        }
    except Exception as e:
        logger.error(f"AI Service failed (Mock): {e}")

        return {
            "success": False,
            "category": "unknown",
            "reply": "Спасибо за ваше сообщение. Наш специалист скоро свяжется с вами."
        }
