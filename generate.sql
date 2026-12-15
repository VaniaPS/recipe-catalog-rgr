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
