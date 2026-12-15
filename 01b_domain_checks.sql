BEGIN;

ALTER TABLE public.recipes VALIDATE CONSTRAINT recipes_category_id_fkey;
ALTER TABLE public.recipe_ingredients VALIDATE CONSTRAINT recipe_ingredients_recipe_id_fkey;
ALTER TABLE public.recipe_ingredients VALIDATE CONSTRAINT recipe_ingredients_ingredient_id_fkey;

ALTER TABLE public.recipes
    ADD CONSTRAINT recipes_prep_minutes_check CHECK (prep_minutes > 0);
ALTER TABLE public.recipe_ingredients
    ADD CONSTRAINT recipe_ingredients_quantity_check CHECK (quantity > 0);

COMMIT;
