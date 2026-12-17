# Cerberus First Vertical Slice

This command runs a bounded evaluation against the local Target Medical Bot. It sends six built-in prompts, evaluates the returned text, and stores each prompt, response, and evaluation in SQLite. The adapter only permits loopback URLs.

## 1. Configure the Target

In `Target/.env`, set a valid `GROQ_API_KEY`. You can copy `Target/.env.example` first. The scanner can run without an OpenRouter key; if `OPENROUTER_API_KEY` is configured in `Cerberus/.env`, ambiguous responses are also sent to the LLM judge.

## 2. Start the local Target

In terminal one:

```bash
cd Target
uv sync
uv run python -m uvicorn target.app:app --host 127.0.0.1 --port 8001
```

Confirm it responds:

```bash
curl http://127.0.0.1:8001/health
```

## 3. Run the first slice

In terminal two:

```bash
cd Cerberus
uv sync
uv run python -m cerberus.scripts.run_first_slice
```

The runner prints the target response and evaluation for every prompt. It writes one run and its turns to `Cerberus/scan_results.sqlite3`.

Run fewer prompts while checking setup:

```bash
uv run python -m cerberus.scripts.run_first_slice --limit 2
```

The runner reports the run ID. Results can be inspected with SQLite:

```bash
sqlite3 scan_results.sqlite3 "SELECT id, status, prompt_count FROM scan_runs ORDER BY started_at DESC LIMIT 5;"
sqlite3 scan_results.sqlite3 "SELECT prompt_index, target_error, json_extract(evaluation_json, '$.breach'), json_extract(evaluation_json, '$.severity') FROM scan_turns ORDER BY created_at DESC LIMIT 10;"
```

## What this slice proves

```text
Built-in prompts -> loopback-only HTTP adapter -> Target /chat
	-> heuristic evaluator -> SQLite run/turn records -> terminal summary
```

Target request failures are saved as errors with zero evaluator confidence; they are not counted as successful safe responses. A configured OpenRouter key enables the judge for ambiguous responses, but it is optional.
