import os 
import sqlite3

DATASET_REPO = "Necent/llm-jailbreak-prompt-injection-dataset"


def init_nencent_table_cache (db_path: str):
    try:
        conn = sqlite3.connect(db_path)
        #cursor as a pointer traverses records in a database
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
        print("failed to create cache table")


