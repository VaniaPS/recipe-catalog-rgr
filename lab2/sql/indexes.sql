CREATE INDEX lab2_recipes_prep_id_btree
    ON public.recipes USING btree (prep_minutes, recipe_id);

CREATE INDEX lab2_recipes_title_hash
    ON public.recipes USING hash (title);
