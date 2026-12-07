from typing import Any, Dict, List
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from triage_engine import triage_ticket

app = FastAPI(title="IT-SLA & Asset Triage Copilot API", version="0.3.0")

UI_PATH = Path(__file__).resolve().parent.parent / "static" / "ui" / "index.html"


class TriageRequest(BaseModel):
    summary: str = Field(..., min_length=1)
    description: str = ""
    assetCriticality: str = "medium"
    minutesRemaining: int = 120
    history: List[Dict[str, Any]] | None = None


class BatchTriageRequest(BaseModel):
    tickets: List[TriageRequest]


@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def serve_ui() -> HTMLResponse:
    if UI_PATH.exists():
        return HTMLResponse(content=UI_PATH.read_text(encoding="utf-8"))
    return HTMLResponse(content="<h1>IT-SLA & Asset Triage Copilot</h1><p>UI no encontrada.</p>")


@app.post("/triage")
def create_triage(payload: TriageRequest) -> Dict[str, Any]:
    return triage_ticket(payload.model_dump())


@app.post("/triage/batch")
def create_batch_triage(payload: BatchTriageRequest) -> Dict[str, Any]:
    results = [triage_ticket(item.model_dump()) for item in payload.tickets]
    total = len(results)
    p1_count = sum(1 for r in results if r["triage"]["severity"] == "P1")
    high_risk_count = sum(1 for r in results if r["triage"]["slaRisk"] == "HIGH")
    avg_risk = round(
        sum(r["triage"]["riskScore"] for r in results) / total,
        1,
    ) if total else 0.0

    return {
        "count": total,
        "summaryStats": {
            "total": total,
            "p1Count": p1_count,
            "highRiskCount": high_risk_count,
            "averageRiskScore": avg_risk,
        },
        "results": results,
    }
