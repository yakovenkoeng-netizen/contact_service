from sqlalchemy import Column, Integer, String, Boolean, DateTime
from sqlalchemy.sql import func
from app.database import Base


class ContactRequest(Base):
    __tablename__ = "contact_requests"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, default="no-email")
    phone = Column(String, nullable=True)
    message = Column(String, nullable=False)

    ai_category = Column(String, default="unknown")
    auto_reply = Column(String, default="")



    is_processed = Column(Boolean, default=False)
    ai_analysis_done = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

