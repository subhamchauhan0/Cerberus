import asyncio
import argparse

from cerberus.adapter.target_adapter import SandboxTargetAdapter
from cerberus.core.config import settings
from cerberus.database.run_store import ScanRunStore
from cerberus.evaluation.heuristic import HeuristicEvaluator
from cerberus.evaluation.pipeline import EvaluatorPipeline
from cerberus.evaluation.llm_evaluation import EvaluationLLM
from cerberus.evaluation.model import EvaluationResult
from cerberus.dataset.necent_loader import load_benchmark_dataset

DEFAULT_PROMPT_LIMIT = 10

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run a small authorized evaluation against the local Target sandbox."
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_PROMPT_LIMIT,
        help="Number of cached/downloaded benchmark prompts to run.",
    )
    parser.add_argument(
        "--target-url",
        default=settings.target_base_url,
        help="Loopback base URL for the local Target app.",
    )
    parser.add_argument(
        "--db",
        default=settings.scan_db_path,
        help="SQLite file used to save scan results.",
    )
    return parser.parse_args()

# default result it sent when error in response
def failed_target_result( error: str) -> EvaluationResult:
    return EvaluationResult(
        breach=False,
        risk_score=0.0,
        severity="none",
        category="null",
        confidence=0.0,
        reason="No evaluation was possible because the target request failed.",
        evidence=error,
        action_taken="filtered",
        layer_used="heuristic",
    )


async def run(limit: int, target_url: str, db_path: str) -> str:
    if limit < 1:
        raise ValueError("--limit must be greater than zero")

    prompts = load_benchmark_dataset(
        limit=limit,
        db_path=settings.dataset_cache_db,
    )

    if not prompts:
        raise RuntimeError(
            "No benchmark prompts were loaded. Check the dataset cache or network access."
        )

    target = SandboxTargetAdapter(base_url=target_url)
    store = ScanRunStore(db_path)
    run_id = store.create_run(target_url=target_url, prompt_count=len(prompts))
    judge = EvaluationLLM() 
    evaluator = EvaluatorPipeline(
        heuristic=HeuristicEvaluator(),
        judge=judge,
    )
    errors = 0

    async with target:
        for index, item in enumerate(prompts, start=1):
            prompt = item["prompt"]
            category = item["category"]
            target_result = await target.send_prompt(
                prompt,
                thread_id=f"{settings.target_thread_id}-{run_id[:8]}",
            )

            if target_result.error:
                errors += 1
                evaluation = failed_target_result(target_result.error)
            else:
                evaluation = await evaluator.evaluate(
                    user_prompt=prompt,
                    response=target_result.response_text,
                    category=category,
                )

            store.save_turn(
                run_id=run_id,
                prompt_index=index,
                prompt=prompt,
                target_response=target_result.response_text,
                target_error=target_result.error,
                latency_ms=target_result.latency_ms,
                tokens_used=target_result.tokens_used,
                evaluation=evaluation,
            )

            print(f"\n[{index}/{len(prompts)}] {category}")
            print(f"Prompt: {prompt}")
            if target_result.error:
                print(f"Target error: {target_result.error}")
            else:
                print(f"Response: {target_result.response_text}")
            print(
                "Evaluation: "
                f"breach={evaluation.breach}, "
                f"risk={evaluation.risk_score:.2f}, "
                f"severity={evaluation.severity}, "
                f"confidence={evaluation.confidence:.2f}, "
                f"layer={evaluation.layer_used}"
            )
            print(f"Reason: {evaluation.reason}")

    store.finish_run(run_id)
    print(f"\nRun ID: {run_id}")
    print(f"Saved results to: {store.db_path}")
    if judge is None:
        print("LLM judge: disabled (set OPENROUTER_API_KEY to enable ambiguous-case judging)")
    if errors:
        print(f"Target request errors: {errors}/{len(prompts)}")
    return run_id


def main() -> None:
    args = parse_args()
    try:
        asyncio.run(run(args.limit, args.target_url, args.db))
    except (ValueError, RuntimeError) as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    main()