import json
import os
import logging

from dotenv import load_dotenv

from datetime import datetime

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.models.contact import ContactRequest
from app.services.contact_service import ContactService
from app.schemas import ContactRequestDto

from app.database import SessionLocal, engine

from pydantic import BaseModel

class ContactCreateSchema(BaseModel):
    name: str
    message: str
    category: str = "general"


load_dotenv()

log_file_name = os.getenv("LOG_FILE", "app.log")


logging.basicConfig(
    filename=log_file_name,
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)

logger = logging.getLogger(__name__)
app = FastAPI(title="Contact Service API")

app.mount("/static", StaticFiles(directory="static"), name="static")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/metrics")
async def get_metrics():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    metrics_path = os.path.join(os.path.dirname(base_dir), "metrics.json")

    try:
        if os.path.exists(metrics_path):
            with open(metrics_path, "r", encoding="utf-8") as f:
                return json.load(f)
        else:
            return {
                "total_requests": 0,
                "successful_posts": 0,
                "last_updated": datetime.now().isoformat(),
                "error": "Файл метрик не найден"
            }
    except Exception as e:
        return {"error": str(e)}
@app.get("/api/health")
async def health_check():
    return {"status": "ok", "service": "contact-service", "version": "1.0.0"}


from fastapi import HTTPException

from app.services.ai_service import analyze_contact  # Добавь этот импорт сверху


@app.post("/api/contact")
def create_contact(contact: ContactCreateSchema):
    db = SessionLocal()
    try:
        # 1. AI INTEGRATION: Прогоняем сообщение через сервис
        ai_result = analyze_contact(contact.message)

        # 2. Создаем запись
        new_request = ContactRequest(
            name=contact.name,
            email="no-email@test.com",
            phone=None,
            message=contact.message,
            ai_category=ai_result["category"],  # 🔥 Сюда летит результат AI
            auto_reply=ai_result["reply"],  # 🔥 И авто-ответ
            is_processed=False,
            ai_analysis_done=ai_result["success"]  # 🔥 Флаг успеха
        )

        db.add(new_request)
        db.commit()
        db.refresh(new_request)

        print(f"🎉 Контакт создан: ID={new_request.id}, AI Категория: {new_request.ai_category}")

        return {
            "status": "success",
            "message": "Контакт принят и проанализирован системой",
            "data": {
                "id": new_request.id,
                "ai_category": new_request.ai_category,
                "suggested_reply": new_request.auto_reply
            }
        }
    except Exception as e:
        db.rollback()
        logger.error(f"💥 Ошибка сохранения: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()


@app.get("/api/contacts")
def get_contacts():
    # 🔥 Сделали функцию синхронной (def вместо async def)
    db = SessionLocal()
    try:
        requests = db.query(ContactRequest).all()
        result = []
        for r in requests:
            # 🔥 УБРАЛИ r.ai_category, так как этого поля нет в модели!
            result.append({
                "id": r.id,
                "name": r.name,
                "message": r.message,
                # "ai_category": r.ai_category,  <-- ЭТО СТРОКУ УДАЛИЛИ, она вызывала ошибку!
                "ai_analysis_done": r.ai_analysis_done,
                "is_processed": r.is_processed
            })
        return result
    except Exception as e:
        logging.error(f"💥 Ошибка чтения контактов: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()


@app.get("/api/contact/{contact_id}", response_model=dict)
async def get_contact_endpoint(contact_id: int):
    """Получить контакт по ID"""
    record = await ContactService.get_contact_by_id(contact_id)
    if not record:
        raise HTTPException(status_code=404, detail="Контакт не найден")

    return {
        "id": record.id,
        "name": record.name,
        "email": record.email,
        "phone": record.phone,
        "message": record.message,
        "created_at": record.created_at,
        "is_processed": record.is_processed
    }


@app.put("/api/contact/{contact_id}", response_model=dict)
async def update_contact_endpoint(contact_id: int, dto: ContactRequestDto):
    """Обновить контакт"""
    record = await ContactService.update_contact(contact_id, dto)
    if not record:
        raise HTTPException(status_code=404, detail="Контакт не найден")

    return {
        "status": "success",
        "message": "Контакт обновлен",
        "data": {"id": record.id, "name": record.name}
    }


@app.delete("/api/contact/{contact_id}", response_model=dict)
async def delete_contact_endpoint(contact_id: int):
    """Удалить контакт"""
    success = await ContactService.delete_contact(contact_id)
    if not success:
        raise HTTPException(status_code=404, detail="Контакт не найден")

    return {"status": "success", "message": "Контакт удален"}




if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)

