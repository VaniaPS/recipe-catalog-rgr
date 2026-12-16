SELECT r.recipe_id AS "ID", r.title AS "Рецепт", c.name AS "Категорія",
       r.prep_minutes AS "Хв", count(*) OVER () AS total_matches
FROM public.recipes AS r
JOIN public.categories AS c USING (category_id)
WHERE r.title LIKE %(title)s
  AND r.prep_minutes BETWEEN %(min_minutes)s AND %(max_minutes)s
ORDER BY r.recipe_id
LIMIT 20;
