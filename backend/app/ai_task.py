"""Calls Home Assistant's ai_task.generate_data action to analyze a photo.

Which concrete AI backend (Gemini, a local Ollama vision model, etc.) does
the work is entirely Home Assistant's concern: the user picks/configures the
AI Task entity in the HA UI, and we just target that entity_id. See
ARCHITECTURE.md section 3.4.

The `structure` schema format below follows Home Assistant's documented
shape (each field: description / required / selector), confirmed against
https://www.home-assistant.io/actions/ai_task.generate_data/ and
https://contributors.home-assistant.io/core/entities/ai-task/ :

    structure:
      field_name:
        description: "..."
        required: true
        selector:
          text:

Only `text:` and `number:` selectors are documented there; we deliberately
avoid relying on an undocumented "select"/enum selector and instead validate
free-text fields (like meter_type) ourselves after the call returns.

The instructions/field descriptions sent to the AI, and the category names
it's asked to use, are intentionally in Hungarian: this app analyzes the
user's own Hungarian-language mail, and summaries in the source document's
language are more useful than ones translated to English. This is the one
deliberate exception to the rest of the codebase being in English.
"""
from typing import Any

from .ha_client import HAClient


def _category_field(category_names: list[str]) -> dict[str, Any]:
    """Builds the `category` structure field with the current category list
    baked into its description, so the AI prefers an existing category but
    can still name a new one when none of them fit (validated/normalized
    against the Category table afterwards - see categories.py)."""
    existing = ", ".join(f"'{name}'" for name in category_names) or "(még nincs egy sem)"
    return {
        "description": (
            f"A dokumentum kategóriája. Válassz ezek közül, ha illik rá valamelyik: "
            f"{existing}. Ha egyik sem illik rá, javasolj egy rövid, új kategórianevet "
            "magyarul."
        ),
        "required": True,
        "selector": {"text": {}},
    }


DOCUMENT_STRUCTURE: dict[str, Any] = {
    "summary_short": {
        "description": "Egysoros, magyar nyelvű összefoglaló a dokumentum tartalmáról.",
        "required": True,
        "selector": {"text": {}},
    },
    "summary_long": {
        "description": "Részletesebb, néhány mondatos magyar nyelvű összefoglaló.",
        "required": True,
        "selector": {"text": {}},
    },
    "action_required": {
        "description": "Van-e bármilyen teendő ezzel a dokumentummal kapcsolatban (igaz/hamis).",
        "required": True,
        "selector": {"text": {}},  # "true"/"false" string, normalized in Python
    },
    "action_note": {
        "description": "Ha van teendő, mi az, röviden magyarul. Üres string, ha nincs teendő.",
        "required": False,
        "selector": {"text": {}},
    },
    "due_date": {
        "description": (
            "Ha a dokumentumban szerepel konkrét határidő (pl. fizetési határidő), "
            "add meg ISO dátum formátumban (ÉÉÉÉ-HH-NN). Üres string, ha nincs ilyen."
        ),
        "required": False,
        "selector": {"text": {}},
    },
}

METER_STRUCTURE: dict[str, Any] = {
    "meter_type": {
        "description": "A fotón látható óra típusa: 'electricity', 'gas' vagy 'water'.",
        "required": True,
        "selector": {"text": {}},
    },
    "value": {
        "description": "A leolvasott számérték, pontként tizedesponttal, mértékegység nélkül.",
        "required": True,
        "selector": {"number": {}},
    },
    "unit": {
        "description": "A mértékegység, pl. 'kWh', 'm3'.",
        "required": True,
        "selector": {"text": {}},
    },
    "confidence": {
        "description": "0 és 1 közötti szám: mennyire biztos az érték leolvasásában.",
        "required": False,
        "selector": {"number": {}},
    },
}

DOCUMENT_INSTRUCTIONS = (
    "Ez a kép egy postán/e-mailben érkezett dokumentumról készült (levél, számla, "
    "értesítő, stb). Olvasd el a tartalmát, és töltsd ki a megadott mezőket magyarul."
)

METER_INSTRUCTIONS = (
    "Ez a kép egy háztartási fogyasztásmérő óráról készült (villany, gáz vagy víz). "
    "Állapítsd meg az óra típusát és olvasd le a kijelzett/mutatott értéket."
)


class AIAnalysisError(Exception):
    pass


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "igaz", "1", "yes"}


async def analyze_document(
    client: HAClient, entity_id: str, image_media_ref: str, category_names: list[str]
) -> dict[str, Any]:
    structure = {"category": _category_field(category_names), **DOCUMENT_STRUCTURE}
    response = await client.call_service(
        "ai_task",
        "generate_data",
        {
            "task_name": "document_analysis",
            "instructions": DOCUMENT_INSTRUCTIONS,
            "entity_id": entity_id,
            "structure": structure,
            "attachments": [
                {"media_content_id": image_media_ref, "media_content_type": "image/jpeg"}
            ],
        },
        return_response=True,
    )
    data = (response or {}).get("data", {})
    return {
        "category": data.get("category", "egyéb"),
        "summary_short": data.get("summary_short", ""),
        "summary_long": data.get("summary_long", ""),
        "action_required": _as_bool(data.get("action_required", False)),
        "action_note": data.get("action_note") or None,
        "due_date": data.get("due_date") or None,
        "raw_response": response,
    }


async def analyze_meter(client: HAClient, entity_id: str, image_media_ref: str) -> dict[str, Any]:
    response = await client.call_service(
        "ai_task",
        "generate_data",
        {
            "task_name": "meter_reading",
            "instructions": METER_INSTRUCTIONS,
            "entity_id": entity_id,
            "structure": METER_STRUCTURE,
            "attachments": [
                {"media_content_id": image_media_ref, "media_content_type": "image/jpeg"}
            ],
        },
        return_response=True,
    )
    data = (response or {}).get("data", {})
    meter_type = str(data.get("meter_type", "")).strip().lower()
    if meter_type not in {"electricity", "gas", "water"}:
        raise AIAnalysisError(f"Unrecognized meter_type from AI: {meter_type!r}")
    return {
        "meter_type": meter_type,
        "value": float(data.get("value")),
        "unit": data.get("unit", ""),
        "confidence": data.get("confidence"),
        "raw_response": response,
    }
