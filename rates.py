import time
import httpx

URL = "https://www.cbr-xml-daily.ru/daily_json.js"
_cache = {"ts": 0.0, "data": None}

def get_rates():
    """Курсы валют к рублю. Кэш на 1 час, при сбое API отдаём последний кэш."""
    if _cache["data"] and time.time() - _cache["ts"] < 3600:
        return _cache["data"]
    try:
        r = httpx.get(URL, timeout=5)
        r.raise_for_status()
        valute = r.json()["Valute"]
        rates = {"RUB": 1.0}
        for code in ("USD", "EUR", "CNY"):
            rates[code] = valute[code]["Value"] / valute[code]["Nominal"]
        _cache["data"], _cache["ts"] = rates, time.time()
        return rates
    except Exception:
        return _cache["data"]  # None, если API недоступен и кэша нет

def to_rub(amount: float, currency: str):
    if currency == "RUB":
        return round(amount, 2)
    rates = get_rates()
    return round(amount * rates[currency], 2) if rates else None