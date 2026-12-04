from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field, ConfigDict

Currency = Literal["RUB", "USD", "EUR", "CNY"]
Status = Literal["new", "in_progress", "done", "cancelled"]

class RegisterIn(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=255)
    name: str = Field(min_length=2, max_length=100)
    password: str = Field(min_length=6, max_length=72)

class LoginIn(BaseModel):
    email: str
    password: str

class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    name: str
    role: str
    is_active: bool

class ActiveIn(BaseModel):
    is_active: bool

class ClientIn(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    phone: str = Field(default="", max_length=30)

class ClientOut(ClientIn):
    model_config = ConfigDict(from_attributes=True)
    id: int

class OrderIn(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=2000)
    amount: float = Field(gt=0, lt=1_000_000_000)
    currency: Currency
    status: Status = "new"
    client_id: int

class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    description: str
    amount: float
    currency: str
    status: str
    client_id: int
    user_id: int
    created_at: datetime
    amount_rub: Optional[float] = None

class OrderPage(BaseModel):
    items: list[OrderOut]
    total: int
    page: int
    pages: int