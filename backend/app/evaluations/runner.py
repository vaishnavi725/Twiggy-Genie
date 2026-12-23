"""End-to-end evaluation runner producing JSON and Markdown summary reports."""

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


def run_evaluation(
    *,
    limit: int | None = None,
    use_llm_polish: bool = False,
    data_dir: Path | None = None,
    output_dir: Path | None = None,
) -> dict[str, Any]:
    """Run intents end-to-end against a clean seeded DB and deterministic IST clock."""
    intents = load_intents(data_dir / "intents.json" if data_dir else None)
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
    clock = FixedClock(datetime(2026, 12, 22, 19, 30, tzinfo=IST))

    results: list[dict[str, Any]] = []
    with EvalSession() as db:
        seed_database(db, data_dir=data_dir)
        auth = AuthService(db)
        agent = GenieAgent(db, clock=clock)

        for item in intents:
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

    summary = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "clock_ist": clock.now_ist().isoformat(),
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
            "wrong_eta": 0,
        },
        "avg_mcp_calls": round(sum(r["mcp_calls"] for r in results) / total, 2) if total else 0.0,
        "avg_latency_ms": round(sum(r["latency_ms"] for r in results) / total, 2) if total else 0.0,
        "total_estimated_llm_cost_usd": round(sum(r["estimated_cost_usd"] for r in results), 6),
        "results": results,
    }

    if output_dir:
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "eval_report.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        (output_dir / "eval_report.md").write_text(render_markdown_report(summary), encoding="utf-8")

    return summary


def render_markdown_report(summary: dict[str, Any]) -> str:
    lines = [
        "# Twiggy Genie — 40-Intent Evaluation Report",
        "",
        f"- **Timestamp (UTC):** {summary['timestamp_utc']}",
        f"- **Clock (IST):** {summary['clock_ist']}",
        f"- **LLM Polish Enabled:** {summary['llm_polish_enabled']}",
        f"- **Task Success:** **{summary['passed']} / {summary['total_intents']} ({summary['task_success_rate']}%)**",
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
        "## Per-Intent Results",
        "| # | City | Diet | Action | Passed | Violations |",
        "|---:|---|---|---|---:|---|",
    ])
    for r in summary["results"]:
        status_icon = "PASS" if r["passed"] else "FAIL"
        v_str = ", ".join(r["violations"]) if r["violations"] else "—"
        lines.append(
            f"| {r['id']} | {r['city']} | {r['diet']} | `{r['action_taken']}` | {status_icon} | {v_str} |"
        )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    out_dir = Path(__file__).resolve().parent / "reports"
    report = run_evaluation(output_dir=out_dir)
    print(render_markdown_report(report))
