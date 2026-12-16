from datetime import date
from time import perf_counter

import psycopg

from model import TABLES


LABELS = {
    "categories": "Категорії",
    "ingredients": "Інгредієнти",
    "recipes": "Рецепти",
    "recipe_ingredients": "Склад рецептів",
    "category_id": "ID категорії",
    "ingredient_id": "ID інгредієнта",
    "recipe_id": "ID рецепта",
    "name": "Назва",
    "description": "Опис",
    "measure_unit": "Одиниця виміру",
    "title": "Назва рецепта",
    "prep_minutes": "Час приготування, хв",
    "instructions": "Інструкція",
    "added_on": "Дата внесення",
    "is_published": "Опубліковано",
    "quantity": "Кількість (до двох знаків після коми)",
}

ERROR_MESSAGES = {
    "23505": "Такий ідентифікатор, назва або пара рецепт–інгредієнт уже існує.",
    "23502": "Обов’язкове поле не заповнено.",
    "23514": "Значення порушує обмеження: час приготування й кількість мають бути додатними.",
    "22003": "Число виходить за допустимий діапазон PostgreSQL.",
    "40001": "Одночасна зміна даних. Повторіть операцію.",
    "40P01": "Одночасна зміна даних. Повторіть операцію.",
}


class Controller:
    def __init__(self, model, view):
        self.model = model
        self.view = view

    def run(self):
        options = {str(i): LABELS[table.name] for i, table in enumerate(TABLES, 1)}
        options.update({"5": "Генерація тестових даних", "6": "Пошук", "0": "Вихід"})
        while True:
            choice = self.view.menu("Каталог кулінарних рецептів — РГР", options)
            if choice == "0":
                return
            try:
                if choice == "5":
                    self.generate()
                elif choice == "6":
                    self.search()
                else:
                    self.crud(TABLES[int(choice) - 1])
            except psycopg.Error as error:
                self.show_db_error(error)
            except FileNotFoundError:
                self.view.message("Потрібні SQL-файли з локального комплекту. Додайте їх поруч із model.py.")

    def show_db_error(self, error, deleting=False):
        if error.sqlstate == "23503":
            message = ("Видалення заборонено (NO ACTION): на запис посилаються інші рядки. "
                       "Спочатку вилучіть або перепризначте залежні записи." if deleting else
                       "Пов’язаний запис не існує. Перевірте введені ID.")
        else:
            message = ERROR_MESSAGES.get(error.sqlstate, "Операцію не виконано. Перевірте стан бази.")
        self.view.message(f"Помилка: {message}")

    def read_field(self, field, default=None):
        label = LABELS[field]
        if field.endswith("_id"):
            return self.view.integer(label, default=default)
        if field == "prep_minutes":
            return self.view.integer(label + " (>0)", low=1, default=default)
        if field == "quantity":
            return self.view.quantity(label, default)
        if field == "added_on":
            return self.view.date(label, default)
        if field == "is_published":
            return self.view.boolean(label, default)
        return self.view.text(label, default)

    def crud(self, table):
        options = {"1": "Список", "2": "Додати", "3": "Редагувати",
                   "4": "Вилучити", "5": "Переглянути за ключем", "0": "Назад"}
        while (choice := self.view.menu(LABELS[table.name], options)) != "0":
            try:
                if choice == "1":
                    self.browse(table)
                elif choice == "2":
                    self.insert(table)
                else:
                    self.existing(table, choice)
            except psycopg.Error as error:
                self.show_db_error(error, deleting=choice == "4")

    def browse(self, table):
        page = self.view.integer("Номер сторінки (10 рядків)", low=1, default=1)
        self.view.rows(self.model.browse(table, 10, (page - 1) * 10))

    def insert(self, table):
        fields = table.fields if table.auto_id else table.keys + table.fields
        defaults = {"added_on": date.today(), "is_published": False}
        values = tuple(self.read_field(field, defaults.get(field)) for field in fields)
        result = self.model.insert(table, values)
        self.view.message("Запис додано:")
        self.view.row(result)

    def existing(self, table, choice):
        key = tuple(self.read_field(field) for field in table.keys)
        old = self.model.find(table, key)
        if old is None:
            self.view.message("Запис не знайдено.")
            return
        self.view.row(old)
        if choice == "3":
            self.view.message("Enter залишає попереднє значення.")
            fields = table.fields if table.auto_id else table.keys + table.fields
            values = tuple(self.read_field(field, old[field]) for field in fields)
            result = self.model.update(table, key, values)
            self.view.message("Запис змінено:" if result else "Запис не знайдено.")
            if result:
                self.view.row(result)
        elif choice == "4" and self.view.boolean("Підтвердити вилучення", False):
            result = self.model.delete(table, key)
            self.view.message("Запис вилучено." if result else "Запис не знайдено.")

    def generate(self):
        count = self.view.integer("Кількість рецептів (1–1000000)", low=1, high=1_000_000)
        started = perf_counter()
        result = self.model.generate(count)
        elapsed = (perf_counter() - started) * 1000
        self.view.message(
            f"Згенеровано: категорії — {result['categories']}; інгредієнти — "
            f"{result['ingredients']}; рецепти — {result['recipes']}; "
            f"позиції складу — {result['positions']}. Час: {elapsed:.2f} мс."
        )

    def search(self):
        options = {"1": "Рецепти за назвою та часом приготування",
                   "2": "Рецепти за інгредієнтом і датами",
                   "3": "Статистика публікації за категоріями", "0": "Назад"}
        while (choice := self.view.menu("Пошук", options)) != "0":
            self.view.message("LIKE: % — будь-яка послідовність, _ — один символ.")
            if choice == "1":
                title = self.view.text("Шаблон назви рецепта", "%")
                low = self.view.integer("Мінімум хвилин", low=1)
                high = self.view.integer("Максимум хвилин", low=low)
                params = {"title": title, "min_minutes": low, "max_minutes": high}
            elif choice == "2":
                ingredient = self.view.text("Шаблон інгредієнта", "%")
                start, end = self.date_range()
                params = {"ingredient": ingredient, "date_from": start, "date_to": end}
            else:
                category = self.view.text("Шаблон категорії", "%")
                published = self.view.boolean("Опубліковані рецепти")
                params = {"category": category, "published": published}
            try:
                rows, total, elapsed = self.model.search(int(choice), params)
                self.view.rows(rows)
                self.view.message(f"Збігів: {total}; показано: {len(rows)}. Час запиту: {elapsed:.2f} мс.")
            except psycopg.Error as error:
                self.show_db_error(error)

    def date_range(self):
        start = self.view.date("Початкова дата")
        while True:
            end = self.view.date("Кінцева дата")
            if end >= start:
                return start, end
            self.view.message("Кінцева дата не може бути раніше початкової.")
