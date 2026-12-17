from dataclasses import dataclass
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

GENERATE_SQL = """
WITH batch AS MATERIALIZED (
    SELECT gen_random_uuid()::text AS suffix
), new_categories AS (
    INSERT INTO public.categories (name, description)
    SELECT label || ' [РГР ' || suffix || ']', 'Згенерована категорія'
    FROM batch
    CROSS JOIN unnest(ARRAY['Салати', 'Гарніри', 'Десерти']) AS category(label)
    RETURNING category_id
), new_ingredients AS (
    INSERT INTO public.ingredients (name, measure_unit)
    SELECT label || ' [РГР ' || suffix || ']', unit
    FROM batch
    CROSS JOIN (VALUES ('Помідор', 'г'), ('Рис', 'г'),
                       ('Вода', 'мл'), ('Яблуко', 'г')) AS ingredient(label, unit)
    RETURNING ingredient_id
), category_pool AS (
    SELECT array_agg(category_id ORDER BY category_id) AS ids
    FROM new_categories
), ingredient_pool AS (
    SELECT array_agg(ingredient_id ORDER BY ingredient_id) AS ids
    FROM new_ingredients
), new_recipes AS (
    INSERT INTO public.recipes (title, prep_minutes, instructions,
                                category_id, added_on, is_published)
    SELECT 'Тестовий рецепт ' || n,
           5 + floor(random() * 116)::int,
           'Підготувати інгредієнти та змішати.',
           ids[1 + floor(random() * cardinality(ids))::int],
           DATE '2026-01-01' + floor(random() * 365)::int,
           random() < 0.5
    FROM category_pool
    CROSS JOIN generate_series(1, %(count)s::integer) AS series(n)
    RETURNING recipe_id
), new_positions AS (
    INSERT INTO public.recipe_ingredients (recipe_id, ingredient_id, quantity)
    SELECT recipe_id, ids[1 + floor(random() * cardinality(ids))::int],
           (1 + floor(random() * 50000)::int) / 100.0
    FROM new_recipes CROSS JOIN ingredient_pool
    RETURNING recipe_id
)
SELECT (SELECT count(*) FROM new_categories) AS categories,
       (SELECT count(*) FROM new_ingredients) AS ingredients,
       (SELECT count(*) FROM new_recipes) AS recipes,
       (SELECT count(*) FROM new_positions) AS positions;
"""

SEARCH_BY_TITLE_SQL = """
SELECT r.recipe_id AS "ID", r.title AS "Рецепт", c.name AS "Категорія",
       r.prep_minutes AS "Хв", count(*) OVER () AS total_matches
FROM public.recipes AS r
JOIN public.categories AS c USING (category_id)
WHERE r.title LIKE %(title)s
  AND r.prep_minutes BETWEEN %(min_minutes)s AND %(max_minutes)s
ORDER BY r.recipe_id
LIMIT 20;
"""

SEARCH_BY_INGREDIENT_SQL = """
SELECT r.recipe_id AS "ID", r.title AS "Рецепт", i.name AS "Інгредієнт",
       ri.quantity AS "Кількість", i.measure_unit AS "Од.",
       r.added_on AS "Дата", count(*) OVER () AS total_matches
FROM public.recipes AS r
JOIN public.recipe_ingredients AS ri USING (recipe_id)
JOIN public.ingredients AS i USING (ingredient_id)
WHERE i.name LIKE %(ingredient)s
  AND r.added_on BETWEEN %(date_from)s AND %(date_to)s
ORDER BY r.added_on, r.recipe_id, i.ingredient_id
LIMIT 20;
"""

SEARCH_CATEGORY_STATS_SQL = """
SELECT c.category_id AS "ID", c.name AS "Категорія",
       count(*) AS "Рецептів", round(avg(r.prep_minutes), 2) AS "Сер. хв",
       count(*) OVER () AS total_matches
FROM public.categories AS c
JOIN public.recipes AS r USING (category_id)
WHERE c.name LIKE %(category)s
  AND r.is_published = %(published)s
GROUP BY c.category_id, c.name
ORDER BY count(*) DESC, c.category_id
LIMIT 20;
"""

SEARCH_QUERIES = (SEARCH_BY_TITLE_SQL, SEARCH_BY_INGREDIENT_SQL, SEARCH_CATEGORY_STATS_SQL)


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
        return self._query(GENERATE_SQL, {"count": count})[0]

    def search(self, number, params):
        statement = SEARCH_QUERIES[number - 1]
        with self.connection.transaction(), self.connection.cursor(row_factory=dict_row) as cursor:
            started = perf_counter()
            cursor.execute(statement, params)
            rows = cursor.fetchall()
            elapsed_ms = (perf_counter() - started) * 1000
        total = rows[0]["total_matches"] if rows else 0
        for row in rows:
            row.pop("total_matches")
        return rows, total, elapsed_ms
