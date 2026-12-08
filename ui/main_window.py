import customtkinter as ctk
from tkinter import messagebox, ttk
from datetime import datetime
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from data.repository import FinanceRepository

class MainWindow(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("FinForecast - Учёт финансов")
        self.geometry("900x600")
        ctk.set_appearance_mode("System")
        ctk.set_default_color_theme("blue")

        self.repo = FinanceRepository()
        self.user_id = 1

        self.setup_ui()
        self.load_data()

    def setup_ui(self):
        self.frame_form = ctk.CTkFrame(self, width=300)
        self.frame_form.pack(side="left", fill="y", padx=10, pady=10)

        ctk.CTkLabel(self.frame_form, text="Новая операция", font=("Arial", 18, "bold")).pack(pady=10)

        ctk.CTkLabel(self.frame_form, text="Сумма:").pack(anchor="w", padx=10)
        self.entry_amount = ctk.CTkEntry(self.frame_form, placeholder_text="0.00")
        self.entry_amount.pack(pady=5, padx=10, fill="x")

        ctk.CTkLabel(self.frame_form, text="Тип:").pack(anchor="w", padx=10)
        self.option_type = ctk.CTkOptionMenu(self.frame_form, values=["Расход", "Доход"])
        self.option_type.pack(pady=5, padx=10, fill="x")

        ctk.CTkLabel(self.frame_form, text="Валюта:").pack(anchor="w", padx=10)
        self.option_currency = ctk.CTkOptionMenu(self.frame_form, values=["RUB", "USD", "EUR"])
        self.option_currency.pack(pady=5, padx=10, fill="x")

        ctk.CTkLabel(self.frame_form, text="Дата (ГГГГ-ММ-ДД):").pack(anchor="w", padx=10)
        self.entry_date = ctk.CTkEntry(self.frame_form, placeholder_text=datetime.now().strftime("%Y-%m-%d"))
        self.entry_date.pack(pady=5, padx=10, fill="x")

        self.btn_add = ctk.CTkButton(self.frame_form, text="Добавить", command=self.add_transaction)
        self.btn_add.pack(pady=20, padx=10, fill="x")

        self.frame_table = ctk.CTkFrame(self)
        self.frame_table.pack(side="right", fill="both", expand=True, padx=10, pady=10)

        ctk.CTkLabel(self.frame_table, text="История операций", font=("Arial", 18, "bold")).pack(pady=10)

        columns = ("id", "date", "type", "amount", "currency")
        self.tree = ttk.Treeview(self.frame_table, columns=columns, show="headings")
        self.tree.heading("id", text="ID")
        self.tree.heading("date", text="Дата")
        self.tree.heading("type", text="Тип")
        self.tree.heading("amount", text="Сумма")
        self.tree.heading("currency", text="Валюта")
        
        self.tree.column("id", width=40)
        self.tree.column("date", width=100)
        self.tree.column("type", width=100)
        self.tree.column("amount", width=100)
        self.tree.column("currency", width=80)
        
        self.tree.pack(fill="both", expand=True, padx=10, pady=10)

        self.btn_delete = ctk.CTkButton(self.frame_table, text="Удалить выбранное", fg_color="red", command=self.delete_transaction)
        self.btn_delete.pack(pady=10)

    def add_transaction(self):
        amount_str = self.entry_amount.get()
        date_str = self.entry_date.get()

        try:
            amount = float(amount_str)
            if amount <= 0:
                raise ValueError("Сумма должна быть больше нуля")
        except ValueError:
            messagebox.showerror("Ошибка ввода", "Введите корректную положительную сумму (например, 150.50)")
            return

        try:
            datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            messagebox.showerror("Ошибка ввода", "Введите дату в формате ГГГГ-ММ-ДД")
            return

        amount_minor = int(amount * 100)
        op_type = "expense" if self.option_type.get() == "Расход" else "income"
        currency = self.option_currency.get()
        category_id = 1

        try:
            self.repo.add_transaction(self.user_id, category_id, op_type, amount_minor, currency, date_str)
            self.load_data()
            self.entry_amount.delete(0, 'end')
        except Exception as e:
            messagebox.showerror("Ошибка БД", str(e))

    def load_data(self):
        for row in self.tree.get_children():
            self.tree.delete(row)

        transactions = self.repo.get_transactions(self.user_id)
        for tx in transactions:
            op_type_ru = "Расход" if tx['operation_type'] == 'expense' else "Доход"
            amount_rub = round(tx['amount_minor'] / 100, 2)
            self.tree.insert("", "end", values=(tx['id'], tx['occurred_on'], op_type_ru, amount_rub, tx['currency']))

    def delete_transaction(self):
        selected_item = self.tree.selection()
        if not selected_item:
            messagebox.showwarning("Внимание", "Выберите операцию для удаления")
            return

        if messagebox.askyesno("Подтверждение", "Вы уверены, что хотите удалить эту операцию?"):
            item = self.tree.item(selected_item)
            tx_id = item['values'][0]
 
            try:
                with self.repo._get_connection() as conn:
                    conn.execute("DELETE FROM transactions WHERE id = ?", (tx_id,))
                self.load_data()
                messagebox.showinfo("Успех", "Операция удалена")
            except Exception as e:
                messagebox.showerror("Ошибка", f"Не удалось удалить: {e}")

if __name__ == "__main__":
    app = MainWindow()
    app.mainloop()
