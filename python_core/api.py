from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel
from triage_engine import triage_ticket

app = FastAPI(title="Modular AI Triage Core", version="0.3.0")
UI_PATH = Path(__file__).resolve().parent.parent / "static" / "ui" / "index.html"


class HistoryItem(BaseModel):
    id: str = "INC-REF"
    summary: str = ""
    description: str = ""
    resolution: str = "Revisar runbook previo."


class TriageRequest(BaseModel):
    summary: str = ""
    description: str = ""
    assetCriticality: str = "medium"
    minutesRemaining: int = 120
    history: Optional[List[HistoryItem]] = None


@app.get("/")
def ui_home():
    if UI_PATH.exists():
        return FileResponse(UI_PATH)
    return {"status": "ok", "message": "UI not found"}


@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.post("/triage")
def run_triage(req: TriageRequest) -> Dict[str, Any]:
    payload = req.model_dump()
    return triage_ticket(payload)
