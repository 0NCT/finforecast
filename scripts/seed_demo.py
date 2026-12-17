import argparse, datetime as dt, random, sqlite3
from pathlib import Path

def build_rows():
    rng = random.Random(2026)
    rows = []
    def add(day, t, cat, amt, cur, com):
        rows.append((day.isoformat(), t, cat, round(amt * 100), cur, com))
    for m in range(7, 13):
        last = 16 if m == 12 else 28
        D = lambda d: dt.date(2026, m, d)
        add(D(5), "income", "Зарплата", 150000 + (8000 if m >= 10 else 0), "RUB", "Зарплата за месяц")
        add(D(min(18, last)), "income", "Фриланс", rng.randint(18, 35) * 1000, "RUB", "Проект на фрилансе")
        add(D(3), "expense", "Жильё", 45000, "RUB", "Аренда квартиры")
        add(D(7), "expense", "Подписки", rng.choice([999, 1299]), "RUB", "Музыка и кино")
        add(D(10), "expense", "Подписки", 650, "RUB", "Мобильная связь")
        for _ in range(6):
            add(D(rng.randint(1, last)), "expense", "Продукты", rng.randint(900, 4200), "RUB",
                rng.choice(["Супермаркет", "Рынок", "Продукты на неделю"]))
        for _ in range(5):
            add(D(rng.randint(1, last)), "expense", "Транспорт", rng.choice([120, 250, 480, 1500, 3200]), "RUB",
                rng.choice(["Метро", "Такси", "Бензин"]))
        for _ in range(4):
            add(D(rng.randint(1, last)), "expense", "Кафе", rng.randint(600, 3500), "RUB", "Кафе и рестораны")
        for _ in range(2):
            add(D(rng.randint(1, last)), "expense", "Развлечения", rng.randint(1000, 6000), "RUB",
                rng.choice(["Кино", "Концерт", "Боулинг"]))
        if m in (8, 11):
            add(D(20), "expense", "Здоровье", rng.randint(3000, 9000), "RUB", "Врач и лекарства")
        if m in (9, 12):
            add(D(14), "expense", "Одежда", rng.randint(5000, 14000), "RUB", "Одежда и обувь")
    add(dt.date(2026, 8, 12), "expense", "Развлечения", 320, "EUR", "Отпуск: экскурсии")
    add(dt.date(2026, 8, 14), "expense", "Кафе", 85, "EUR", "Отпуск: ужин")
    add(dt.date(2026, 10, 9), "expense", "Подписки", 15, "USD", "Облачный сервис")
    add(dt.date(2026, 11, 22), "income", "Фриланс", 400, "USD", "Зарубежный заказчик")
    rows.sort()
    return rows

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="finforecast.db")
    ap.add_argument("--user", help="username; по умолчанию первый пользователь в БД или demo")
    ap.add_argument("--reset", action="store_true", help="удалить операции этого пользователя перед вставкой")
    a = ap.parse_args()
    if not Path(a.db).exists():
        raise SystemExit(f"Файл {a.db} не найден")
    con = sqlite3.connect(a.db)
    con.execute("PRAGMA foreign_keys = ON")
    cur = con.cursor()
    if a.user:
        row = cur.execute("SELECT id, username FROM users WHERE username = ?", (a.user,)).fetchone()
    else:
        row = cur.execute("SELECT id, username FROM users ORDER BY id LIMIT 1").fetchone()
    if row is None:
        name = a.user or "demo"
        cur.execute("INSERT INTO users(username, display_name) VALUES (?, ?)", (name, "Demo"))
        row = (cur.lastrowid, name)
    uid, uname = row
    if a.reset:
        cur.execute("DELETE FROM transactions WHERE user_id = ?", (uid,))
    rows = build_rows()
    cats = {}
    for day, t, cat, minor, cc, com in rows:
        key = (t, cat)
        if key not in cats:
            cur.execute("INSERT OR IGNORE INTO categories(user_id, name, operation_type) VALUES (?, ?, ?)",
                        (uid, cat, t))
            cats[key] = cur.execute(
                "SELECT id FROM categories WHERE user_id = ? AND name = ? AND operation_type = ?",
                (uid, cat, t)).fetchone()[0]
        cur.execute(
            "INSERT INTO transactions(user_id, category_id, operation_type, amount_minor, currency, occurred_on, comment)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)", (uid, cats[key], t, minor, cc, day, com))
    con.commit()
    con.close()
    print(f"Готово: {len(rows)} операций для пользователя '{uname}' (id={uid})")

if __name__ == "__main__":
    main()