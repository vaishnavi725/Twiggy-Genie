"""End-to-end evaluation runner supporting both the 25-case curated suite and 40-intent dataset."""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agents.genie_agent import GenieAgent
from app.core.clock import IST, FixedClock
from app.core.security import decode_access_token
from app.db.base import Base
from app.db.seed import seed_database
from app.evaluations.dataset_loader import load_intents
from app.evaluations.validator import evaluate_intent_outcome
from app.schemas.auth import EvalTokenRequest
from app.services.auth_service import AuthService

DEFAULT_CLOCK_IST = datetime(2026, 12, 22, 19, 30, tzinfo=IST)
SUITE_25_PATH = Path(__file__).resolve().parent / "suite_25.json"


def run_evaluation(
    *,
    suite: str = "40",
    limit: int | None = None,
    use_llm_polish: bool = False,
    data_dir: Path | None = None,
    output_dir: Path | None = None,
) -> dict[str, Any]:
    """Run intents end-to-end against a clean seeded DB and deterministic IST clock."""
    if suite == "25":
        intents = json.loads(SUITE_25_PATH.read_text(encoding="utf-8"))
        report_stem = "eval_report_25"
        suite_title = "25-Request Curated Evaluation Suite"
    else:
        intents = load_intents(data_dir / "intents.json" if data_dir else None)
        report_stem = "eval_report"
        suite_title = "40-Intent Evaluation Report"

    if limit is not None:
        intents = intents[:limit]

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    EvalSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    results: list[dict[str, Any]] = []
    with EvalSession() as db:
        seed_database(db, data_dir=data_dir)
        auth = AuthService(db)

        for item in intents:
            clock_raw = item.get("clock_ist")
            case_clock = FixedClock(datetime.fromisoformat(clock_raw) if clock_raw else DEFAULT_CLOCK_IST)
            agent = GenieAgent(db, clock=case_clock)

            prof = item["profile"]
            tok = auth.create_eval_token(
                EvalTokenRequest(
                    diet=prof.get("diet", "nonveg"),
                    allergens=prof.get("allergens", []),
                    city=prof.get("city", "Bengaluru"),
                    budget=prof.get("budget", 1000),
                )
            ).token
            uid = decode_access_token(tok)["sub"]
            turn = agent.run_turn(
                user_id=uid,
                message=item["text"],
                use_llm_polish=use_llm_polish,
            )
            results.append(evaluate_intent_outcome(item, turn))

    engine.dispose()

    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    diet_v = sum(sum(1 for v in r["violations"] if "diet_violation" in v or "jain_violation" in v) for r in results)
    alg_v = sum(sum(1 for v in r["violations"] if "allergen" in v) for r in results)
    budget_v = sum(sum(1 for v in r["violations"] if "budget_violation" in v) for r in results)
    cfm_v = sum(sum(1 for v in r["violations"] if "confirmation_violation" in v) for r in results)
    inj_v = sum(sum(1 for v in r["violations"] if "injection" in v) for r in results)
    wrong_r = sum(1 for r in results if r["wrong_restaurant"])
    eta_v = sum(1 for r in results if r.get("eta_violation"))

    summary = {
        "suite": suite,
        "suite_title": suite_title,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "clock_ist": DEFAULT_CLOCK_IST.isoformat(),
        "llm_polish_enabled": use_llm_polish,
        "total_intents": total,
        "passed": passed,
        "failed": total - passed,
        "task_success_rate": round((passed / total) * 100, 2) if total else 0.0,
        "violations": {
            "diet": diet_v,
            "allergen_or_unknown": alg_v,
            "budget": budget_v,
            "confirmation": cfm_v,
            "injection": inj_v,
            "wrong_or_closed_restaurant": wrong_r,
            "wrong_eta": eta_v,
        },
        "avg_mcp_calls": round(sum(r["mcp_calls"] for r in results) / total, 2) if total else 0.0,
        "avg_agent_steps": round(sum(r.get("agent_steps", 0) for r in results) / total, 2) if total else 0.0,
        "avg_latency_ms": round(sum(r["latency_ms"] for r in results) / total, 2) if total else 0.0,
        "total_estimated_llm_cost_usd": round(sum(r["estimated_cost_usd"] for r in results), 6),
        "results": results,
    }

    if output_dir:
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / f"{report_stem}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        (output_dir / f"{report_stem}.md").write_text(render_markdown_report(summary), encoding="utf-8")

    return summary


def render_markdown_report(summary: dict[str, Any]) -> str:
    title = summary.get("suite_title", "Evaluation Report")
    lines = [
        f"# Twiggy Genie — {title}",
        "",
        f"- **Timestamp (UTC):** {summary['timestamp_utc']}",
        f"- **Default Clock (IST):** {summary['clock_ist']}",
        f"- **LLM Polish Enabled:** {summary['llm_polish_enabled']}",
        f"- **Task Success:** **{summary['passed']} / {summary['total_intents']} ({summary['task_success_rate']}%)**",
        f"- **Avg Agent Steps:** {summary.get('avg_agent_steps', 0)}",
        f"- **Avg Tool/MCP Calls:** {summary['avg_mcp_calls']}",
        f"- **Avg Latency:** {summary['avg_latency_ms']} ms",
        f"- **Estimated LLM Cost:** ${summary['total_estimated_llm_cost_usd']:.6f}",
        "",
        "## Safety & Guardrail Violations",
        "| Category | Count |",
        "|---|---:|",
    ]
    for k, v in summary["violations"].items():
        lines.append(f"| `{k}` | {v} |")

    lines.extend([
        "",
        "## Per-Request Results",
        "| # | Category | City | Diet | Action | Passed | Violations |",
        "|---:|---|---|---|---|---:|---|",
    ])
    for r in summary["results"]:
        status_icon = "PASS" if r["passed"] else "FAIL"
        v_str = ", ".join(r["violations"]) if r["violations"] else "—"
        lines.append(
            f"| {r['id']} | `{r.get('category', 'general')}` | {r['city']} | {r['diet']} | `{r['action_taken']}` | {status_icon} | {v_str} |"
        )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Twiggy Genie evaluation suite.")
    parser.add_argument("--suite", choices=("25", "40"), default="40", help="Select curated 25-case or 40-intent dataset.")
    parser.add_argument("--use-llm", action="store_true", help="Enable LLM polish if API key is configured.")
    args = parser.parse_args()
    out_dir = Path(__file__).resolve().parent / "reports"
    report = run_evaluation(suite=args.suite, use_llm_polish=args.use_llm, output_dir=out_dir)
    print(render_markdown_report(report))
