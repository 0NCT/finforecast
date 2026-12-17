"""Окно «Анализ рисков»: Монте-Карло, VaR/CVaR и оптимальный портфель с выводами словами.

Запуск отдельно: py -m ui.risk_window
Из главного окна: from ui.risk_window import open_risk_window; open_risk_window(self)
"""
from tkinter import filedialog

import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from core.quant.report import analyze, demo_prices, format_report
from core.quant.report_plot import draw_report
from core.quant.returns import load_prices_csv

HORIZONS = {"6 месяцев": 0.5, "1 год": 1.0, "2 года": 2.0, "5 лет": 5.0}
LEVELS = {"90%": 0.90, "95%": 0.95, "99%": 0.99}


class RiskFrame(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master)
        self.names, self.prices = demo_prices()
        self.source = "демонстрационные данные"

        bar = ctk.CTkFrame(self)
        bar.pack(fill="x", padx=8, pady=(8, 4))
        ctk.CTkButton(bar, text="Загрузить CSV с ценами", command=self.load_csv).pack(side="left", padx=4)
        ctk.CTkButton(bar, text="Демо-данные", command=self.use_demo, fg_color="gray40").pack(side="left", padx=4)
        ctk.CTkLabel(bar, text="Капитал, ₽").pack(side="left", padx=(14, 2))
        self.capital = ctk.CTkEntry(bar, width=100)
        self.capital.insert(0, "1000000")
        self.capital.pack(side="left")
        ctk.CTkLabel(bar, text="Горизонт").pack(side="left", padx=(14, 2))
        self.horizon = ctk.CTkOptionMenu(bar, values=list(HORIZONS), width=110)
        self.horizon.set("1 год")
        self.horizon.pack(side="left")
        ctk.CTkLabel(bar, text="Уровень").pack(side="left", padx=(14, 2))
        self.level = ctk.CTkOptionMenu(bar, values=list(LEVELS), width=80)
        self.level.set("95%")
        self.level.pack(side="left")
        ctk.CTkLabel(bar, text="Безриск, %").pack(side="left", padx=(14, 2))
        self.rf = ctk.CTkEntry(bar, width=50)
        self.rf.insert(0, "5")
        self.rf.pack(side="left")
        ctk.CTkButton(bar, text="Рассчитать", command=self.run).pack(side="left", padx=12)

        self.status = ctk.CTkLabel(self, text="", anchor="w")
        self.status.pack(fill="x", padx=12)

        self.figure = Figure(figsize=(10, 6), dpi=100)
        self.canvas = FigureCanvasTkAgg(self.figure, master=self)
        self.canvas.get_tk_widget().pack(fill="both", expand=True, padx=8, pady=4)

        self.text = ctk.CTkTextbox(self, height=210, wrap="word")
        self.text.pack(fill="x", padx=8, pady=(0, 8))
        self.run()

    def load_csv(self):
        path = filedialog.askopenfilename(filetypes=[("CSV", "*.csv")])
        if not path:
            return
        try:
            self.names, self.prices = load_prices_csv(path)
            self.source = path.replace("\\", "/").split("/")[-1]
        except Exception as exc:
            self.status.configure(text=f"Не удалось прочитать файл: {exc}", text_color="#d1495b")
            return
        self.run()

    def use_demo(self):
        self.names, self.prices = demo_prices()
        self.source = "демонстрационные данные"
        self.run()

    def run(self):
        try:
            capital = float(self.capital.get().replace(" ", "").replace(",", "."))
            rf = float(self.rf.get().replace(",", ".")) / 100
            report = analyze(self.prices, self.names, capital=capital,
                             horizon=HORIZONS[self.horizon.get()], alpha=LEVELS[self.level.get()],
                             risk_free=rf)
        except Exception as exc:
            self.status.configure(text=f"Ошибка расчёта: {exc}", text_color="#d1495b")
            return
        self.status.configure(text=f"Данные: {self.source}, активов: {len(self.names)}, "
                                   f"наблюдений: {len(self.prices)}", text_color="gray60")
        draw_report(self.figure, report)
        self.canvas.draw()
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", format_report(report))
        self.text.configure(state="disabled")


def open_risk_window(master):
    win = ctk.CTkToplevel(master)
    win.title("Анализ рисков и портфеля")
    win.geometry("1100x900")
    RiskFrame(win).pack(fill="both", expand=True)
    win.focus()
    return win


if __name__ == "__main__":
    root = ctk.CTk()
    root.title("Анализ рисков и портфеля")
    root.geometry("1100x900")
    RiskFrame(root).pack(fill="both", expand=True)
    root.mainloop()
