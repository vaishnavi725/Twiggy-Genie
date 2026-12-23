"""Hybrid semantic menu RAG retriever with strict untrusted-text sanitization.

Design principles:
- Searches dish names, restaurant names, cuisines, sanitized descriptions, and
  factual culinary facets (spice, diet, prep speed, price tier, flavor synonyms).
- Works completely offline in pure Python (BM25 + char 3-gram cosine + concept
  expansion) so CI and local tests need zero external API calls or fine-tuning.
- Hard safety invariant: RAG ONLY computes relevance scores for candidate dishes.
  Backend hard filters (IST open hours, diet, allergens incl. blank=UNKNOWN,
  budget incl. delivery fee, ETA) ALWAYS run in backend code and can NEVER be
  overridden by RAG.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field

from app.guardrails.injection import sanitize_untrusted_text
from app.models.catalog import Dish, Restaurant

_TOKEN_RE = re.compile(r"[a-z0-9]+")

_STOPWORDS = frozenset(
    {
        "a", "an", "the", "and", "or", "for", "of", "in", "on", "to", "with",
        "without", "me", "my", "i", "am", "is", "are", "want", "need", "get",
        "order", "please", "something", "some", "under", "below", "less", "than",
        "within", "minutes", "minute", "min", "mins", "rupees", "rs", "inr",
        "from", "no", "free", "good", "best", "food", "dish", "eat", "have",
        "that", "arrives", "fast", "very", "really", "just", "give", "show",
    }
)

# Synonym / concept dictionary mapping everyday cravings to real catalog terms
_CONCEPT_EXPANSIONS: dict[str, tuple[str, ...]] = {
    "crispy": ("dosa", "vada", "puri", "bhel", "bhature", "crispy", "crunchy", "fry"),
    "crunchy": ("puri", "bhel", "dosa", "vada", "sprouts", "chikki", "crispy"),
    "snack": ("chaat", "puri", "bhel", "pav", "dabeli", "vada", "kathi", "roll", "street"),
    "snacks": ("chaat", "puri", "bhel", "pav", "dabeli", "vada", "kathi", "roll", "street"),
    "street": ("chaat", "puri", "bhel", "pav", "dabeli", "vada", "street"),
    "comfort": ("khichdi", "dal", "makhani", "paratha", "rice", "curry", "paneer", "mild"),
    "comforting": ("khichdi", "dal", "makhani", "paratha", "rice", "curry", "mild"),
    "creamy": ("butter", "makhani", "masala", "malai", "rasmalai", "custard", "paneer", "dairy"),
    "rich": ("butter", "makhani", "biryani", "rogan", "brownie", "rasmalai", "korma"),
    "light": ("salad", "quinoa", "idli", "upma", "khichdi", "sprouts", "mild", "healthy", "gentle"),
    "healthy": ("salad", "quinoa", "khichdi", "sprouts", "grilled", "light", "nutritious"),
    "fresh": ("salad", "quinoa", "sprouts", "fruit", "lemon", "healthy"),
    "protein": ("chicken", "mutton", "prawn", "crab", "fish", "egg", "paneer", "dal", "sprouts"),
    "spicy": ("spicy", "fiery", "hot", "masaledar", "schezwan", "chilli", "chettinad", "kadai", "masala"),
    "fiery": ("spicy", "fiery", "hot", "schezwan", "chilli", "chettinad"),
    "hot": ("spicy", "fiery", "hot", "schezwan", "chilli", "chettinad"),
    "mild": ("mild", "gentle", "light", "subtle", "sweet", "khichdi", "idli", "upma", "custard"),
    "sweet": ("brownie", "gulab", "jamun", "rasmalai", "custard", "dessert", "chikki", "sweet"),
    "dessert": ("brownie", "gulab", "jamun", "rasmalai", "custard", "dessert", "sweet"),
    "treats": ("brownie", "gulab", "jamun", "rasmalai", "custard", "dessert", "sweet"),
    "treat": ("brownie", "gulab", "jamun", "rasmalai", "custard", "dessert", "sweet"),
    "breakfast": ("dosa", "idli", "vada", "upma", "paratha", "poha", "south"),
    "lunch": ("biryani", "thali", "dal", "rice", "paneer", "khichdi", "salad", "noodles"),
    "dinner": ("biryani", "paneer", "dal", "curry", "noodles", "chicken", "fish", "paratha"),
    "wok": ("noodles", "fried", "rice", "manchurian", "schezwan", "chinese", "chilli", "kung"),
    "indo-chinese": ("noodles", "manchurian", "schezwan", "fried", "rice", "chilli", "chinese"),
    "coastal": ("prawn", "fish", "crab", "seafood", "chettinad", "curry", "fry"),
    "ocean": ("prawn", "fish", "crab", "seafood"),
    "quick": ("quick", "fast", "express", "idli", "puri", "bhel", "salad"),
    "fast": ("quick", "fast", "express", "idli", "puri", "bhel", "salad"),
    "cheap": ("budget", "affordable", "value"),
    "affordable": ("budget", "affordable", "value"),
    "budget": ("budget", "affordable", "value"),
    "fragrant": ("biryani", "dum", "lemon", "jeera", "rice", "aromatic"),
    "aromatic": ("biryani", "dum", "lemon", "jeera", "rice", "aromatic"),
    "tangy": ("puri", "chaat", "bhel", "lemon", "sambar", "chole", "tangy"),
    "biriyani": ("biryani", "dum", "rice"),
}

_CUISINE_FACETS: dict[str, str] = {
    "south indian": "south breakfast fermented crisp tangy comforting rice",
    "north indian": "north creamy rich curry gravy comforting tandoor hearty",
    "biryani": "aromatic fragrant layered dum rice feast dinner lunch",
    "chinese": "indo-chinese wok stir fry savory noodle soy spicy",
    "seafood": "coastal ocean marine protein curry fry",
    "street food": "street snack crispy crunchy tangy evening quick",
    "healthy": "healthy fresh light nutritious bowl salad clean",
    "desserts": "sweet dessert treat sugar rich celebratory",
}


@dataclass(frozen=True)
class RagCandidateScore:
    dish_id: str
    restaurant_id: str
    score: float
    lexical_score: float
    ngram_score: float
    matched_terms: list[str] = field(default_factory=list)


def _tokenize(text: str, *, drop_stopwords: bool = True) -> list[str]:
    tokens = _TOKEN_RE.findall(text.lower())
    if not drop_stopwords:
        return tokens
    return [t for t in tokens if len(t) > 1 and t not in _STOPWORDS]


def _char_ngrams(text: str, n: int = 3) -> Counter[str]:
    cleaned = re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()
    if len(cleaned) < n:
        return Counter([cleaned]) if cleaned else Counter()
    return Counter(cleaned[i : i + n] for i in range(len(cleaned) - n + 1))


def _cosine(a: Counter[str], b: Counter[str]) -> float:
    if not a or not b:
        return 0.0
    common = set(a.keys()) & set(b.keys())
    if not common:
        return 0.0
    dot = sum(a[k] * b[k] for k in common)
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def _expand_query_tokens(raw_tokens: list[str]) -> tuple[list[str], set[str]]:
    expanded = list(raw_tokens)
    boost_terms: set[str] = set(raw_tokens)
    for tok in raw_tokens:
        for syn in _CONCEPT_EXPANSIONS.get(tok, ()):
            if syn not in boost_terms:
                expanded.append(syn)
                boost_terms.add(syn)
    return expanded, boost_terms


def _build_dish_document(dish: Dish, rest: Restaurant) -> tuple[str, str]:
    """Build sanitized searchable text for a dish and its restaurant description.

    All untrusted catalog strings pass through `sanitize_untrusted_text` before indexing
    so embedded prompt injections can never skew RAG indexing or leak into prompts.
    """
    safe_rest_name = sanitize_untrusted_text(rest.name, max_length=120)
    safe_desc = sanitize_untrusted_text(rest.description, max_length=240)
    cuisine_low = rest.cuisine.lower()

    facets: list[str] = [_CUISINE_FACETS.get(cuisine_low, cuisine_low)]
    if dish.jain_friendly:
        facets.append("jain satvik mild pure vegetarian no onion garlic")
    if dish.veg_type == "veg":
        facets.append("vegetarian veg plant meatless")
    elif dish.veg_type == "egg":
        facets.append("egg eggetarian")
    else:
        facets.append("nonveg meat protein hearty")

    if dish.spice_level >= 3:
        facets.append("spicy fiery hot bold masaledar")
    elif dish.spice_level <= 1:
        facets.append("mild gentle light subtle soothing")
    else:
        facets.append("medium balanced")

    if dish.price < 180:
        facets.append("budget affordable cheap value")
    elif dish.price > 400:
        facets.append("premium rich feast")

    if dish.prep_minutes <= 15:
        facets.append("quick fast express")

    core = f"{dish.name} {dish.name} {dish.name}"
    full = f"{core} {rest.cuisine} {safe_rest_name} {safe_desc} {' '.join(facets)}"
    return dish.name, full


class _IndexedDoc:
    __slots__ = ("dish_id", "restaurant_id", "tf", "length", "ngrams", "token_set", "name_token_set")

    def __init__(self, dish_id: str, restaurant_id: str, dish_name: str, full_text: str) -> None:
        self.dish_id = dish_id
        self.restaurant_id = restaurant_id
        tokens = _tokenize(full_text)
        self.tf = Counter(tokens)
        self.length = len(tokens) or 1
        self.token_set = set(self.tf.keys())
        self.name_token_set = set(_tokenize(dish_name))
        self.ngrams = _char_ngrams(dish_name, n=3)


class HybridMenuRAG:
    """In-memory hybrid BM25 + character n-gram + concept-synonym menu retriever."""

    def __init__(self, restaurants: list[Restaurant], dishes_by_rest: dict[str, list[Dish]]) -> None:
        self.docs: list[_IndexedDoc] = []
        self._df: Counter[str] = Counter()
        total_len = 0

        for rest in restaurants:
            for dish in dishes_by_rest.get(rest.id, []):
                core, full = _build_dish_document(dish, rest)
                doc = _IndexedDoc(dish.id, rest.id, core, full)
                self.docs.append(doc)
                total_len += doc.length
                for tok in doc.token_set:
                    self._df[tok] += 1

        self.doc_count = len(self.docs)
        self.avg_len = (total_len / self.doc_count) if self.doc_count else 1.0

    def _idf(self, term: str) -> float:
        df = self._df.get(term, 0)
        if df == 0:
            return 0.0
        return math.log(1.0 + (self.doc_count - df + 0.5) / (df + 0.5))

    def search(self, query: str, *, top_k: int | None = None) -> dict[str, RagCandidateScore]:
        """Return `{dish_id: RagCandidateScore}` ranked by hybrid semantic relevance.

        Scores are normalized into [0.0, 1.0] so downstream engines can blend them
        smoothly as a SOFT signal AFTER hard backend safety checks.
        """
        raw_tokens = _tokenize(query)
        if not raw_tokens or not self.docs:
            return {}

        expanded_tokens, boost_terms = _expand_query_tokens(raw_tokens)
        query_ngrams = _char_ngrams(" ".join(raw_tokens), n=3)
        k1 = 1.5
        b = 0.75

        raw_scores: list[tuple[_IndexedDoc, float, float, list[str]]] = []
        max_bm25 = 0.0

        for doc in self.docs:
            bm25 = 0.0
            matched: list[str] = []
            for term in set(expanded_tokens):
                tf = doc.tf.get(term, 0)
                if tf == 0:
                    continue
                weight = 1.0 if term in raw_tokens else 0.55
                idf = self._idf(term)
                denom = tf + k1 * (1.0 - b + b * (doc.length / self.avg_len))
                bm25 += weight * idf * ((tf * (k1 + 1.0)) / denom)
                matched.append(term)

            ng = _cosine(query_ngrams, doc.ngrams)
            if bm25 > 0.0 or ng > 0.12:
                if bm25 > max_bm25:
                    max_bm25 = bm25
                raw_scores.append((doc, bm25, ng, sorted(matched)[:5]))

        norm_denom = max_bm25 if max_bm25 > 0 else 1.0
        scored: list[RagCandidateScore] = []
        for doc, bm25, ng, matched in raw_scores:
            lex_norm = bm25 / norm_denom
            combined = 0.50 * lex_norm + 0.25 * ng
            # Boost direct matches on the actual dish name over incidental restaurant-cuisine text
            name_hits = sum(1 for t in expanded_tokens if t in doc.name_token_set)
            if name_hits:
                combined += 0.22 * min(1.0, name_hits / max(len(raw_tokens), 1))
            exact_hits = sum(1 for t in raw_tokens if t in doc.token_set)
            if exact_hits and boost_terms:
                combined += 0.08 * (exact_hits / len(raw_tokens))
            combined = min(1.0, combined)
            scored.append(
                RagCandidateScore(
                    dish_id=doc.dish_id,
                    restaurant_id=doc.restaurant_id,
                    score=round(combined, 4),
                    lexical_score=round(lex_norm, 4),
                    ngram_score=round(ng, 4),
                    matched_terms=matched,
                )
            )

        scored.sort(key=lambda s: (-s.score, s.dish_id))
        if top_k is not None:
            scored = scored[:top_k]
        return {s.dish_id: s for s in scored}
