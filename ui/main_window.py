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
        self.geometry("950x650")
        ctk.set_appearance_mode("System")
        ctk.set_default_color_theme("blue")

        self.repo = FinanceRepository()
        self.user_id = 1
        
        self.editing_tx_id = None # ID операции, которую редактируем (если None - значит добавляем новую)

        self.setup_ui()
        self.update_categories()
        self.load_data()

    def setup_ui(self):
        # --- Левая панель: Форма ---
        self.frame_form = ctk.CTkFrame(self, width=300)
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

        # Кнопка Сохранить/Добавить
        self.btn_save = ctk.CTkButton(self.frame_form, text="Добавить", command=self.save_transaction)
        self.btn_save.pack(pady=20, padx=10, fill="x")

        # Кнопка Отмены (скрыта по умолчанию)
        self.btn_cancel = ctk.CTkButton(self.frame_form, text="Отменить редактирование", fg_color="gray", command=self.reset_form)
        
        # --- Правая панель: Таблица ---
        self.frame_table = ctk.CTkFrame(self)
        self.frame_table.pack(side="right", fill="both", expand=True, padx=10, pady=10)

        ctk.CTkLabel(self.frame_table, text="История операций", font=("Arial", 18, "bold")).pack(pady=10)

        columns = ("id", "date", "type", "category", "amount", "currency", "comment")
        self.tree = ttk.Treeview(self.frame_table, columns=columns, show="headings")
        self.tree.heading("id", text="ID")
        self.tree.heading("date", text="Дата")
        self.tree.heading("type", text="Тип")
        self.tree.heading("category", text="Категория")
        self.tree.heading("amount", text="Сумма")
        self.tree.heading("currency", text="Валюта")
        self.tree.heading("comment", text="Комментарий")
        
        self.tree.column("id", width=40)
        self.tree.column("date", width=90)
        self.tree.column("type", width=80)
        self.tree.column("category", width=100)
        self.tree.column("amount", width=80)
        self.tree.column("currency", width=60)
        self.tree.column("comment", width=150)
        
        self.tree.pack(fill="both", expand=True, padx=10, pady=10)

        # Кнопки управления таблицей
        self.frame_btns = ctk.CTkFrame(self.frame_table, fg_color="transparent")
        self.frame_btns.pack(pady=10)

        self.btn_edit = ctk.CTkButton(self.frame_btns, text="Редактировать", width=150, command=self.prepare_edit)
        self.btn_edit.pack(side="left", padx=10)

        self.btn_delete = ctk.CTkButton(self.frame_btns, text="Удалить выбранное", width=150, fg_color="red", command=self.delete_transaction)
        self.btn_delete.pack(side="left", padx=10)

    def on_type_change(self, choice):
        self.update_categories()

    def update_categories(self):
        op_type = "expense" if self.option_type.get() == "Расход" else "income"
        cats = self.repo.get_categories(self.user_id, op_type)
        self.categories_dict = {cat['name']: cat['id'] for cat in cats}
        cat_names = list(self.categories_dict.keys())
        if not cat_names:
            cat_names = ["Нет категорий"]
        self.option_category.configure(values=cat_names)
        self.option_category.set(cat_names[0])

    def save_transaction(self):
        amount_str = self.entry_amount.get()
        date_str = self.entry_date.get()
        comment = self.entry_comment.get()

        try:
            amount = float(amount_str)
            if amount <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Ошибка ввода", "Введите корректную положительную сумму")
            return

        try:
            datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            messagebox.showerror("Ошибка ввода", "Введите дату в формате ГГГГ-ММ-ДД")
            return

        amount_minor = int(amount * 100)
        op_type = "expense" if self.option_type.get() == "Расход" else "income"
        currency = self.option_currency.get()
        cat_name = self.option_category.get()
        category_id = self.categories_dict.get(cat_name, 1)

        try:
            if self.editing_tx_id:
                # РЕЖИМ РЕДАКТИРОВАНИЯ
                self.repo.update_transaction(self.editing_tx_id, amount_minor, currency, date_str, comment)
                messagebox.showinfo("Успех", "Операция обновлена")
                self.reset_form()
            else:
                # РЕЖИМ ДОБАВЛЕНИЯ
                self.repo.add_transaction(self.user_id, category_id, op_type, amount_minor, currency, date_str, comment)
            
            self.load_data()
        except Exception as e:
            messagebox.showerror("Ошибка БД", str(e))

    def prepare_edit(self):
        selected_item = self.tree.selection()
        if not selected_item:
            messagebox.showwarning("Внимание", "Выберите операцию для редактирования")
            return

        item = self.tree.item(selected_item)
        values = item['values']
        
        self.editing_tx_id = values[0] # ID
        
        # Заполняем форму
        self.entry_amount.delete(0, 'end')
        self.entry_amount.insert(0, str(values[4]))
        
        self.entry_date.delete(0, 'end')
        self.entry_date.insert(0, str(values[1]))
        
        self.option_type.set(values[2])
        self.on_type_change(values[2]) # Обновляем категории
        self.option_category.set(values[3])
        self.option_currency.set(values[5])
        
        self.entry_comment.delete(0, 'end')
        if values[6]:
            self.entry_comment.insert(0, str(values[6]))

        # Меняем интерфейс под редактирование
        self.lbl_form_title.configure(text="Редактирование")
        self.btn_save.configure(text="Сохранить изменения")
        self.btn_cancel.pack(pady=5, padx=10, fill="x")

    def reset_form(self):
        self.editing_tx_id = None
        self.lbl_form_title.configure(text="Новая операция")
        self.btn_save.configure(text="Добавить")
        self.btn_cancel.pack_forget()
        
        self.entry_amount.delete(0, 'end')
        self.entry_date.delete(0, 'end')
        self.entry_comment.delete(0, 'end')
        self.option_type.set("Расход")
        self.on_type_change("Расход")

    def load_data(self):
        for row in self.tree.get_children():
            self.tree.delete(row)

        transactions = self.repo.get_transactions(self.user_id)
        for tx in transactions:
            op_type_ru = "Расход" if tx['operation_type'] == 'expense' else "Доход"
            amount_rub = round(tx['amount_minor'] / 100, 2)
            cat_name = "Неизвестно"
            with self.repo._get_connection() as conn:
                cat = conn.execute("SELECT name FROM categories WHERE id = ?", (tx['category_id'],)).fetchone()
                if cat:
                    cat_name = cat['name']
                    
            self.tree.insert("", "end", values=(
                tx['id'], tx['occurred_on'], op_type_ru, cat_name, amount_rub, tx['currency'], tx.get('comment', '')
            ))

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
                self.reset_form()
                messagebox.showinfo("Успех", "Операция удалена")
            except Exception as e:
                messagebox.showerror("Ошибка", f"Не удалось удалить: {e}")

if __name__ == "__main__":
    app = MainWindow()
    app.mainloop()
