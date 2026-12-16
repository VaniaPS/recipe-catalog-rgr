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
