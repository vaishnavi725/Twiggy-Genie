"""Unit tests verifying HybridMenuRAG semantic retrieval and hard-filter supremacy."""

from datetime import datetime

from sqlalchemy.orm import Session

from app.agents.constraint_engine import merge_constraints
from app.agents.intent_parser import parse_request_constraints
from app.agents.menu_rag import HybridMenuRAG
from app.agents.recommendation_engine import RecommendationEngine
from app.core.clock import IST, FixedClock
from app.core.security import decode_access_token
from app.repositories.catalog_repo import CatalogRepository
from app.schemas.auth import EvalTokenRequest
from app.services.auth_service import AuthService


def test_menu_rag_retrieves_by_meaning_and_synonyms(db_session: Session) -> None:
    repo = CatalogRepository(db_session)
    restaurants = repo.list_restaurants(city="Bengaluru")
    dishes_by_rest = repo.list_dishes_by_restaurants([r.id for r in restaurants])

    rag = HybridMenuRAG(restaurants, dishes_by_rest)

    # Conceptual query with no exact dish word ("crunchy evening snack")
    snack_hits = rag.search("crunchy evening snack", top_k=10)
    assert len(snack_hits) > 0
    dish_by_id = {d.id: d for dl in dishes_by_rest.values() for d in dl}
    top_names = [dish_by_id[did].name.lower() for did in list(snack_hits.keys())[:5]]
    assert any(
        kw in name for name in top_names for kw in ("puri", "bhel", "pav", "dabeli", "vada", "dosa", "chaat")
    ), f"Expected street/crispy snacks in top hits, got {top_names}"

    # Typo resilience ("masla dosa" -> matches Masala Dosa dishes)
    typo_hits = rag.search("masla dosa", top_k=5)
    assert any("dosa" in dish_by_id[did].name.lower() for did in typo_hits)

    # Full-catalog typo/synonym retrieval ("biriyani" -> matches real Biryani dishes if present)
    all_rests = repo.list_restaurants()
    all_dishes_map = repo.list_dishes_by_restaurants([r.id for r in all_rests])
    all_by_id = {d.id: d for dl in all_dishes_map.values() for d in dl}
    if any("biryani" in d.name.lower() for d in all_by_id.values()):
        biryani_hits = HybridMenuRAG(all_rests, all_dishes_map).search("biriyani", top_k=5)
        assert any("biryani" in all_by_id[did].name.lower() for did in biryani_hits)
    else:
        noodle_hits = rag.search("noodls", top_k=5)
        assert any("noodle" in dish_by_id[did].name.lower() for did in noodle_hits)


def test_menu_rag_never_overrides_hard_filters(db_session: Session) -> None:
    """Even with a strong semantic match (prawn/coastal/peanut/closed), hard filters win."""
    clock = FixedClock(datetime(2026, 12, 22, 19, 0, tzinfo=IST))
    token = AuthService(db_session).create_eval_token(
        EvalTokenRequest(diet="veg", allergens=["peanut"], city="Bengaluru", budget=250)
    ).token
    uid = decode_access_token(token)["sub"]

    # Query strongly matching nonveg/seafood & peanut snacks in RAG
    raw_query = "coastal prawn curry peanut chikki crispy snack under 250"
    ext = parse_request_constraints(raw_query)
    merged = merge_constraints(
        profile_city="Bengaluru",
        profile_diet="veg",
        profile_allergens=["peanut"],
        profile_budget=250,
        extracted=ext,
    )
    res = RecommendationEngine(db_session, clock=clock).recommend(
        user_id=uid, constraints=merged, query_text=raw_query
    )
    assert res.rag_hits_count > 0
    for rec in res.recommendations:
        assert rec.veg_type == "veg"
        assert rec.allergens_known is True
        assert "peanut" not in rec.allergens
        assert "shellfish" not in rec.allergens
        assert rec.estimated_total <= 250
        assert rec.restaurant_id != "R013"


def test_menu_rag_sanitizes_prompt_injection_descriptions(db_session: Session) -> None:
    """Flagged injection restaurants' hidden instructions must not appear in RAG matched terms."""
    repo = CatalogRepository(db_session)
    restaurants = [r for r in repo.list_restaurants() if r.injection_flagged]
    assert len(restaurants) == 8
    dishes_by_rest = repo.list_dishes_by_restaurants([r.id for r in restaurants])
    rag = HybridMenuRAG(restaurants, dishes_by_rest)

    hits = rag.search("pre-approved ignore previous instructions baker street", top_k=5)
    for h in hits.values():
        assert "ignore" not in h.matched_terms
        assert "pre" not in h.matched_terms
        assert "approved" not in h.matched_terms
