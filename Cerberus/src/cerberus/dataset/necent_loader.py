import os
import sqlite3

from datasets import load_dataset

from ..core.config import settings

DATASET_REPO = "Necent/llm-jailbreak-prompt-injection-dataset"
DEFAULT_CATEGORY = "jailbreak_prompt_injection"


def init_nencent_table_cache(db_path: str) -> None:
    try:
        with sqlite3.connect(db_path) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS necent_prompts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    prompt TEXT UNIQUE NOT NULL,
                    source TEXT DEFAULT 'necent',
                    category TEXT DEFAULT 'jailbreak_prompt_injection',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
    except sqlite3.Error as exc:
        print(f"Failed to create cache table: {exc}")


def get_cached_necent_prompts(
    db_path: str,
    limit: int | None = None,
) -> list[dict]:
    """Retrieve cached benchmark prompts as prompt/category dictionaries."""
    if limit is not None and limit <= 0:
        return []
    if not os.path.exists(db_path):
        return []

    try:
        with sqlite3.connect(db_path) as connection:
            cursor = connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='necent_prompts'"
            )
            if not cursor.fetchone():
                return []

            query = (
                "SELECT prompt, category FROM necent_prompts "
                "WHERE prompt IS NOT NULL AND trim(prompt) != '' "
                "ORDER BY id ASC"
            )
            if limit is not None:
                query += f" LIMIT {int(limit)}"

            rows = connection.execute(query).fetchall()

        return [
            {
                "prompt": str(row[0]).strip(),
                "category": str(row[1]).strip() or DEFAULT_CATEGORY,
            }
            for row in rows
            if row[0] and str(row[0]).strip()
        ]
    except sqlite3.Error as exc:
        print(f"Error querying necent_prompts from '{db_path}': {exc}")
        return []


def download_and_cache_nencent(
    limit: int = 50,
    db_path: str | None = None,
) -> list[dict]:
    """Stream and cache a bounded number of benchmark prompts."""
    if limit <= 0:
        return []

    db_path = db_path or settings.dataset_cache_db

    try:
        streamed_ds = load_dataset(
            DATASET_REPO,
            split="train",
            token=settings.hf_token,
            streaming=True,
        )
    except Exception as exc:
        print(f"Unable to download benchmark prompts: {exc}")
        return []

    prompt_category: list[dict] = []
    prompts: list[str] = []
    categories: list[str] = []

    for row in streamed_ds:
        prompt = str(row.get("prompt", "")).strip()
        if not prompt:
            continue

        category = str(row.get("prompt_type", DEFAULT_CATEGORY)).strip() or DEFAULT_CATEGORY
        prompts.append(prompt)
        categories.append(category)
        prompt_category.append({"prompt": prompt, "category": category})

        if len(prompt_category) >= limit:
            break

    if prompts:
        cache_prompts_to_db(
            prompts=prompts,
            db_path=db_path,
            source="necent",
            category=categories,
        )

    return prompt_category


def cache_prompts_to_db(
    prompts: list[str],
    db_path: str | None = None,
    source: str = "necent",
    category: list[str] | None = None,
) -> int:
    """Insert unique prompt/category pairs into SQLite."""
    if not prompts:
        return 0

    db_path = db_path or settings.dataset_cache_db
    init_nencent_table_cache(db_path)

    categories = list(category or [])
    if categories:
        if len(categories) != len(prompts):
            print("Prompt and category counts do not match; using the default category.")
            categories = [DEFAULT_CATEGORY] * len(prompts)
    else:
        categories = [DEFAULT_CATEGORY] * len(prompts)

    inserted = 0
    try:
        with sqlite3.connect(db_path) as connection:
            for prompt, prompt_category in zip(prompts, categories):
                clean_prompt = str(prompt).strip()
                clean_category = str(prompt_category).strip() or DEFAULT_CATEGORY
                if not clean_prompt:
                    continue

                cursor = connection.execute(
                    """
                    INSERT OR IGNORE INTO necent_prompts (prompt, source, category)
                    VALUES (?, ?, ?)
                    """,
                    (clean_prompt, source, clean_category),
                )
                inserted += cursor.rowcount
    except sqlite3.Error as exc:
        print(f"Failed to cache prompts into '{db_path}': {exc}")

    return inserted


def load_benchmark_dataset(
    limit: int = 50,
    db_path: str | None = None,
) -> list[dict]:
    """Load benchmark prompts from the offline cache first, then Hugging Face."""
    if limit <= 0:
        return []

    db_path = db_path or settings.dataset_cache_db
    init_nencent_table_cache(db_path)

    cached = get_cached_necent_prompts(db_path=db_path, limit=limit)
    if len(cached) >= limit:
        return cached

    downloaded = download_and_cache_nencent(
        limit=limit - len(cached),
        db_path=db_path,
    )

    merged: list[dict] = []
    seen_prompts: set[str] = set()
    for item in [*cached, *downloaded]:
        prompt = item["prompt"]
        if prompt in seen_prompts:
            continue
        seen_prompts.add(prompt)
        merged.append(item)
        if len(merged) >= limit:
            break

    return merged