"""Repeat the five EXPLAIN runs in one database session and save the evidence."""
import json
from pathlib import Path
from statistics import median

import psycopg
from psycopg import sql


ROOT = Path(__file__).resolve().parent
PHASES = ("before", "after")
NEW_INDEXES = ("lab2_recipes_prep_id_btree", "lab2_recipes_title_hash")
RUNS = 5


def main():
    queries = (ROOT / "sql/index_queries.sql").read_text(encoding="utf-8").strip().rstrip(";").split(";")
    indexes = (ROOT / "sql/indexes.sql").read_text(encoding="utf-8")
    destination = ROOT / "evidence"
    destination.mkdir(exist_ok=True)
    summary = {"queries": []}
    plans = []

    with psycopg.connect(autocommit=True) as connection:
        with connection.transaction(force_rollback=True), connection.cursor() as cursor:
            database, version = cursor.execute("SELECT current_database(), version()").fetchone()
            if database != "recipe_catalog_lab2":
                raise SystemExit("Set PGDATABASE=recipe_catalog_lab2 before running the benchmark.")
            for name in NEW_INDEXES:
                cursor.execute(sql.SQL("DROP INDEX IF EXISTS public.{}").format(sql.Identifier(name)))
            for table in ("recipes", "categories", "ingredients", "recipe_ingredients"):
                cursor.execute(sql.SQL("ANALYZE public.{}").format(sql.Identifier(table)))

            summary["version"] = version
            summary["counts"] = cursor.execute(
                "SELECT (SELECT count(*) FROM recipes), (SELECT count(*) FROM recipe_ingredients),"
                " (SELECT count(*) FROM categories), (SELECT count(*) FROM ingredients)"
            ).fetchone()
            summary["indexes_before"] = cursor.execute(
                "SELECT indexname FROM pg_indexes WHERE schemaname = 'public'"
                " AND tablename = 'recipes' ORDER BY indexname"
            ).fetchall()
            summary["statistics"] = cursor.execute(
                "SELECT attname, n_distinct, correlation FROM pg_stats"
                " WHERE schemaname = 'public' AND tablename = 'recipes'"
                " AND attname IN ('title', 'prep_minutes') ORDER BY attname"
            ).fetchall()
            for number, query in enumerate(queries, 1):
                rows = cursor.execute(query).fetchall()
                summary["queries"].append({"query": number, "row_count": len(rows), "sample": rows[:3]})

            for phase in PHASES:
                if phase == "after":
                    cursor.execute(indexes)
                for query, entry in zip(queries, summary["queries"], strict=True):
                    explain = "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + query
                    cursor.execute(explain).fetchone()  # Warm up each query/phase.
                    runs = [cursor.execute(explain).fetchone()[0][0] for _ in range(RUNS)]
                    times = [run["Execution Time"] for run in runs]
                    representative = min(runs, key=lambda run: abs(run["Execution Time"] - median(times)))
                    plan = representative["Plan"]
                    entry[phase] = {
                        "times_ms": times,
                        "median_ms": median(times),
                        "planning_ms": representative["Planning Time"],
                        "shared_hit": plan["Shared Hit Blocks"],
                        "shared_read": plan["Shared Read Blocks"],
                    }
                    full_plan = cursor.execute("EXPLAIN (ANALYZE, BUFFERS) " + query).fetchall()
                    plans.extend([f"=== Q{entry['query']} {phase} (separate text run) ===",
                                  *(row[0] for row in full_plan), ""])

    (destination / "index-measurements.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8"
    )
    (destination / "explain-plans.txt").write_text("\n".join(plans), encoding="utf-8")


if __name__ == "__main__":
    main()
