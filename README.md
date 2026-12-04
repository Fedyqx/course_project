# Учёт заказов с курсами валют ЦБ РФ

SPA-приложение: FastAPI + SQLite + JS (Bootstrap). Сторонний API: cbr-xml-daily.ru.

## Запуск
```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python seed.py
uvicorn main:app --reload
```
Приложение: http://127.0.0.1:8000, документация API (Swagger): http://127.0.0.1:8000/docs

## Тестовые пользователи
- admin@test.ru / admin123 (администратор)
- manager@test.ru / manager123 (менеджер)

## Переменные окружения
- `SECRET_KEY`: ключ подписи JWT (по умолчанию тестовый, для боевого запуска задать свой)

## Тесты
```
pytest -v
```
