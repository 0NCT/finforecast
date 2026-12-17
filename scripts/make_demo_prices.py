import csv, datetime as dt
import numpy as np

names = ["Акции A", "Облигации B", "Золото C", "Индекс D"]
mu = np.array([0.15, 0.07, 0.09, 0.12])
vol = np.array([0.30, 0.08, 0.17, 0.21])
corr = np.array([[1, .1, 0, .7], [.1, 1, .2, .2], [0, .2, 1, .1], [.7, .2, .1, 1.]])
cov = np.outer(vol, vol) * corr
L = np.linalg.cholesky(cov)
n, dt_ = 756, 1 / 252

z = np.random.default_rng(87).standard_normal((n, 4))
inc = (mu - 0.5 * np.diag(cov)) * dt_ + np.sqrt(dt_) * z @ L.T
prices = 100 * np.exp(np.vstack([np.zeros(4), np.cumsum(inc, axis=0)]))[1:]

d, dates = dt.date(2026, 12, 16), []
while len(dates) < n:
    if d.weekday() < 5:
        dates.append(d)
    d -= dt.timedelta(days=1)
dates.reverse()

with open("demo_prices.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["date"] + names)
    for day, row in zip(dates, prices):
        w.writerow([day.isoformat()] + [f"{x:.2f}" for x in row])
print("готово: demo_prices.csv,", n, "строк")