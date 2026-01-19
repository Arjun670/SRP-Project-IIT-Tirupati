from pydantic import BaseModel
from fastapi_users import schemas
from typing import Optional
from datetime import datetime
import uuid


# --- USER SCHEMAS (FastAPI-Users) ---

class UserRead(schemas.BaseUser[uuid.UUID]):
    email :str
    pass
class UserCreate(schemas.BaseUserCreate):
    pass


class UserUpdate(schemas.BaseUserUpdate):
    pass


# --- POST SCHEMAS (For your Plant Diagnoses) ---

class PostBase(BaseModel):
    caption: Optional[str] = None


class PostCreate(PostBase):
    # This matches what we send to the database
    pass


class PostRead(PostBase):
    id: str
    user_id: uuid.UUID
    url: str
    disease_type: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True  # This allows Pydantic to read SQLAlchemy models