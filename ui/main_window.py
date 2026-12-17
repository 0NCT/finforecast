import asyncio
from collections import defaultdict

import numpy as np

from core.analytics import linear_regression
from core.currency import get_rates
import customtkinter as ctk
from tkinter import messagebox, ttk
from datetime import datetime, timedelta
import sys
import os
import time
import threading
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import numpy as np

plt.rcParams['font.sans-serif'] = ['Arial', 'DejaVu Sans', 'Liberation Sans']
plt.rcParams['axes.unicode_minus'] = False

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from data.repository import FinanceRepository
from ui.risk_window import RiskFrame

class AmidIntegration:
    @staticmethod
    def fetch_exchange_rates():
        result = asyncio.run(get_rates())
        return {
            "USD": float(result.rates["USD"]),
            "EUR": float(result.rates["EUR"]),
            "fetched_at": datetime.combine(result.rate_date, datetime.min.time()),
            "stale": result.stale,
            "source": result.source,
        }

    @staticmethod
    def predict_expenses(amounts, dates):
        if len(amounts) < 2 or len(amounts) != len(dates):
            return None
        days = [datetime.strptime(d, "%Y-%m-%d").date() for d in dates]
        first = min(days)
        totals = defaultdict(float)
        for day, amount in zip(days, amounts):
            totals[(day - first).days] += float(amount)
        span = max(totals) + 1
        if span < 2:
            return None
        daily = [totals.get(i, 0.0) for i in range(span)]
        slope, intercept = linear_regression(daily)
        return np.array([max(0.0, slope * (day - first).days + intercept) for day in days])
class MainWindow(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("FinForecast - Учёт финансов")
        self.geometry("1100x750")
        ctk.set_appearance_mode("System")
        ctk.set_default_color_theme("blue")

        self.repo = FinanceRepository()
        self.user_id = 1
        self.editing_tx_id = None
        self.current_rates = None

        self.setup_ui()
        self.update_categories()
        self.load_data()
        
        self.load_rates_async()

    def setup_ui(self):
        self.tabview = ctk.CTkTabview(self)
        self.tabview.pack(fill="both", expand=True, padx=10, pady=10)
        
        self.tab_history = self.tabview.add("История операций")
        self.tab_charts = self.tabview.add("Статистика и Прогноз")
        self.tab_risk = self.tabview.add("Анализ рисков")
        RiskFrame(self.tab_risk).pack(fill="both", expand=True)

        self.setup_history_tab()
        self.setup_charts_tab()

    def setup_history_tab(self):
        self.frame_form = ctk.CTkFrame(self.tab_history, width=300)
        self.frame_form.pack(side="left", fill="y", padx=10, pady=10)

        self.lbl_form_title = ctk.CTkLabel(self.frame_form, text="Новая операция", font=("Arial", 18, "bold"))
        self.lbl_form_title.pack(pady=10)

        ctk.CTkLabel(self.frame_form, text="Сумма:").pack(anchor="w", padx=10)
        self.entry_amount = ctk.CTkEntry(self.frame_form, placeholder_text="0.00")
        self.entry_amount.pack(pady=5, padx=10, fill="x")

        ctk.CTkLabel(self.frame_form, text="Тип:").pack(anchor="w", padx=10)
        self.option_type = ctk.CTkOptionMenu(self.frame_form, values=["Расход", "Доход"], command=self.on_type_change)
        self.option_type.pack(pady=5, padx=10, fill="x")

        ctk.CTkLabel(self.frame_form, text="Категория:").pack(anchor="w", padx=10)
        self.option_category = ctk.CTkOptionMenu(self.frame_form, values=["Загрузка..."])
        self.option_category.pack(pady=5, padx=10, fill="x")

        ctk.CTkLabel(self.frame_form, text="Валюта:").pack(anchor="w", padx=10)
        self.option_currency = ctk.CTkOptionMenu(self.frame_form, values=["RUB", "USD", "EUR"])
        self.option_currency.pack(pady=5, padx=10, fill="x")

        ctk.CTkLabel(self.frame_form, text="Дата (ГГГГ-ММ-ДД):").pack(anchor="w", padx=10)
        self.entry_date = ctk.CTkEntry(self.frame_form, placeholder_text=datetime.now().strftime("%Y-%m-%d"))
        self.entry_date.pack(pady=5, padx=10, fill="x")

        ctk.CTkLabel(self.frame_form, text="Комментарий:").pack(anchor="w", padx=10)
        self.entry_comment = ctk.CTkEntry(self.frame_form, placeholder_text="Необязательно")
        self.entry_comment.pack(pady=5, padx=10, fill="x")

        self.btn_save = ctk.CTkButton(self.frame_form, text="Добавить", command=self.save_transaction)
        self.btn_save.pack(pady=20, padx=10, fill="x")
        self.btn_cancel = ctk.CTkButton(self.frame_form, text="Отменить", fg_color="gray", command=self.reset_form)

        self.frame_table = ctk.CTkFrame(self.tab_history)
        self.frame_table.pack(side="right", fill="both", expand=True, padx=10, pady=10)

        columns = ("id", "date", "type", "category", "amount", "currency", "comment")
        self.tree = ttk.Treeview(self.frame_table, columns=columns, show="headings")
        for col, text, w in zip(columns, ["ID", "Дата", "Тип", "Категория", "Сумма", "Валюта", "Комментарий"], [40, 90, 80, 100, 80, 60, 150]):
            self.tree.heading(col, text=text)
            self.tree.column(col, width=w)
        self.tree.pack(fill="both", expand=True, padx=10, pady=10)

        self.frame_btns = ctk.CTkFrame(self.frame_table, fg_color="transparent")
        self.frame_btns.pack(pady=10)
        ctk.CTkButton(self.frame_btns, text="Редактировать", width=150, command=self.prepare_edit).pack(side="left", padx=10)
        ctk.CTkButton(self.frame_btns, text="Удалить", width=150, fg_color="red", command=self.delete_transaction).pack(side="left", padx=10)

    def setup_charts_tab(self):
        self.frame_filters = ctk.CTkFrame(self.tab_charts)
        self.frame_filters.pack(fill="x", padx=10, pady=5)
        
        ctk.CTkLabel(self.frame_filters, text="Период с:").pack(side="left", padx=5)
        self.entry_start_date = ctk.CTkEntry(self.frame_filters, placeholder_text="ГГГГ-ММ-ДД", width=120)
        self.entry_start_date.pack(side="left", padx=5)
        
        ctk.CTkLabel(self.frame_filters, text="по:").pack(side="left", padx=5)
        self.entry_end_date = ctk.CTkEntry(self.frame_filters, placeholder_text="ГГГГ-ММ-ДД", width=120)
        self.entry_end_date.pack(side="left", padx=5)
        
        ctk.CTkButton(self.frame_filters, text="Применить фильтр", width=120, command=self.load_data).pack(side="left", padx=10)
        
        self.lbl_rates_status = ctk.CTkLabel(self.frame_filters, text="Курсы валют: не загружены", text_color="gray")
        self.lbl_rates_status.pack(side="right", padx=10)

        self.fig, (self.ax1, self.ax2) = plt.subplots(1, 2, figsize=(10, 5))
        self.fig.patch.set_facecolor('#2b2b2b')
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.tab_charts)
        self.canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=10)

    def load_rates_async(self):
        self.lbl_rates_status.configure(text="Загрузка курсов...", text_color="yellow")
        
        def fetch():
            try:
                rates = AmidIntegration.fetch_exchange_rates()
                self.current_rates = rates
                self.after(0, self.load_data)
                
                if datetime.now() - rates['fetched_at'] > timedelta(days=1):
                    self.lbl_rates_status.configure(text="Внимание: Курс устарел!", text_color="orange")
                else:
                    self.lbl_rates_status.configure(text=f"USD: {rates['USD']} | EUR: {rates['EUR']}", text_color="green")
            except Exception:
                self.lbl_rates_status.configure(text="Ошибка сети: курсы не загружены", text_color="red")
        
        threading.Thread(target=fetch, daemon=True).start()

    def _to_rub(self, amount_minor, currency):
        amount = amount_minor / 100
        if currency == "RUB":
            return amount
        rates = self.current_rates
        if not rates or currency not in rates:
            return None
        return amount * rates[currency]

    def update_charts(self, transactions):
        self.ax1.clear()
        self.ax2.clear()
        
        if not transactions:
            self.ax1.text(0.5, 0.5, 'Нет данных для графика', ha='center', va='center', color='white', fontsize=14)
            self.ax1.set_title("Расходы по категориям", color='white')
            self.ax1.axis('off')
            self.ax2.text(0.5, 0.5, 'Нет данных для прогноза', ha='center', va='center', color='white', fontsize=14)
            self.ax2.set_title("Прогноз расходов", color='white')
            self.ax2.axis('off')
            self.canvas.draw()
            return

        expenses_by_cat = {}
        dates = []
        amounts = []
        skipped = 0

        for tx in transactions:
            if tx['operation_type'] == 'expense':
                amount_rub = self._to_rub(tx['amount_minor'], tx['currency'])
                if amount_rub is None:
                    skipped += 1
                    continue
                with self.repo._get_connection() as conn:
                    cat = conn.execute("SELECT name FROM categories WHERE id = ?", (tx['category_id'],)).fetchone()
                    cat_name = cat['name'] if cat else "Другое"
                expenses_by_cat[cat_name] = expenses_by_cat.get(cat_name, 0) + amount_rub
                dates.append(tx['occurred_on'])
                amounts.append(amount_rub)

        if expenses_by_cat:
            labels = list(expenses_by_cat.keys())
            sizes = list(expenses_by_cat.values())
            self.ax1.pie(sizes, labels=labels, autopct='%1.1f%%', textprops={'color': 'white'})
            title = "Расходы по категориям (₽)"
            if skipped:
                title += f" — без {skipped} валютных операций (нет курса)"
            self.ax1.set_title(title, color='white')
        else:
            self.ax1.text(0.5, 0.5, 'Нет расходов', ha='center', va='center', color='white')
            self.ax1.set_title("Расходы по категориям", color='white')

        if len(dates) >= 2:
            dates = dates[::-1]
            amounts = amounts[::-1]
            
            trend = AmidIntegration.predict_expenses(amounts, dates)
            
            dt_objs = [datetime.strptime(d, "%Y-%m-%d") for d in dates]
            
            self.ax2.plot(dt_objs, amounts, 'o', color='#1f77b4', label='Фактические')
            
            if trend is not None:
                self.ax2.plot(dt_objs, trend, '-', color='red', label='Прогноз (Амид)')
                
            self.ax2.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d'))
            self.fig.autofmt_xdate()
            self.ax2.legend()
            self.ax2.set_title("Прогноз тренда расходов", color='white')
        else:
            self.ax2.text(0.5, 0.5, 'Недостаточно данных', ha='center', va='center', color='white')
            self.ax2.set_title("Прогноз тренда", color='white')

        self.ax2.tick_params(colors='white')
        self.ax2.spines['bottom'].set_color('white')
        self.ax2.spines['left'].set_color('white')
        self.canvas.draw()

    def on_type_change(self, choice):
        self.update_categories()

    def update_categories(self):
        op_type = "expense" if self.option_type.get() == "Расход" else "income"
        cats = self.repo.get_categories(self.user_id, op_type)
        self.categories_dict = {cat['name']: cat['id'] for cat in cats}
        cat_names = list(self.categories_dict.keys()) or ["Нет категорий"]
        self.option_category.configure(values=cat_names)
        self.option_category.set(cat_names[0])

    def save_transaction(self):
        amount_str = self.entry_amount.get()
        date_str = self.entry_date.get()

        try:
            amount = float(amount_str)
            if amount <= 0: raise ValueError
        except ValueError:
            messagebox.showerror("Ошибка ввода", "Введите корректную сумму")
            return

        try:
            datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            messagebox.showerror("Ошибка ввода", "Введите дату в формате ГГГГ-ММ-ДД")
            return

        amount_minor = int(amount * 100)
        op_type = "expense" if self.option_type.get() == "Расход" else "income"
        cat_name = self.option_category.get()
        category_id = self.categories_dict.get(cat_name, 1)

        try:
            if self.editing_tx_id:
                self.repo.update_transaction(self.editing_tx_id, amount_minor, self.option_currency.get(), date_str, self.entry_comment.get())
                self.reset_form()
            else:
                self.repo.add_transaction(self.user_id, category_id, op_type, amount_minor, self.option_currency.get(), date_str, self.entry_comment.get())
            self.load_data()
        except Exception as e:
            messagebox.showerror("Ошибка БД", str(e))

    def load_data(self):
        start_date = self.entry_start_date.get().strip() if hasattr(self, 'entry_start_date') else None
        end_date = self.entry_end_date.get().strip() if hasattr(self, 'entry_end_date') else None
        
        if start_date:
            try: datetime.strptime(start_date, "%Y-%m-%d")
            except ValueError: 
                messagebox.showerror("Ошибка", "Неверный формат даты 'с'")
                return
        if end_date:
            try: datetime.strptime(end_date, "%Y-%m-%d")
            except ValueError: 
                messagebox.showerror("Ошибка", "Неверный формат даты 'по'")
                return

        for row in self.tree.get_children():
            self.tree.delete(row)

        transactions = self.repo.get_transactions_filtered(self.user_id, start_date if start_date else None, end_date if end_date else None)
        
        for tx in transactions:
            op_type_ru = "Расход" if tx['operation_type'] == 'expense' else "Доход"
            amount_rub = round(tx['amount_minor'] / 100, 2)
            cat_name = "Неизвестно"
            with self.repo._get_connection() as conn:
                cat = conn.execute("SELECT name FROM categories WHERE id = ?", (tx['category_id'],)).fetchone()
                if cat: cat_name = cat['name']
            self.tree.insert("", "end", values=(tx['id'], tx['occurred_on'], op_type_ru, cat_name, amount_rub, tx['currency'], tx.get('comment', '')))
        
        self.update_charts(transactions)

    def prepare_edit(self):
        selected_item = self.tree.selection()
        if not selected_item:
            messagebox.showwarning("Внимание", "Выберите операцию")
            return
        values = self.tree.item(selected_item)['values']
        self.editing_tx_id = values[0]
        
        self.entry_amount.delete(0, 'end'); self.entry_amount.insert(0, str(values[4]))
        self.entry_date.delete(0, 'end'); self.entry_date.insert(0, str(values[1]))
        self.option_type.set(values[2]); self.on_type_change(values[2])
        self.option_category.set(values[3]); self.option_currency.set(values[5])
        self.entry_comment.delete(0, 'end')
        if values[6]: self.entry_comment.insert(0, str(values[6]))
        self.lbl_form_title.configure(text="Редактирование")
        self.btn_save.configure(text="Сохранить")
        self.btn_cancel.pack(pady=5, padx=10, fill="x")

    def reset_form(self):
        self.editing_tx_id = None
        self.lbl_form_title.configure(text="Новая операция")
        self.btn_save.configure(text="Добавить")
        self.btn_cancel.pack_forget()
        self.entry_amount.delete(0, 'end'); self.entry_date.delete(0, 'end'); self.entry_comment.delete(0, 'end')
        self.option_type.set("Расход"); self.on_type_change("Расход")

    def delete_transaction(self):
        selected_item = self.tree.selection()
        if not selected_item: return
        if messagebox.askyesno("Подтверждение", "Удалить операцию?"):
            tx_id = self.tree.item(selected_item)['values'][0]
            try:
                with self.repo._get_connection() as conn:
                    conn.execute("DELETE FROM transactions WHERE id = ?", (tx_id,))
                self.load_data()
                self.reset_form()
            except Exception as e:
                messagebox.showerror("Ошибка", f"Не удалось удалить: {e}")

if __name__ == "__main__":
    app = MainWindow()
    app.mainloop()
