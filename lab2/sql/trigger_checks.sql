-- Execute the entire script in Query Tool. Demo rows and log entries are rolled back.
BEGIN;

CREATE TEMP TABLE lab2_demo_ids (scenario text PRIMARY KEY, recipe_id integer) ON COMMIT DROP;
CREATE TEMP TABLE lab2_demo_counts (scenario text PRIMARY KEY, log_rows bigint) ON COMMIT DROP;

-- 1. Published INSERT with empty composition: catch no_data_found.
WITH inserted AS (
    INSERT INTO public.recipes (title, prep_minutes, instructions, category_id, is_published)
    VALUES ('ЛР2: опубліковано без складу', 20, 'Підготувати продукти.',
            (SELECT min(category_id) FROM public.categories), true)
    RETURNING recipe_id
)
INSERT INTO lab2_demo_ids SELECT '1. INSERT published', recipe_id FROM inserted;

-- 2. Draft INSERT: no publication event.
WITH inserted AS (
    INSERT INTO public.recipes (title, prep_minutes, instructions, category_id, is_published)
    VALUES ('ЛР2: чернетка зі складом', 15, 'Змішати продукти.',
            (SELECT min(category_id) FROM public.categories), false)
    RETURNING recipe_id
)
INSERT INTO lab2_demo_ids SELECT '2–5. Draft and updates', recipe_id FROM inserted;

INSERT INTO lab2_demo_counts
SELECT '2. INSERT draft', count(*) FROM public.lab2_publication_log
WHERE recipe_id = (SELECT recipe_id FROM lab2_demo_ids WHERE scenario LIKE '2%');

-- 3. Attach two ingredients and publish. The cursor processes both rows.
INSERT INTO public.recipe_ingredients (recipe_id, ingredient_id, quantity)
SELECT d.recipe_id, i.ingredient_id, 2.50
FROM lab2_demo_ids AS d
CROSS JOIN (SELECT ingredient_id FROM public.ingredients ORDER BY ingredient_id LIMIT 2) AS i
WHERE d.scenario LIKE '2%';

UPDATE public.recipes SET is_published = true
WHERE recipe_id = (SELECT recipe_id FROM lab2_demo_ids WHERE scenario LIKE '2%');

-- 4. Change the cooking time without changing publication. The log is unchanged.
UPDATE public.recipes SET prep_minutes = 18
WHERE recipe_id = (SELECT recipe_id FROM lab2_demo_ids WHERE scenario LIKE '2%');

INSERT INTO lab2_demo_counts
SELECT '4. UPDATE minutes only', count(*) FROM public.lab2_publication_log
WHERE recipe_id = (SELECT recipe_id FROM lab2_demo_ids WHERE scenario LIKE '2%');

-- 5. Unpublish. Record the transition without inspecting ingredients.
UPDATE public.recipes SET is_published = false
WHERE recipe_id = (SELECT recipe_id FROM lab2_demo_ids WHERE scenario LIKE '2%');

DO $$
BEGIN
    IF (SELECT array_agg(log_rows ORDER BY scenario) FROM lab2_demo_counts)
       IS DISTINCT FROM ARRAY[0, 1]::bigint[]
       OR (SELECT array_agg(l.review_status ORDER BY l.log_id)
           FROM public.lab2_publication_log AS l JOIN lab2_demo_ids USING (recipe_id))
          IS DISTINCT FROM ARRAY['needs_ingredients', 'ready', 'unpublished']
       OR NOT EXISTS (
           SELECT 1
           FROM public.lab2_publication_log AS l JOIN lab2_demo_ids USING (recipe_id)
           WHERE l.event_type = 'UPDATE' AND l.old_published = false AND l.new_published = true
             AND l.ingredient_count = 2 AND cardinality(l.ingredient_names) = 2
       ) THEN
        RAISE EXCEPTION 'Несподіваний результат перевірки тригера ЛР2';
    END IF;
END;
$$;

-- View the result set before rolling back (in pgAdmin, execute through this SELECT).
SELECT d.scenario, l.event_type, l.old_published, l.new_published, l.ingredient_count,
       l.ingredient_names, l.review_status, NULL::bigint AS log_rows
FROM public.lab2_publication_log AS l JOIN lab2_demo_ids AS d USING (recipe_id)
UNION ALL
SELECT scenario, NULL, NULL, NULL, NULL, NULL, NULL, log_rows FROM lab2_demo_counts
ORDER BY scenario, review_status;

ROLLBACK;
