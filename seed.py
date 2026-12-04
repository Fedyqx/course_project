from db import Base, engine, SessionLocal
from models import User, Client, Order
from security import hash_password

Base.metadata.drop_all(engine); Base.metadata.create_all(engine)
db = SessionLocal()
admin = User(email="admin@test.ru", name="Администратор", role="admin",
             password_hash=hash_password("admin123"))
mgr = User(email="manager@test.ru", name="Федор Менеджер",
           password_hash=hash_password("manager123"))
db.add_all([admin, mgr]); db.flush()
c1 = Client(name="ООО Кай", phone="+7 900 111-22-33")
c2 = Client(name="ИП Кай Смит", phone="+7 900 444-55-66")
db.add_all([c1, c2]); db.flush()
db.add_all([
    Order(title="Поставка оборудования", amount=1500, currency="USD", client_id=c1.id, user_id=mgr.id),
    Order(title="Консалтинг", amount=800, currency="EUR", status="in_progress", client_id=c2.id, user_id=mgr.id),
    Order(title="Лицензии ПО", amount=120000, currency="RUB", status="done", client_id=c1.id, user_id=admin.id),
])
db.commit(); print("Готово")