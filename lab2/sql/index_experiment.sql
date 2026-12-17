-- 1. Оновити статистику в копії бази РГР без індексів ЛР2.
ANALYZE public.recipes;
ANALYZE public.categories;

-- 2. Виконати Q1–Q5 по одному з префіксом EXPLAIN (ANALYZE, BUFFERS).
-- Q1: пошук рецепта за точною назвою.
SELECT recipe_id, title, prep_minutes
FROM public.recipes
WHERE title = 'Тестовий рецепт 24680';

-- Q2: перші 20 рецептів за зростанням часу в короткому діапазоні.
SELECT recipe_id, title, prep_minutes
FROM public.recipes
WHERE prep_minutes BETWEEN 5 AND 10
ORDER BY prep_minutes, recipe_id
LIMIT 20;

-- Q3: кількість і середній час швидких рецептів за категоріями.
SELECT c.category_id, left(c.name, 25) AS category, count(*) AS recipes,
       round(avg(r.prep_minutes), 2) AS avg_minutes
FROM public.recipes AS r
JOIN public.categories AS c USING (category_id)
WHERE r.prep_minutes BETWEEN 5 AND 8
GROUP BY c.category_id, c.name
ORDER BY recipes DESC, c.category_id;

-- Q4: перевірка без прискорення: префікс охоплює майже весь тестовий набір.
SELECT is_published, count(*) AS recipes
FROM public.recipes
WHERE title LIKE 'Тестовий рецепт %'
GROUP BY is_published
ORDER BY is_published;

-- Q5: порівняння часу та категорій трьох рецептів за точними назвами.
SELECT r.recipe_id, r.title, r.prep_minutes, left(c.name, 25) AS category
FROM public.recipes AS r
JOIN public.categories AS c USING (category_id)
WHERE r.title IN ('Тестовий рецепт 10', 'Тестовий рецепт 1000', 'Тестовий рецепт 99999')
ORDER BY r.prep_minutes, r.recipe_id;

-- 3. Додати індекси й повторити Q1–Q5 з тими самими параметрами.
CREATE INDEX lab2_recipes_prep_id_btree
    ON public.recipes USING btree (prep_minutes, recipe_id);

CREATE INDEX lab2_recipes_title_hash
    ON public.recipes USING hash (title);
