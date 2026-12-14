from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

from psycopg import sql
from psycopg.rows import dict_row


@dataclass(frozen=True)
class Table:
    name: str
    keys: tuple[str, ...]
    fields: tuple[str, ...]
    auto_id: bool = True


TABLES = (
    Table("categories", ("category_id",), ("name", "description")),
    Table("ingredients", ("ingredient_id",), ("name", "measure_unit")),
    Table("recipes", ("recipe_id",),
          ("title", "prep_minutes", "instructions", "category_id", "added_on", "is_published")),
    Table("recipe_ingredients", ("recipe_id", "ingredient_id"), ("quantity",), False),
)

SQL_DIR = Path(__file__).with_name("sql")
SEARCH_FILES = ("search_by_title.sql", "search_by_ingredient.sql", "search_category_stats.sql")


def identifiers(columns):
    return sql.SQL(", ").join(map(sql.Identifier, columns))


class Model:
    def __init__(self, connection):
        self.connection = connection

    def _query(self, statement, params):
        # Commit on success; on error rollback before returning to the menu.
        with self.connection.transaction(), self.connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute(statement, params)
            return cursor.fetchall()

    def browse(self, table, limit, offset):
        statement = sql.SQL("SELECT * FROM {} ORDER BY {} LIMIT %s OFFSET %s").format(
            sql.Identifier("public", table.name), identifiers(table.keys)
        )
        return self._query(statement, (limit, offset))

    def find(self, table, key):
        statement = sql.SQL("SELECT * FROM {} WHERE {}").format(
            sql.Identifier("public", table.name), self._key_filter(table)
        )
        rows = self._query(statement, key)
        return rows[0] if rows else None

    def insert(self, table, values):
        columns = table.fields if table.auto_id else table.keys + table.fields
        statement = sql.SQL("INSERT INTO {} ({}) VALUES ({}) RETURNING *").format(
            sql.Identifier("public", table.name),
            identifiers(columns),
            sql.SQL(", ").join(sql.Placeholder() for _ in columns),
        )
        return self._query(statement, values)[0]

    def update(self, table, key, values):
        # The two FK columns of a composition row can be reassigned together.
        columns = table.fields if table.auto_id else table.keys + table.fields
        assignments = sql.SQL(", ").join(
            sql.SQL("{} = %s").format(sql.Identifier(column)) for column in columns
        )
        statement = sql.SQL("UPDATE {} SET {} WHERE {} RETURNING *").format(
            sql.Identifier("public", table.name), assignments, self._key_filter(table)
        )
        rows = self._query(statement, values + key)
        return rows[0] if rows else None

    def delete(self, table, key):
        statement = sql.SQL("DELETE FROM {} WHERE {} RETURNING *").format(
            sql.Identifier("public", table.name), self._key_filter(table)
        )
        rows = self._query(statement, key)
        return rows[0] if rows else None

    @staticmethod
    def _key_filter(table):
        return sql.SQL(" AND ").join(
            sql.SQL("{} = %s").format(sql.Identifier(key)) for key in table.keys
        )

    def generate(self, count):
        statement = (SQL_DIR / "generate.sql").read_text(encoding="utf-8")
        return self._query(statement, {"count": count})[0]

    def search(self, number, params):
        statement = (SQL_DIR / SEARCH_FILES[number - 1]).read_text(encoding="utf-8")
        with self.connection.transaction(), self.connection.cursor(row_factory=dict_row) as cursor:
            started = perf_counter()
            cursor.execute(statement, params)
            rows = cursor.fetchall()
            elapsed_ms = (perf_counter() - started) * 1000
        total = rows[0]["total_matches"] if rows else 0
        for row in rows:
            row.pop("total_matches")
        return rows, total, elapsed_ms
