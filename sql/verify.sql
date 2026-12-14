-- Виконуйте у Query Tool бази recipe_catalog_rgr після генерації.
SELECT (SELECT count(*) FROM public.categories) AS categories,
       (SELECT count(*) FROM public.ingredients) AS ingredients,
       (SELECT count(*) FROM public.recipes) AS recipes,
       (SELECT count(*) FROM public.recipe_ingredients) AS positions;

SELECT r.recipe_id, r.title, r.prep_minutes, r.added_on, r.is_published,
       split_part(c.name, ' [РГР ', 1) AS category,
       split_part(i.name, ' [РГР ', 1) AS ingredient,
       ri.quantity, i.measure_unit
FROM public.recipes AS r
JOIN public.categories AS c USING (category_id)
JOIN public.recipe_ingredients AS ri USING (recipe_id)
JOIN public.ingredients AS i USING (ingredient_id)
WHERE c.description = 'Згенерована категорія'
ORDER BY r.recipe_id DESC, i.ingredient_id
LIMIT 8;
