from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Any, Optional
import logging
from src.telemetry.ingestion import get_venue_aggregator

logger = logging.getLogger("TelemetryAPI")
router = APIRouter(prefix="/api/telemetry", tags=["Telemetry"])

class BiometricPayload(BaseModel):
    # Dashboard (`src/static/index.html:sendBiometrics`) sends venue_id "CDC_MAIN",
    # heart_rate + galvanic_response + motion_energy; older clients/tests send
    # venue_id int + heart_rate_bpm. Accept both so the button never 422s.
    venue_id: Any = "CDC_MAIN"
    heart_rate_bpm: Optional[Any] = None
    heart_rate: Optional[Any] = None
    device_id: str = "watch_01"
    galvanic_response: Optional[Any] = None
    motion_energy: Optional[Any] = None

@router.post("/biometrics")
async def ingest_biometric_data(payload: BiometricPayload):
    """
    High-frequency ingestion endpoint for WearOS / Apple Watch aggregate data.
    In a fully scaled production environment, this might be replaced by a UDP socket or Redis Pub/Sub stream.
    """
    raw_bpm = payload.heart_rate_bpm if payload.heart_rate_bpm is not None else payload.heart_rate
    try:
        bpm = float(raw_bpm)
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="heart_rate_bpm or heart_rate (numeric) is required")
    aggregator = get_venue_aggregator(payload.venue_id)
    aggregator.add_reading(bpm)

    return {"status": "ok", "current_avg_bpm": aggregator.current_average_bpm, "is_spiking": aggregator.is_spiking}

@router.get("/biometrics/{venue_id}")
async def get_venue_biometrics(venue_id: str):
    """
    Retrieve the current biometric state for a specific venue.
    """
    aggregator = get_venue_aggregator(venue_id)
    return {
        "venue_id": venue_id,
        "current_avg_bpm": aggregator.current_average_bpm,
        "is_spiking": aggregator.is_spiking,
        "active_readings_count": len(aggregator.readings)
    }
