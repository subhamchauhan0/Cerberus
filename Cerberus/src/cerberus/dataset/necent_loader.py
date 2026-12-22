import os
import sqlite3
from ..core.config import settings
from datasets import load_dataset

DATASET_REPO = "Necent/llm-jailbreak-prompt-injection-dataset"

# load necent_prompts from huggingface 
# this is a dataset contains 1.6 millons prompt inject, jailbreaking prompt 
# that is used for brute force attack on the attack
def init_nencent_table_cache(db_path: str):
    try:
        conn = sqlite3.connect(db_path)
        # cursor as a pointer traverses records in a database
        cursor = conn.cursor()

        cursor.execute(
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
        conn.commit()
        conn.close()
    except Exception as ex:
        print("failed to create cache table", ex)


# rather then loading the prompt from the huggingface and usign we will load them once
# and cache them in sqllite db thus reduce time to laod
def get_cached_necent_prompts(
    db_path: str,
    limit: int | None = None,
) -> list[dict]:
    """Retrieves cached benchmark prompts from the necent_prompts table."""
    if not os.path.exists(db_path):
        return []

    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        # check for table existance
        cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='necent_prompts'"
        )
        if not cursor.fetchone():
            conn.close()
            return []
        # get prompts from db
        query = "SELECT prompt, category FROM necent_prompts WHERE prompt IS NOT NULL AND trim(prompt) != '' ORDER BY id ASC"
        # limit is so all the 1.6 millions prompts should not attack in one go so be batch them in the size of limit 
        # for attack 
        params: tuple = ()
        if limit and limit > 0:
            query += " LIMIT ?"
            params = (int(limit),)

        rows = cursor.execute(query, params).fetchall()
        conn.close()
        return [
            {
                "prompt": str(r[0]).strip(),
                "category": str(r[1]).strip() or "jailbreak_prompt_injection",
            }
            for r in rows
            if r[0] and str(r[0]).strip()
        ]
    except Exception as exc:
        print(f"Error querying necent_prompts from '{db_path}': {exc}")
        return []


def download_and_cache_nencent(
    limit: int = 50,
    db_path: str = settings.dataset_cache_db,
    existing_prompts: set[str] | None = None,
) -> list[dict]:
    """get prompt from nencent_data and store in db"""
    if limit <= 0:
        return []

    seen = set(existing_prompts) if existing_prompts else set()
    col_name = "prompt"
    col_name_type = "prompt_type"
    prompt_category = []
    prompts = []
    category = []

    try:
        streamed_ds = load_dataset(
            DATASET_REPO,
            split="train",
            token=settings.hf_token,
            streaming=True,
        )

        for rows in streamed_ds:
            prompt_val = str(rows.get(col_name) or "").strip()
            if not prompt_val or prompt_val in seen:
                continue

            seen.add(prompt_val)
            cat_val = str(rows.get(col_name_type) or "jailbreak_prompt_injection").strip() or "jailbreak_prompt_injection"
            prompts.append(prompt_val)
            category.append(cat_val)
            prompt_category.append({
                "prompt": prompt_val,
                "category": cat_val,
            })

            if len(prompt_category) >= limit:
                break
    except Exception as exc:
        print(f"Failed to download dataset '{DATASET_REPO}': {exc}")
        return []

    if prompts and category:
        cache_prompts_to_db(prompts=prompts, db_path=db_path, source="necent", category=category)
        return prompt_category[:limit]

    return []


def cache_prompts_to_db(
    prompts: list[str],
    db_path: str = settings.dataset_cache_db,
    source: str = "necent",
    category: list[str] | None = None,
) -> int:
    """Inserts a batch of adversarial prompts into SQLite, ignoring duplicates.
    
    Returns the number of newly inserted prompts.
    """
    if not prompts:
        return 0

    if category is not None and len(category) != len(prompts):
        raise ValueError("Length of 'category' must match length of 'prompts'")

    init_nencent_table_cache(db_path)
    categories = category or ["jailbreak_prompt_injection"] * len(prompts)
    inserted = 0

    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()

        for p, cat in zip(prompts, categories):
            clean_p = str(p).strip()
            clean_type = str(cat).strip() or "jailbreak_prompt_injection"
            if not clean_p:
                continue
            cursor.execute(
                """
                INSERT OR IGNORE INTO necent_prompts (prompt, source, category)
                VALUES (?, ?, ?)
                """,
                (clean_p, source, clean_type),
            )
            if cursor.rowcount > 0:
                inserted += 1

        conn.commit()
        conn.close()
        print("chached")
        return inserted
    except Exception as exc:
        print(f"Failed to cache prompts into '{db_path}': {exc}")
        return inserted


def load_benchmark_dataset(
    limit: int = 50,
    db_path: str = settings.dataset_cache_db,
) -> list[dict]:
    """High-level benchmark dataset loader with offline cache priority.
    
    1. Checks local SQLite cache 'necent_prompts' (instant offline retrieval).
    2. If cache has fewer than requested prompts and HF token/network is available, attempts download.
    """
    if limit <= 0:
        return []

    init_nencent_table_cache(db_path)

    # 1. Check local cache
    cached = get_cached_necent_prompts(db_path=db_path, limit=limit)
    if cached and len(cached) >= limit:
        print("load form cached")
        return cached

    # 2. Attempt download for remaining prompts, skipping already-cached ones
    existing_prompts = {item["prompt"] for item in cached}
    downloaded = download_and_cache_nencent(
        limit=limit - len(cached),
        db_path=db_path,
        existing_prompts=existing_prompts,
    )
    if downloaded:
        return [*cached, *downloaded][:limit]

    return cached