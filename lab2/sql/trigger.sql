BEGIN;

CREATE TABLE IF NOT EXISTS public.lab2_publication_log (
    log_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    recipe_id integer NOT NULL,
    event_type text NOT NULL,
    title text NOT NULL,
    old_published boolean,
    new_published boolean NOT NULL,
    ingredient_count integer,
    ingredient_names text[],
    review_status text NOT NULL,
    logged_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE OR REPLACE FUNCTION public.lab2_log_publication()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    previous_status boolean;
    ingredient_total integer := 0;
    names text[] := ARRAY[]::text[];
    status text;
    composition CURSOR (target_id integer) FOR
        SELECT i.name
        FROM public.recipe_ingredients AS ri
        JOIN public.ingredients AS i USING (ingredient_id)
        WHERE ri.recipe_id = target_id
        ORDER BY ri.ingredient_id;
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF NOT NEW.is_published THEN
            RETURN NULL;
        END IF;
    ELSIF TG_OP = 'UPDATE' THEN
        previous_status := OLD.is_published;
        IF NEW.is_published IS NOT DISTINCT FROM previous_status THEN
            RETURN NULL;
        END IF;
    END IF;

    IF NEW.is_published THEN
        BEGIN
            FOR ingredient IN composition(NEW.recipe_id) LOOP
                ingredient_total := ingredient_total + 1;
                names := array_append(names, ingredient.name);
            END LOOP;
            IF ingredient_total = 0 THEN
                RAISE no_data_found USING MESSAGE = 'Опублікований рецепт не має складу';
            END IF;
            status := 'ready';
        EXCEPTION
            WHEN no_data_found THEN
                -- Publication is allowed in the RGR. Log the missing composition for review.
                status := 'needs_ingredients';
                RAISE NOTICE 'Рецепт ID %: склад відсутній; позначено для перевірки', NEW.recipe_id;
        END;
    ELSE
        status := 'unpublished';
        ingredient_total := NULL;
        names := NULL;
    END IF;

    INSERT INTO public.lab2_publication_log
        (recipe_id, event_type, title, old_published, new_published,
         ingredient_count, ingredient_names, review_status)
    VALUES
        (NEW.recipe_id, TG_OP, NEW.title, previous_status, NEW.is_published,
         ingredient_total, names, status);
    RETURN NULL;
END;
$$;

DROP TRIGGER IF EXISTS lab2_recipe_publication ON public.recipes;
CREATE TRIGGER lab2_recipe_publication
AFTER INSERT OR UPDATE ON public.recipes
FOR EACH ROW
EXECUTE FUNCTION public.lab2_log_publication();

COMMIT;
