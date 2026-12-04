import math
import jwt
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from db import Base, engine, get_db
from models import User, Client, Order
from schemas import *
from security import hash_password, verify_password, create_token, decode_token
from rates import get_rates, to_rub

Base.metadata.create_all(engine)

app = FastAPI(title="CRM: учёт заказов с курсами ЦБ РФ",
              description="REST API курсовой работы. Сторонний API: cbr-xml-daily.ru")
bearer = HTTPBearer(auto_error=False)

# ---------- зависимости (авторизация и роли) ----------
def current_user(cred: HTTPAuthorizationCredentials = Depends(bearer),
                 db: Session = Depends(get_db)) -> User:
    if not cred:
        raise HTTPException(401, "Требуется авторизация")
    try:
        data = decode_token(cred.credentials)
    except jwt.PyJWTError:
        raise HTTPException(401, "Недействительный токен")
    user = db.get(User, int(data["sub"]))
    if not user or not user.is_active:
        raise HTTPException(401, "Пользователь не найден или заблокирован")
    return user

def admin_only(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Только для администратора")
    return user

# ---------- auth ----------
@app.post("/api/auth/register", response_model=UserOut, status_code=201)
def register(data: RegisterIn, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.email == data.email.lower())):
        raise HTTPException(409, "Email уже зарегистрирован")
    user = User(email=data.email.lower(), name=data.name,
                password_hash=hash_password(data.password))
    db.add(user); db.commit(); db.refresh(user)
    return user

@app.post("/api/auth/login")
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Неверный email или пароль")
    if not user.is_active:
        raise HTTPException(403, "Пользователь заблокирован")
    return {"access_token": create_token(user.id, user.role),
            "user": UserOut.model_validate(user)}

@app.get("/api/auth/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user

# ---------- курсы валют (доступно гостю) ----------
@app.get("/api/rates")
def rates():
    r = get_rates()
    if not r:
        raise HTTPException(503, "API Центробанка временно недоступен")
    return r

# ---------- клиенты ----------
@app.get("/api/clients", response_model=list[ClientOut])
def list_clients(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.scalars(select(Client).order_by(Client.name)).all()

@app.post("/api/clients", response_model=ClientOut, status_code=201)
def create_client(data: ClientIn, user: User = Depends(current_user),
                  db: Session = Depends(get_db)):
    if db.scalar(select(Client).where(Client.name == data.name)):
        raise HTTPException(409, "Клиент с таким названием уже есть")
    c = Client(**data.model_dump())
    db.add(c); db.commit(); db.refresh(c)
    return c

# ---------- заказы (CRUD) ----------
def order_out(o: Order) -> OrderOut:
    out = OrderOut.model_validate(o)
    out.amount_rub = to_rub(o.amount, o.currency)
    return out

def get_order_or_404(db: Session, order_id: int, user: User) -> Order:
    o = db.get(Order, order_id)
    if not o:
        raise HTTPException(404, "Заказ не найден")
    if user.role != "admin" and o.user_id != user.id:
        raise HTTPException(403, "Нет доступа к чужому заказу")
    return o

@app.get("/api/orders", response_model=OrderPage)
def list_orders(search: str = "", status: str = "",
                page: int = Query(1, ge=1), per_page: int = Query(10, ge=1, le=50),
                user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(Order)
    if user.role != "admin":
        q = q.where(Order.user_id == user.id)
    if search:
        q = q.where(Order.title.ilike(f"%{search}%"))   # параметризованный запрос
    if status:
        q = q.where(Order.status == status)
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    rows = db.scalars(q.order_by(Order.id.desc())
                       .offset((page - 1) * per_page).limit(per_page)).all()
    return OrderPage(items=[order_out(o) for o in rows], total=total, page=page,
                     pages=max(1, math.ceil(total / per_page)))

@app.post("/api/orders", response_model=OrderOut, status_code=201)
def create_order(data: OrderIn, user: User = Depends(current_user),
                 db: Session = Depends(get_db)):
    if not db.get(Client, data.client_id):
        raise HTTPException(422, "Клиент не найден")
    o = Order(**data.model_dump(), user_id=user.id)
    db.add(o); db.commit(); db.refresh(o)
    return order_out(o)

@app.get("/api/orders/{order_id}", response_model=OrderOut)
def get_order(order_id: int, user: User = Depends(current_user),
              db: Session = Depends(get_db)):
    return order_out(get_order_or_404(db, order_id, user))

@app.put("/api/orders/{order_id}", response_model=OrderOut)
def update_order(order_id: int, data: OrderIn, user: User = Depends(current_user),
                 db: Session = Depends(get_db)):
    o = get_order_or_404(db, order_id, user)
    if not db.get(Client, data.client_id):
        raise HTTPException(422, "Клиент не найден")
    for k, v in data.model_dump().items():
        setattr(o, k, v)
    db.commit(); db.refresh(o)
    return order_out(o)

@app.delete("/api/orders/{order_id}", status_code=204)
def delete_order(order_id: int, user: User = Depends(current_user),
                 db: Session = Depends(get_db)):
    db.delete(get_order_or_404(db, order_id, user)); db.commit()

# ---------- админ ----------
@app.get("/api/admin/users", response_model=list[UserOut])
def admin_users(admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    return db.scalars(select(User).order_by(User.id)).all()

@app.patch("/api/admin/users/{user_id}", response_model=UserOut)
def admin_set_active(user_id: int, data: ActiveIn, admin: User = Depends(admin_only),
                     db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404, "Пользователь не найден")
    if u.id == admin.id:
        raise HTTPException(400, "Нельзя заблокировать самого себя")
    u.is_active = data.is_active
    db.commit(); db.refresh(u)
    return u

# фронтенд (SPA) — подключаем последним
app.mount("/", StaticFiles(directory="static", html=True), name="static")