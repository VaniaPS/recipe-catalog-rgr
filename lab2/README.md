# Лабораторна робота № 2 — Об’єктно-реляційне відображення, індексація та тригери PostgreSQL

**Плис Іван, КВ-41 · Варіант 14 · Каталог кулінарних рецептів**

На схемі ЛР1 та базі РГР реалізовано альтернативний Model на SQLAlchemy 2, порівняно індекси **B-tree / Hash** та перевірено тригер **AFTER INSERT OR UPDATE** для журналу публікації рецептів.

**Звіт:** [PDF](report.pdf) · [DOCX для імпорту в Google Docs](report.docx). Посилання на Google Docs ще не додано: для імпорту й надання доступу потрібен вхід до навчального акаунта Google.

## Запуск

Перевірено на PostgreSQL 18.7, pgAdmin 4 v9.19, Python 3.13.17, SQLAlchemy 2.0.59 і Psycopg 3.3.10.

1. Створіть окрему базу `recipe_catalog_lab2`. Використайте копію бази РГР з тестовими даними або послідовно виконайте в порожній базі скрипти [`01_schema_from_erd.sql`](sql/01_schema_from_erd.sql), [`01b_domain_checks.sql`](sql/01b_domain_checks.sql), [`02_test_data.sql`](sql/02_test_data.sql), [`03_rgr.sql`](sql/03_rgr.sql). У другому випадку згенеруйте 100 000 записів через пункт **5** меню.
2. З каталогу `lab2` виконайте в PowerShell:

   ```powershell
   python -m pip install -r requirements.txt
   $env:PGHOST = "127.0.0.1"
   $env:PGPORT = "5432"
   $env:PGDATABASE = "recipe_catalog_lab2"
   $env:PGUSER = "postgres"
   python main.py
   ```

   Підставте порт і роль своєї інсталяції. Пароль можна ввести за запитом або зчитати через `PGPASSFILE`. На локальному комп’ютері робота використовує інсталяцію РГР з портом `55432` і роллю `lab_admin`.

3. Меню **1–4**: список, пошук за ключем і зміна даних усіх чотирьох таблиць. Меню **5**: пакетна генерація SQL; **6**: три ORM-пошуки з тими самими фільтрами, порядком, назвами полів і кількістю збігів, що в РГР.

## Перевірка частин роботи

- **ORM:** [`model.py`](model.py) відображає `Category`, `Ingredient`, `Recipe`, `RecipeIngredient`; збережено `Controller` і `View` РГР. Див. [зіставлення ORM і SQL](evidence/orm-verification.txt) та [сеанс у меню](evidence/orm-console.txt). Початкові SQL-запити РГР збережено в `sql/search_*.sql`.
- **Індекси:** `python benchmark.py` виконує [`index_queries.sql`](sql/index_queries.sql) у двох фазах, оновлює статистику, робить прогрів і п’ять повторів на фазу, записує [вимірювання](evidence/index-measurements.json) й [повні плани](evidence/explain-plans.txt). Він тимчасово прибирає/створює лише два індекси ЛР2 та відкочує DDL після вимірювань. Для ручної перевірки в pgAdmin Query Tool: у копії бази без індексів ЛР2 виконайте `ANALYZE public.recipes; ANALYZE public.categories;`, додайте `EXPLAIN (ANALYZE, BUFFERS)` перед потрібними SELECT, потім виконайте [`indexes.sql`](sql/indexes.sql) і повторіть ті самі запити. Вже наявні індекси РГР мають лишатися в обох фазах.
- **Тригер:** виконайте [`trigger.sql`](sql/trigger.sql), далі [`trigger_checks.sql`](sql/trigger_checks.sql) у Query Tool. Для перегляду таблиці виконайте скрипт до фінального `SELECT` включно, а `ROLLBACK;` — окремо. Вкладка Messages покаже `NOTICE` про відсутній склад. Перевіряються публікація при INSERT та UPDATE, чернетка, редагування часу без зміни публікації та скасування публікації.
