from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from time import perf_counter

import psycopg
from sqlalchemy import (
    Boolean, CheckConstraint, Date, ForeignKey, Identity, Numeric, Text,
    UniqueConstraint, create_engine, func, inspect, select, text,
)
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import (
    DeclarativeBase, Mapped, Session, mapped_column, relationship,
)
from sqlalchemy.orm.attributes import flag_modified
from sqlalchemy.pool import StaticPool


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
SQL_DIR = Path(__file__).resolve().parent


class Base(DeclarativeBase):
    pass


class Category(Base):
    __tablename__ = "categories"
    __table_args__ = (UniqueConstraint("name", name="categories_name_key"), {"schema": "public"})

    category_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    recipes: Mapped[list["Recipe"]] = relationship(
        back_populates="category", passive_deletes="all"
    )


class Ingredient(Base):
    __tablename__ = "ingredients"
    __table_args__ = (UniqueConstraint("name", name="ingredients_name_key"), {"schema": "public"})

    ingredient_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    measure_unit: Mapped[str] = mapped_column(Text)
    positions: Mapped[list["RecipeIngredient"]] = relationship(
        back_populates="ingredient", passive_deletes="all"
    )


class Recipe(Base):
    __tablename__ = "recipes"
    __table_args__ = (
        CheckConstraint("prep_minutes > 0", name="recipes_prep_minutes_check"),
        {"schema": "public"},
    )

    recipe_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    title: Mapped[str] = mapped_column(Text)
    prep_minutes: Mapped[int]
    instructions: Mapped[str] = mapped_column(Text)
    category_id: Mapped[int] = mapped_column(ForeignKey(
        "public.categories.category_id", onupdate="NO ACTION", ondelete="NO ACTION"
    ))
    added_on: Mapped[date] = mapped_column(Date().evaluates_none(), server_default=text("CURRENT_DATE"))
    is_published: Mapped[bool] = mapped_column(Boolean().evaluates_none(), server_default=text("false"))
    category: Mapped[Category] = relationship(back_populates="recipes")
    positions: Mapped[list["RecipeIngredient"]] = relationship(
        back_populates="recipe", passive_deletes="all"
    )


class RecipeIngredient(Base):
    __tablename__ = "recipe_ingredients"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="recipe_ingredients_quantity_check"),
        {"schema": "public"},
    )

    recipe_id: Mapped[int] = mapped_column(ForeignKey(
        "public.recipes.recipe_id", onupdate="NO ACTION", ondelete="NO ACTION"
    ), primary_key=True)
    ingredient_id: Mapped[int] = mapped_column(ForeignKey(
        "public.ingredients.ingredient_id", onupdate="NO ACTION", ondelete="NO ACTION"
    ), primary_key=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(9, 2))
    recipe: Mapped[Recipe] = relationship(back_populates="positions")
    ingredient: Mapped[Ingredient] = relationship(back_populates="positions")


MODELS = {entity.__tablename__: entity for entity in (Category, Ingredient, Recipe, RecipeIngredient)}


class Model:
    def __init__(self, connection):
        self.connection = connection
        # The CLI owns this single, already authenticated Psycopg connection.
        self.engine = create_engine("postgresql+psycopg://", creator=lambda: connection,
                                    poolclass=StaticPool)

    @contextmanager
    def _session(self):
        with Session(self.engine) as session:
            try:
                yield session
                session.commit()
            except DBAPIError as error:
                session.rollback()
                if isinstance(error.orig, psycopg.Error):
                    raise error.orig from error
                raise
            except Exception:
                session.rollback()
                raise

    @staticmethod
    def _row(entity):
        if entity is None:
            return None
        return {column.key: getattr(entity, column.key) for column in inspect(entity).mapper.columns}

    @staticmethod
    def _values(table, values):
        fields = table.fields if table.auto_id else table.keys + table.fields
        return dict(zip(fields, values, strict=True))

    def browse(self, table, limit, offset):
        entity = MODELS[table.name]
        order = [getattr(entity, name) for name in table.keys]
        with self._session() as session:
            return [self._row(row) for row in session.scalars(
                select(entity).order_by(*order).limit(limit).offset(offset)
            )]

    def find(self, table, key):
        with self._session() as session:
            return self._row(session.get(MODELS[table.name], key))

    def insert(self, table, values):
        entity = MODELS[table.name](**self._values(table, values))
        with self._session() as session:
            session.add(entity)
            session.flush()
            session.refresh(entity)
            return self._row(entity)

    def update(self, table, key, values):
        with self._session() as session:
            entity = session.get(MODELS[table.name], key, with_for_update=True)
            if entity is None:
                return None
            for field, value in self._values(table, values).items():
                setattr(entity, field, value)
            # The SQL Model issued UPDATE even when Enter kept every value.
            flag_modified(entity, table.fields[0])
            session.flush()
            session.refresh(entity)
            return self._row(entity)

    def delete(self, table, key):
        with self._session() as session:
            entity = session.get(MODELS[table.name], key, with_for_update=True)
            row = self._row(entity)
            if entity is not None:
                session.delete(entity)
            return row

    def generate(self, count):
        statement = (SQL_DIR / "generate.sql").read_text(encoding="utf-8")
        with self._session() as session:
            result = session.connection().exec_driver_sql(statement, {"count": count})
            return dict(result.mappings().one())

    def search(self, number, params):
        r, c, i, ri = Recipe, Category, Ingredient, RecipeIngredient
        total = func.count().over().label("total_matches")
        if number == 1:
            statement = (
                select(r.recipe_id.label("ID"), r.title.label("Рецепт"), c.name.label("Категорія"),
                       r.prep_minutes.label("Хв"), total)
                .join(r.category)
                .where(r.title.like(params["title"]),
                       r.prep_minutes.between(params["min_minutes"], params["max_minutes"]))
                .order_by(r.recipe_id)
            )
        elif number == 2:
            statement = (
                select(r.recipe_id.label("ID"), r.title.label("Рецепт"), i.name.label("Інгредієнт"),
                       ri.quantity.label("Кількість"), i.measure_unit.label("Од."),
                       r.added_on.label("Дата"), total)
                .join(r.positions).join(ri.ingredient)
                .where(i.name.like(params["ingredient"]),
                       r.added_on.between(params["date_from"], params["date_to"]))
                .order_by(r.added_on, r.recipe_id, i.ingredient_id)
            )
        else:
            count = func.count()
            statement = (
                select(c.category_id.label("ID"), c.name.label("Категорія"), count.label("Рецептів"),
                       func.round(func.avg(r.prep_minutes), 2).label("Сер. хв"), total)
                .join(c.recipes)
                .where(c.name.like(params["category"]), r.is_published == params["published"])
                .group_by(c.category_id, c.name)
                .order_by(count.desc(), c.category_id)
            )
        with self._session() as session:
            started = perf_counter()
            rows = [dict(row) for row in session.execute(statement.limit(20)).mappings()]
            elapsed_ms = (perf_counter() - started) * 1000
        matches = rows[0]["total_matches"] if rows else 0
        for row in rows:
            row.pop("total_matches")
        return rows, matches, elapsed_ms
