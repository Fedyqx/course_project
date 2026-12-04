import statistics
import time
import httpx

BASE = "http://127.0.0.1:8000"


def measure(client, path, headers=None, n=100):
    times = []
    for _ in range(n):
        start = time.perf_counter()
        r = client.get(BASE + path, headers=headers)
        times.append((time.perf_counter() - start) * 1000)
        assert r.status_code == 200
    times.sort()
    return statistics.mean(times), times[int(n * 0.95) - 1]


with httpx.Client() as c:
    r = c.post(BASE + "/api/auth/login",
               json={"email": "manager@test.ru", "password": "manager123"})
    h = {"Authorization": "Bearer " + r.json()["access_token"]}

    c.get(BASE + "/api/rates")  # прогрев кэша курсов
    for name, path, headers in [("Курсы валют", "/api/rates", None),
                                ("Список заказов", "/api/orders", h),
                                ("Поиск заказов", "/api/orders?search=Конс", h)]:
        avg, p95 = measure(c, path, headers)
        print(f"{name}: среднее {avg:.1f} мс, 95-й перцентиль {p95:.1f} мс")