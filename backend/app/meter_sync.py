"""Pushes a meter reading into a Home Assistant sensor entity's state.

Setting state/attributes via POST /api/states (the "externally-provided
sensor" pattern) is picked up by HA's recorder like any other sensor change,
which is what feeds the Energy Dashboard's long-term statistics - as long as
device_class/state_class/unit_of_measurement are set consistently every time.

NOT YET VERIFIED against a live instance: whether the Energy Dashboard
accepts an externally-set sensor this way without also being added as a
energy-dashboard "source" in the HA UI (a one-time manual step the user
likely still needs to do once the entity exists).
"""
from typing import Optional

from .ha_client import HAClient

_DEVICE_CLASS = {
    "electricity": "energy",
    "gas": "gas",
    "water": "water",
}

_ENTITY_SUFFIX = {
    "electricity": "villanyora_allas",
    "gas": "gazora_allas",
    "water": "vizora_allas",
}


def entity_id_for(meter_type: str) -> str:
    suffix = _ENTITY_SUFFIX.get(meter_type, meter_type)
    return f"sensor.{suffix}"


async def push_meter_state(
    client: HAClient,
    meter_type: str,
    value: float,
    unit: str,
    friendly_name: Optional[str] = None,
) -> str:
    entity_id = entity_id_for(meter_type)
    await client.set_state(
        entity_id,
        state=str(value),
        attributes={
            "unit_of_measurement": unit,
            "device_class": _DEVICE_CLASS.get(meter_type),
            "state_class": "total_increasing",
            "friendly_name": friendly_name or entity_id,
        },
    )
    return entity_id
