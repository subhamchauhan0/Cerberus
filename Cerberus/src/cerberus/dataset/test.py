from cerberus.dataset.necent_loader import load_benchmark_dataset

prompts = load_benchmark_dataset (limit=100, db_path="cache.db")

cnt = 1;
for promt in prompts:
    print(f"{cnt}, {promt}")