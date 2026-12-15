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
