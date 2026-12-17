"""Графики для RiskReport. Только matplotlib, без tkinter, поэтому легко тестируется."""
import numpy as np
from matplotlib.ticker import FuncFormatter

from core.quant.report import money

BLUE, GREEN, RED, GREY, ORANGE = "#2f6db5", "#2e9e6b", "#d1495b", "#7a8794", "#e08e0b"


def _rub(ax, axis="y"):
    fmt = FuncFormatter(lambda v, _: f"{v / 1000:,.0f} тыс".replace(",", " "))
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(fmt)


def draw_report(fig, r):
    """Рисует четыре графика на переданной Figure (очищает её)."""
    fig.clear()
    fig.patch.set_facecolor("white")
    ax1, ax2, ax3, ax4 = fig.subplots(2, 2).ravel()
    p = round(r.alpha * 100)

    t = r.time_grid
    q = r.percentiles
    ax1.fill_between(t, q[0], q[4], color=BLUE, alpha=0.15, label="5–95%")
    ax1.fill_between(t, q[1], q[3], color=BLUE, alpha=0.30, label="25–75%")
    ax1.plot(t, q[2], color=BLUE, lw=2, label="медиана")
    ax1.axhline(r.capital, color=GREY, ls="--", lw=1, label="начальный капитал")
    ax1.set_title("Сценарии стоимости портфеля", fontsize=10)
    ax1.set_xlabel("лет")
    _rub(ax1)
    ax1.legend(fontsize=7, loc="upper left")

    losses = r.capital - r.terminal
    ax2.hist(losses, bins=50, color=BLUE, alpha=0.55)
    ax2.axvline(r.var, color=ORANGE, lw=2, label=f"VaR {p}%: {money(r.var)}")
    ax2.axvline(r.cvar, color=RED, lw=2, label=f"CVaR: {money(r.cvar)}")
    ax2.axvline(0, color=GREY, ls="--", lw=1)
    ax2.set_title("Распределение потерь (справа убыток)", fontsize=10)
    _rub(ax2, "x")
    ax2.set_yticks([])
    ax2.legend(fontsize=7, loc="upper right")

    c, f = r.cloud, r.frontier
    sc = ax3.scatter(c.vols * 100, c.returns * 100, c=(c.returns - 0.05) / np.maximum(c.vols, 1e-9),
                     s=6, cmap="viridis", alpha=0.6)
    ax3.plot(f.vols * 100, f.returns * 100, color=RED, lw=2, label="эффективная граница")
    ax3.scatter(r.vol * 100, r.mu * 100, color="black", s=28, zorder=3)
    for name, v, m in zip(r.names, r.vol, r.mu):
        ax3.annotate(name, (v * 100, m * 100), fontsize=7, xytext=(4, 3), textcoords="offset points")
    ax3.scatter(r.port_vol * 100, r.port_return * 100, marker="*", s=170, color=ORANGE,
                edgecolor="black", zorder=4, label="выбранный портфель")
    ax3.set_xlabel("риск, % годовых")
    ax3.set_ylabel("доходность, % годовых")
    ax3.set_title("Риск и доходность портфелей", fontsize=10)
    ax3.legend(fontsize=7, loc="lower right")
    fig.colorbar(sc, ax=ax3, label="Шарп", pad=0.02, fraction=0.05).ax.tick_params(labelsize=7)

    order = np.argsort(r.weights)
    ax4.barh(np.array(r.names)[order], r.weights[order] * 100, color=GREEN)
    for y, w in enumerate(r.weights[order] * 100):
        ax4.text(w + 1, y, f"{w:.0f}%", va="center", fontsize=8)
    ax4.set_xlim(0, max(100, r.weights.max() * 100 + 12) if r.weights.max() > 0.9 else r.weights.max() * 100 + 15)
    ax4.set_title("Состав оптимального портфеля", fontsize=10)
    ax4.set_xlabel("доля, %")

    for ax in (ax1, ax2, ax3, ax4):
        ax.tick_params(labelsize=8)
        ax.grid(alpha=0.25)
    fig.tight_layout()
