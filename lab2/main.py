from getpass import getpass
from os import getenv
from pathlib import Path
import sys

import psycopg

if not __package__:
    # Support launching main.py directly from the lab2 folder.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from controller import Controller
from lab2.model import Model as OrmModel
from model import Model as SqlModel
from view import View


def main():
    settings = {
        "host": getenv("PGHOST", "127.0.0.1"),
        "port": getenv("PGPORT", "5432"),
        "dbname": getenv("PGDATABASE", "recipe_catalog_lab2"),
        "user": getenv("PGUSER", "postgres"),
        "connect_timeout": 5,
    }
    view = View()
    try:
        mode = view.menu("Лабораторна робота № 2 — режим доступу до БД", {
            "1": "SQL (Psycopg, модель РГР)",
            "2": "ORM (SQLAlchemy)",
            "0": "Вихід",
        })
        if mode == "0":
            return 0
        model_class = OrmModel if mode == "2" else SqlModel
        try:
            connection = psycopg.connect(**settings)
        except psycopg.OperationalError as error:
            if "no password supplied" not in str(error):
                raise
            connection = psycopg.connect(
                **settings, password=getpass("Пароль PostgreSQL: ")
            )
        with connection:
            Controller(model_class(connection), view).run()
    except psycopg.Error:
        view.message("Не вдалося підключитися до PostgreSQL. Перевірте налаштування.")
        return 1
    except (EOFError, KeyboardInterrupt):
        view.message("\nРоботу завершено.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
