from db import SessionLocal
from models import Order, Client

db = SessionLocal()
c = db.query(Client).first()
for i in range(12):
    db.add(Order(title=f"Тестовый заказ {i + 1}", amount=100 + i * 50,
                 currency=["USD", "EUR", "CNY", "RUB"][i % 4],
                 client_id=c.id, user_id=2))   # 2 = менеджер из seed.py
db.commit()
print("Добавлено 12 заказов")