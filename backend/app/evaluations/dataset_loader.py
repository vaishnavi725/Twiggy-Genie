"""Load evaluation intents from data/intents.json."""

import json
from pathlib import Path
from typing import Any

from app.core.config import get_settings


def load_intents(path: Path | None = None) -> list[dict[str, Any]]:
    resolved = path or (get_settings().resolved_data_dir / "intents.json")
    with resolved.open(encoding="utf-8") as f:
        return json.load(f)
