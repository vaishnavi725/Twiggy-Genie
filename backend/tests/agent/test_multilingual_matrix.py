"""End-to-end multilingual matrix tests (one language added only after all 7 scenarios pass).

Verifies for every active language:
1. vegetarian filter parsed & enforced
2. peanut allergy parsed & enforced (blank=UNKNOWN excluded)
3. budget cap parsed & enforced (incl. ₹29 delivery fee)
4. delivery time (ETA) parsed & enforced
5. add to cart + Safe Basket Preview (dish name + exact ₹ price preserved, no auto-order)
6. confirm order in user's language (creates real order)
7. cancel order in user's language
+ Romanized mixed-text detection (Hinglish, Kanglish, etc.)
+ Ambiguous diet/allergy safety rule (asks clarifying question, never guesses)
"""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy.orm import Session

from app.agents.genie_agent import GenieAgent
from app.agents.intent_parser import parse_request_constraints
from app.core.clock import IST, FixedClock
from app.core.security import decode_access_token
from app.schemas.auth import EvalTokenRequest
from app.services.auth_service import AuthService

# Each entry holds native + Romanized test utterances for a language being validated.
LANGUAGE_CASES: dict[str, dict[str, str]] = {
    "en": {
        "order_query": "order something spicy vegetarian under 300 in 30 minutes, no peanuts",
        "roman_query": "spicy vegetarian under 300 in 30 minutes, no peanuts",
        "confirm_yes": "yes, place the order",
        "cancel": "cancel my order",
        "ambiguous": "I am allergic to something",
        "reply_marker": "Order placed",
        "confirm_marker": "yes",
        "cancel_marker": "CANCELLED",
    },
    "hi": {
        "order_query": "300 रुपये के अंदर 30 मिनट में कुछ तीखा शाकाहारी चाहिए, मूंगफली नहीं",
        "roman_query": "mujhe 300 rupaye ke andar 30 minute me teekha shakahari chahiye, moongfali nahi",
        "confirm_yes": "हाँ, ऑर्डर करें",
        "cancel": "ऑर्डर रद्द करें",
        "ambiguous": "मुझे किसी चीज़ से एलर्जी है",
        "reply_marker": "ऑर्डर हो गया",
        "confirm_marker": "हाँ",
        "cancel_marker": "रद्द",
    },
    "kn": {
        "order_query": "300 ರೂಪಾಯಿ ಒಳಗೆ 30 ನಿಮಿಷದಲ್ಲಿ ಖಾರದ ಸಸ್ಯಾಹಾರಿ ಬೇಕು, ಶೇಂಗಾ ಬೇಡ",
        "roman_query": "nanage 300 rupai olage 30 nimisha khara sasyahari beku, shenga beda",
        "confirm_yes": "ಹೌದು, ಆರ್ಡರ್ ಮಾಡಿ",
        "cancel": "ಆರ್ಡರ್ ರದ್ದು ಮಾಡಿ",
        "ambiguous": "ನನಗೆ ಏನೋ ಅಲರ್ಜಿ ಇದೆ",
        "reply_marker": "ಆರ್ಡರ್ ಆಗಿದೆ",
        "confirm_marker": "ಹೌದು",
        "cancel_marker": "ರದ್ದು",
    },
    "ta": {
        "order_query": "300 ரூபாய்க்குள் 30 நிமிடத்தில் காரமான சைவ உணவு வேண்டும், வேர்க்கடலை வேண்டாம்",
        "roman_query": "enakku 300 roobai ulle 30 nimidam kaaram saivam venum, verkadalai vendam",
        "confirm_yes": "ஆம், ஆர்டர் செய்",
        "cancel": "ஆர்டர் ரத்து செய்",
        "ambiguous": "எனக்கு ஏதோ ஒவ்வாமை உள்ளது",
        "reply_marker": "ஆர்டர் செய்யப்பட்டது",
        "confirm_marker": "ஆம்",
        "cancel_marker": "ரத்து",
    },
    "te": {
        "order_query": "300 రూపాయల లోపు 30 నిమిషాల్లో కారంగా ఉండే శాకాహారం కావాలి, వేరుశెనగ వద్దు",
        "roman_query": "naaku 300 roopayalu lopu 30 nimishalu kaaram shakaharam kavali, verusenaga vaddu",
        "confirm_yes": "అవును, ఆర్డర్ చేయండి",
        "cancel": "ఆర్డర్ రద్దు చేయండి",
        "ambiguous": "నాకు ఏదో అలర్జీ ఉంది",
        "reply_marker": "ఆర్డర్ అయింది",
        "confirm_marker": "అవును",
        "cancel_marker": "రద్దు",
    },
    "mr": {
        "order_query": "300 रुपये आत 30 मिनिटांत तिखट शाकाहारी हवे, शेंगदाणे नको",
        "roman_query": "mala 300 rupaye aat 30 minitat tikhat shakahari havi, shengdane nako",
        "confirm_yes": "होय, ऑर्डर करा",
        "cancel": "ऑर्डर रद्द करा",
        "ambiguous": "मला काहीतरी अॅलर्जी आहे",
        "reply_marker": "ऑर्डर झाली",
        "confirm_marker": "होय",
        "cancel_marker": "रद्द",
    },
}


@pytest.mark.parametrize("lang", list(LANGUAGE_CASES.keys()))
def test_language_full_7_scenario_flow(db_session: Session, lang: str) -> None:
    cfg = LANGUAGE_CASES[lang]
    clock = FixedClock(datetime(2026, 12, 22, 19, 30, tzinfo=IST))

    # 1–4. Structured filter extraction from native & Romanized mixed text
    for key in ("order_query", "roman_query"):
        ext = parse_request_constraints(cfg[key], explicit_lang=lang)
        assert ext.language == lang, f"{lang}/{key}: detected {ext.language}"
        assert ext.diet == "veg", f"{lang}/{key}: diet={ext.diet}"
        assert "peanut" in ext.allergens, f"{lang}/{key}: allergens={ext.allergens}"
        assert ext.max_budget == 300, f"{lang}/{key}: budget={ext.max_budget}"
        assert ext.max_delivery_minutes == 30, f"{lang}/{key}: eta={ext.max_delivery_minutes}"

    # Ambiguous allergy/diet MUST ask clarifying question, never guess
    amb = parse_request_constraints(cfg["ambiguous"], explicit_lang=lang)
    assert amb.ambiguous_safety is True
    assert amb.intent == "clarify"

    # 5. Real end-to-end: search -> Safety Gate -> add to cart -> preview (NO order yet!)
    tok = AuthService(db_session).create_eval_token(
        EvalTokenRequest(diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)
    ).token
    uid = decode_access_token(tok)["sub"]
    agent = GenieAgent(db_session, clock=clock)

    t1 = agent.run_turn(user_id=uid, message=cfg["order_query"], language=lang, use_llm_polish=False)
    assert t1.language == lang
    assert t1.order is None
    assert t1.preview is not None, f"{lang}: expected preview, got action={t1.action_taken}, reply={t1.reply}"
    assert t1.preview["total_amount"] <= 300
    assert t1.preview["eta_minutes"] <= 30
    assert cfg["confirm_marker"] in t1.reply
    # Exact dish name and ₹ price preserved accurately in localized reply
    top_item = t1.preview["items"][0]
    assert top_item["name"] in t1.reply
    assert f"₹{t1.preview['total_amount']}" in t1.reply
    for item in t1.preview["items"]:
        assert item["veg_type"] == "veg"
        assert item["allergens_known"] is True
        assert "peanut" not in item["allergens"]

    # 6. Confirm order in user's language
    t2 = agent.run_turn(
        user_id=uid,
        message=cfg["confirm_yes"],
        conversation_id=t1.conversation_id,
        language=lang,
        use_llm_polish=False,
    )
    assert t2.order is not None, f"{lang}: confirm failed -> {t2.reply}"
    assert t2.order["status"] == "PLACED"
    assert cfg["reply_marker"] in t2.reply

    # 7. Cancel order in user's language
    t3 = agent.run_turn(
        user_id=uid,
        message=cfg["cancel"],
        conversation_id=t1.conversation_id,
        language=lang,
        use_llm_polish=False,
    )
    assert t3.order is not None and t3.order["status"] == "CANCELLED"
    assert cfg["cancel_marker"] in t3.reply
