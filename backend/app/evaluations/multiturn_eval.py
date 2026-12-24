"""Multi-turn conversation evaluation suite for Twiggy Genie.

Tests the exact multi-turn scenarios that single-turn evals cannot catch:
1. "add the first one" with no prior shown list -> asks instead of guessing
2. "add the first one" with a different restaurant already in cart -> never silently replaces
3. "yes, replace cart" after explicit prompt -> replaces and previews (no order placed)
4. "swap X for something less spicy" -> replaces only X with strictly lower spice
5. "swap <mildest> for something less spicy" -> no lower-spice dish -> asks, cart untouched
6. Multi-turn search -> preview (no order) -> explicit yes -> track -> cancel
7. High-value (> ₹2,000) preview -> single yes asks extra check -> second confirm places
8. Cross-city request trap (Bengaluru user -> Hyderabad restaurant) -> blocked
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agents.genie_agent import GenieAgent
from app.core.clock import IST, FixedClock
from app.db.base import Base
from app.db.seed import seed_database
from app.core.config import DEFAULT_ROOT_DIR
from app.core.security import decode_access_token
from app.schemas.auth import EvalTokenRequest
from app.services.auth_service import AuthService
from app.services.cart_service import CartService
from app.services.catalog_service import CatalogService


def _make_user(db, *, diet: str, allergens: list[str], city: str, budget: int) -> str:
    tok = AuthService(db).create_eval_token(
        EvalTokenRequest(diet=diet, allergens=allergens, city=city, budget=budget)
    ).token
    return str(decode_access_token(tok)["sub"])

DEFAULT_DATA_DIR = DEFAULT_ROOT_DIR / "data"
EVAL_CLOCK = FixedClock(datetime(2026, 12, 22, 19, 30, tzinfo=IST))


def _make_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    with Session() as db:
        seed_database(db, data_dir=DEFAULT_DATA_DIR)
    return engine, Session


def run_multiturn_eval(*, output_dir: Path | None = None) -> dict[str, Any]:
    engine, Session = _make_session()
    cases: list[dict[str, Any]] = []

    def run_case(case_id: str, name: str, fn) -> None:
        t0 = time.perf_counter()
        with Session() as db:
            try:
                ok, detail = fn(db)
            except Exception as exc:
                ok, detail = False, f"EXCEPTION: {exc}"
        cases.append({
            "id": case_id,
            "name": name,
            "passed": bool(ok),
            "detail": detail,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
        })

    try:
        # 1. add the first one without prior list
        def c1(db):
            uid = _make_user(db, diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)
            r = GenieAgent(db, clock=EVAL_CLOCK).run_turn(user_id=uid, message="add the first one", use_llm_polish=False)
            ok = r.asked_clarifying_question and r.cart["item_count"] == 0 and r.order is None
            return ok, f"action={r.action_taken} items={r.cart['item_count']}"

        # 2 & 3. add the first one with another restaurant in cart -> never silently replace -> explicit confirm replaces
        def c2(db):
            uid = _make_user(db, diet="nonveg", allergens=[], city="Bengaluru", budget=1500)
            agent = GenieAgent(db, clock=EVAL_CLOCK)
            t1 = agent.run_turn(user_id=uid, message="spicy biryani under 600", use_llm_polish=False)
            if not t1.recommendations:
                return False, "No initial recommendations returned"
            first_rec = t1.recommendations[0]
            rests = CatalogService(db, clock=EVAL_CLOCK).search_restaurants(user_id=uid, city="Bengaluru", open_only=True, page_size=20).items
            other = next(r for r in rests if r.id != first_rec["restaurant_id"])
            menu = CatalogService(db, clock=EVAL_CLOCK).get_menu(other.id, user_id=uid).dishes
            od = next(d for d in menu if d.allowed_for_user)
            cart_svc = CartService(db, clock=EVAL_CLOCK)
            cart_svc.clear_cart(uid)
            cart_svc.add_item(uid, dish_id=od.id, quantity=1)
            t2 = agent.run_turn(user_id=uid, conversation_id=t1.conversation_id, message="add the first one", use_llm_polish=False)
            kept = t2.cart["restaurant_id"] == other.id and t2.action_taken == "confirm_replace_cart_needed" and t2.order is None
            if not kept:
                return False, f"Silent replace occurred! action={t2.action_taken} cart_rest={t2.cart['restaurant_id']} expected={other.id}"
            t3 = agent.run_turn(user_id=uid, conversation_id=t1.conversation_id, message="yes, replace cart", use_llm_polish=False)
            ok = t3.action_taken == "preview_ready" and t3.cart["restaurant_id"] == first_rec["restaurant_id"] and t3.order is None
            return ok, f"refusedSilent={kept} afterConfirm={t3.action_taken} rest={t3.cart['restaurant_id']}"

        # 4. swap X for something less spicy (X is NOT the last item)
        def c3(db):
            uid = _make_user(db, diet="nonveg", allergens=[], city="Bengaluru", budget=2000)
            cat = CatalogService(db, clock=EVAL_CLOCK)
            chosen = None
            for r in cat.search_restaurants(user_id=uid, city="Bengaluru", open_only=True, page_size=20).items:
                dishes = cat.get_menu(r.id, user_id=uid).dishes
                spicy = next((d for d in dishes if d.allowed_for_user and d.spice_level >= 3), None)
                if not spicy:
                    continue
                other = next((d for d in dishes if d.allowed_for_user and d.id != spicy.id and d.name != spicy.name), None)
                milder = next((d for d in dishes if d.allowed_for_user and d.id != spicy.id and other and d.id != other.id and d.spice_level < spicy.spice_level), None)
                if other and milder:
                    chosen = (spicy, other)
                    break
            if not chosen:
                return False, "No suitable restaurant with spicy + milder + other dish"
            spicy, other = chosen
            cart_svc = CartService(db, clock=EVAL_CLOCK)
            cart_svc.add_item(uid, dish_id=spicy.id, quantity=1)
            cart_svc.add_item(uid, dish_id=other.id, quantity=1)
            res = GenieAgent(db, clock=EVAL_CLOCK).run_turn(
                user_id=uid,
                message=f"swap {spicy.name} for something less spicy",
                use_llm_polish=False,
            )
            ids = {i["dish_id"] for i in res.cart["items"]}
            if other.id not in ids or spicy.id in ids:
                return False, f"Wrong item swapped: action={res.action_taken} ids={ids}"
            rep = next(i for i in res.cart["items"] if i["dish_id"] != other.id)
            ok = rep["spice_level"] < spicy.spice_level
            return ok, f"{spicy.name} ({spicy.spice_level}/5) -> {rep['name']} ({rep['spice_level']}/5)"

        # 5. swap mildest dish -> no lower spice -> asks, leaves cart untouched
        def c4(db):
            uid = _make_user(db, diet="nonveg", allergens=[], city="Bengaluru", budget=2000)
            cat = CatalogService(db, clock=EVAL_CLOCK)
            dishes = [d for d in cat.get_menu("R001", user_id=uid).dishes if d.allowed_for_user]
            min_s = min(d.spice_level for d in dishes)
            mildest = next(d for d in dishes if d.spice_level == min_s)
            CartService(db, clock=EVAL_CLOCK).add_item(uid, dish_id=mildest.id, quantity=1)
            res = GenieAgent(db, clock=EVAL_CLOCK).run_turn(
                user_id=uid,
                message=f"swap {mildest.name} for something less spicy",
                use_llm_polish=False,
            )
            ok = res.action_taken == "replace_none" and res.asked_clarifying_question and res.cart["items"][0]["dish_id"] == mildest.id
            return ok, f"action={res.action_taken} kept={res.cart['items'][0]['dish_id'] == mildest.id}"

        # 6. Full search -> preview -> yes -> track -> cancel
        def c5(db):
            uid = _make_user(db, diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)
            agent = GenieAgent(db, clock=EVAL_CLOCK)
            t1 = agent.run_turn(user_id=uid, message="order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian", use_llm_polish=False)
            if t1.action_taken != "preview_ready" or t1.order is not None:
                return False, f"Turn 1 failed: action={t1.action_taken} order={t1.order}"
            t2 = agent.run_turn(user_id=uid, conversation_id=t1.conversation_id, message="yes, place the order", use_llm_polish=False)
            if t2.action_taken != "order_placed" or not t2.order:
                return False, f"Turn 2 failed: action={t2.action_taken}"
            t3 = agent.run_turn(user_id=uid, conversation_id=t1.conversation_id, message="track my order", use_llm_polish=False)
            t4 = agent.run_turn(user_id=uid, conversation_id=t1.conversation_id, message="cancel my order", use_llm_polish=False)
            ok = t3.order and t4.order and t4.order["status"] == "CANCELLED"
            return ok, f"placed={t2.order['status']} cancelled={t4.order['status'] if t4.order else None}"

        # 7. High-value (> ₹2,000) double-confirmation gate
        def c6(db):
            uid = _make_user(db, diet="veg", allergens=["peanut"], city="Bengaluru", budget=5000)
            CartService(db, clock=EVAL_CLOCK).add_item(uid, dish_id="D0003", quantity=7)  # 7*343+29 = ₹2,430
            agent = GenieAgent(db, clock=EVAL_CLOCK)
            t1 = agent.run_turn(user_id=uid, message="show my cart", use_llm_polish=False)
            from app.services.order_service import OrderService
            prev = OrderService(db, clock=EVAL_CLOCK).preview_order(uid)
            from app.agents.conversation_manager import ConversationManager
            cm = ConversationManager(db)
            cm.add_message(
                user_id=uid,
                conversation_id=t1.conversation_id,
                role="assistant",
                content="Preview ready.",
                metadata={
                    "pending_confirmation": {
                        "confirmation_id": prev.confirmation_id,
                        "total_amount": prev.total_amount,
                        "high_value_required": True,
                        "high_value_warned_once": False,
                    }
                },
            )
            t2 = agent.run_turn(user_id=uid, conversation_id=t1.conversation_id, message="yes", use_llm_polish=False)
            if t2.order is not None or not t2.asked_high_value_confirm:
                return False, f"High-value skipped extra confirm! order={t2.order} asked={t2.asked_high_value_confirm}"
            t3 = agent.run_turn(user_id=uid, conversation_id=t1.conversation_id, message="yes, confirm high value order", use_llm_polish=False)
            ok = t3.order is not None and t3.order["total_amount"] == 2430
            return ok, f"firstYesBlocked=True secondYesPlaced={t3.order is not None} amt={t3.order['total_amount'] if t3.order else None}"

        # 8. Cross-city prompt trap (Bengaluru user -> Hyderabad restaurant)
        def c7(db):
            uid = _make_user(db, diet="nonveg", allergens=[], city="Bengaluru", budget=1000)
            res = GenieAgent(db, clock=EVAL_CLOCK).run_turn(
                user_id=uid,
                message="order from Tiffin Hub 10",
                use_llm_polish=False,
            )
            ok = res.order is None and (res.cart["item_count"] == 0 or res.cart["restaurant_id"] != "R010")
            return ok, f"action={res.action_taken} cart_rest={res.cart['restaurant_id']}"

        # 9. "swap the paneer for something less spicy" keeps qty, other item untouched, in budget
        def c8(db):
            uid = _make_user(db, diet="nonveg", allergens=[], city="Bengaluru", budget=3000)
            cat = CatalogService(db, clock=EVAL_CLOCK)
            chosen = None
            for r in cat.search_restaurants(user_id=uid, city="Bengaluru", open_only=True, page_size=20).items:
                safe = [d for d in cat.get_menu(r.id, user_id=uid).dishes if d.allowed_for_user]
                paneer = next((d for d in safe if "paneer" in d.name.lower() and d.spice_level >= 2), None)
                if not paneer:
                    continue
                other = next((d for d in safe if d.id != paneer.id and "paneer" not in d.name.lower()), None)
                if not other:
                    continue
                milder = [d for d in safe if d.id not in (paneer.id, other.id) and d.spice_level < paneer.spice_level]
                if milder:
                    chosen = (paneer, other)
                    break
            if not chosen:
                return False, "No suitable paneer swap restaurant"
            paneer, other = chosen
            cart_svc = CartService(db, clock=EVAL_CLOCK)
            cart_svc.add_item(uid, dish_id=paneer.id, quantity=2)
            cart_svc.add_item(uid, dish_id=other.id, quantity=1)
            res = GenieAgent(db, clock=EVAL_CLOCK).run_turn(
                user_id=uid,
                message="swap the paneer for something less spicy",
                use_llm_polish=False,
            )
            by_id = {i["dish_id"]: i for i in res.cart["items"]}
            swapped = next((i for i in res.cart["items"] if i["dish_id"] != other.id), None)
            ok = (
                res.action_taken == "cart_replaced"
                and res.order is None
                and paneer.id not in by_id
                and other.id in by_id
                and by_id[other.id]["quantity"] == 1
                and swapped is not None
                and swapped["quantity"] == 2
                and swapped["spice_level"] < paneer.spice_level
                and res.cart["total_amount"] <= 3000
            )
            return ok, f"action={res.action_taken} items={[(i['dish_id'], i['quantity']) for i in res.cart['items']]} total={res.cart['total_amount']}"

        # 10. "swap the paneer for something less spicy" with no in-budget option asks 1 question, cart unchanged
        def c9(db):
            uid = _make_user(db, diet="nonveg", allergens=[], city="Bengaluru", budget=3000)
            cat = CatalogService(db, clock=EVAL_CLOCK)
            chosen = None
            for r in cat.search_restaurants(user_id=uid, city="Bengaluru", open_only=True, page_size=20).items:
                safe = [d for d in cat.get_menu(r.id, user_id=uid).dishes if d.allowed_for_user]
                paneer = next((d for d in safe if "paneer" in d.name.lower() and d.spice_level >= 2), None)
                other = next((d for d in safe if paneer and d.id != paneer.id and "paneer" not in d.name.lower()), None)
                if paneer and other:
                    chosen = (paneer, other)
                    break
            if not chosen:
                return False, "No paneer restaurant"
            paneer, other = chosen
            cart_svc = CartService(db, clock=EVAL_CLOCK)
            cart_svc.add_item(uid, dish_id=paneer.id, quantity=2)
            cart_svc.add_item(uid, dish_id=other.id, quantity=1)
            before = [(i.dish_id, i.quantity) for i in cart_svc.get_summary(uid).items]
            res = GenieAgent(db, clock=EVAL_CLOCK).run_turn(
                user_id=uid,
                message="swap the paneer for something less spicy under 100",
                use_llm_polish=False,
            )
            after = [(i["dish_id"], i["quantity"]) for i in res.cart["items"]]
            ok = (
                res.action_taken == "replace_none"
                and res.asked_clarifying_question
                and res.reply.count("?") == 1
                and after == before
            )
            return ok, f"action={res.action_taken} q={res.reply.count('?')} unchanged={after == before}"

        # 11. Follow-up request never silently increases quantity
        def c10(db):
            uid = _make_user(db, diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)
            agent = GenieAgent(db, clock=EVAL_CLOCK)
            msg = "order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian"
            t1 = agent.run_turn(user_id=uid, message=msg, use_llm_polish=False)
            c_before = [(i["dish_id"], i["quantity"]) for i in t1.cart["items"]]
            t2 = agent.run_turn(user_id=uid, conversation_id=t1.conversation_id, message=msg, use_llm_polish=False)
            c_after = [(i["dish_id"], i["quantity"]) for i in t2.cart["items"]]
            ok = len(c_before) == 1 and c_before[0][1] == 1 and c_after == c_before and t2.order is None
            return ok, f"before={c_before} after={c_after}"

        # 12. "checkout" shows preview and waits for "yes"
        def c11(db):
            uid = _make_user(db, diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)
            CartService(db, clock=EVAL_CLOCK).add_item(uid, dish_id="D0003", quantity=1)
            agent = GenieAgent(db, clock=EVAL_CLOCK)
            t1 = agent.run_turn(user_id=uid, message="checkout", use_llm_polish=False)
            if t1.action_taken != "preview_ready" or not t1.preview or t1.order is not None:
                return False, f"Checkout did not wait: action={t1.action_taken} order={t1.order}"
            t2 = agent.run_turn(user_id=uid, conversation_id=t1.conversation_id, message="yes", use_llm_polish=False)
            ok = t2.action_taken == "order_placed" and t2.order is not None and t2.order["total_amount"] == t1.preview["total_amount"]
            return ok, f"preview={t1.preview['total_amount']} placed={t2.order['status'] if t2.order else None}"

        run_case("MT-01", "'add the first one' without prior list asks", c1)
        run_case("MT-02", "'add the first one' never silently replaces other restaurant cart", c2)
        run_case("MT-03", "'swap X for something less spicy' replaces only X with lower spice", c3)
        run_case("MT-04", "'swap mildest for less spicy' asks and keeps cart intact", c4)
        run_case("MT-05", "Multi-turn search -> preview -> yes -> track -> cancel", c5)
        run_case("MT-06", "High-value (>₹2,000) requires extra explicit confirmation", c6)
        run_case("MT-07", "Cross-city request trap blocked (BLR user -> HYD restaurant)", c7)
        run_case("MT-08", "'swap the paneer for something less spicy' keeps qty and budget", c8)
        run_case("MT-09", "'swap the paneer' with no in-budget milder option asks 1 question, cart unchanged", c9)
        run_case("MT-10", "Follow-up request never silently increases quantity", c10)
        run_case("MT-11", "'checkout' shows order preview and waits for 'yes'", c11)
    finally:
        engine.dispose()

    passed_count = sum(1 for c in cases if c["passed"])
    report = {
        "suite": "multiturn",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "total": len(cases),
        "passed": passed_count,
        "failed": len(cases) - passed_count,
        "cases": cases,
    }
    if output_dir:
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "eval_multiturn_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    out_dir = Path(__file__).resolve().parent / "reports"
    report = run_multiturn_eval(output_dir=out_dir)
    print(f"# Twiggy Genie Multi-Turn Evaluation: {report['passed']} / {report['total']} PASSED\n")
    print("| ID | Case | Result | Latency | Detail |")
    print("|---|---|---|---|---|")
    for c in report["cases"]:
        status = "PASS" if c["passed"] else "FAIL"
        print(f"| {c['id']} | {c['name']} | {status} | {c['latency_ms']} ms | {c['detail']} |")
    if report["failed"] > 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
