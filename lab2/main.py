from getpass import getpass
from os import getenv

import psycopg

from controller import Controller
from model import Model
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
        try:
            connection = psycopg.connect(**settings)
        except psycopg.OperationalError as error:
            if "no password supplied" not in str(error):
                raise
            connection = psycopg.connect(
                **settings, password=getpass("Пароль PostgreSQL: ")
            )
        with connection:
            Controller(Model(connection), view).run()
    except psycopg.Error:
        view.message("Не вдалося підключитися до PostgreSQL. Перевірте налаштування.")
        return 1
    except (EOFError, KeyboardInterrupt):
        view.message("\nРоботу завершено.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
