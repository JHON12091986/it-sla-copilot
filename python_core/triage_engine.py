from datetime import datetime, timezone
import re
import unicodedata
from typing import Any, Dict, List


SEVERITY_WEIGHTS = {"P1": 40, "P2": 22, "P3": 10}
ASSET_WEIGHTS = {"low": 10, "medium": 25, "high": 45, "critical": 65}
BASE_ETA_MINUTES = {"P1": 35, "P2": 90, "P3": 240}

P1_PATTERN = re.compile(
    r"\b(?:down|outage|caido|caida|critico|critica|security|seguridad|ransomware|data loss|produccion)\b",
    re.IGNORECASE,
)
P2_PATTERN = re.compile(
    r"\b(?:degraded|slow|lento|error|timeout|sla|breach|bloqueo|conexiones)\b",
    re.IGNORECASE,
)


def _normalize_text(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text or "")
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower()


def _tokenize(text: str) -> set[str]:
    clean = _normalize_text(text)
    return {w for w in re.findall(r"[a-z0-9]{3,}", clean)}


def find_similar_incidents(
    summary: str,
    description: str,
    history: List[Dict[str, Any]] | None = None,
    threshold: float = 0.22,
) -> List[Dict[str, Any]]:
    if not history:
        return []

    target_tokens = _tokenize(f"{summary} {description}")
    if not target_tokens:
        return []

    matches: List[Dict[str, Any]] = []
    for item in history:
        hist_text = f"{item.get('summary', '')} {item.get('description', '')}"
        hist_tokens = _tokenize(hist_text)
        if not hist_tokens:
            continue
        union = target_tokens | hist_tokens
        score = len(target_tokens & hist_tokens) / len(union) if union else 0.0
        if score >= threshold:
            matches.append({
                "id": item.get("id", "INC-REF"),
                "summary": item.get("summary", ""),
                "similarity": round(score, 2),
                "resolutionHint": item.get("resolution", "Revisar runbook previo del servicio."),
            })

    matches.sort(key=lambda x: x["similarity"], reverse=True)
    return matches[:3]


def _build_action_plan(
    severity: str,
    sla_risk: str,
    sla_margin_minutes: int,
    similar: List[Dict[str, Any]],
) -> List[str]:
    steps: List[str] = []

    if severity == "P1" or sla_risk == "HIGH":
        steps.append("Notificar de inmediato a guardia de infraestructura y abrir canal de incidente activo.")
    elif severity == "P2" or sla_risk == "MEDIUM":
        steps.append("Asignar a ingeniero de soporte nivel 2 y fijar seguimiento preventivo de SLA.")
    else:
        steps.append("Encolar en flujo estándar y validar ventana de mantenimiento programado.")

    if sla_margin_minutes < 0:
        steps.append(
            f"SLA en riesgo de breach por {abs(sla_margin_minutes)} min: solicitar excepción o reasignación prioritaria."
        )
    else:
        steps.append(f"Margen estimado de SLA disponible: {sla_margin_minutes} min.")

    if similar:
        top = similar[0]
        steps.append(
            f"Aplicar referencia {top['id']} (similitud {top['similarity']}): {top['resolutionHint']}"
        )
    else:
        steps.append("Capturar métricas base, logs recientes y dependencias del activo antes de aplicar cambios.")

    return steps


def evaluate_triage(
    summary: str = "",
    description: str = "",
    asset_criticality: str = "medium",
    minutes_remaining: int = 120,
    history: List[Dict[str, Any]] | None = None,
) -> Dict[str, Any]:
    raw_text = f"{summary} {description}".strip()
    norm_text = _normalize_text(raw_text)

    p1_hits = P1_PATTERN.findall(norm_text)
    p2_hits = P2_PATTERN.findall(norm_text)

    if p1_hits:
        severity = "P1"
        signal_count = len(p1_hits)
    elif p2_hits:
        severity = "P2"
        signal_count = len(p2_hits)
    else:
        severity = "P3"
        signal_count = 0

    asset_key = (asset_criticality or "medium").strip().lower()
    asset_weight = ASSET_WEIGHTS.get(asset_key, 25)
    severity_weight = SEVERITY_WEIGHTS.get(severity, 10)

    if minutes_remaining <= 30:
        sla_urgency = 35
    elif minutes_remaining <= 120:
        sla_urgency = 20
    else:
        sla_urgency = 5

    similar = find_similar_incidents(summary, description, history=history)
    repeat_boost = 10 if similar else 0

    risk_score = min(100, asset_weight + severity_weight + sla_urgency + repeat_boost)
    estimated_fix_minutes = BASE_ETA_MINUTES.get(severity, 120) + (15 if asset_key == "critical" else 0)
    sla_margin_minutes = int(minutes_remaining) - estimated_fix_minutes

    if risk_score >= 75 or sla_margin_minutes < 0:
        sla_risk = "HIGH"
        recommended_action = (
            "Escalar de inmediato a guardia de infraestructura, aplicar runbook de contingencia y revisar activos vinculados."
        )
    elif risk_score >= 45:
        sla_risk = "MEDIUM"
        recommended_action = (
            "Priorizar en cola activa y validar dependencias críticas antes de que se reduzca más el margen de SLA."
        )
    else:
        sla_risk = "LOW"
        recommended_action = "Procesar en cola estándar y registrar contexto técnico en la base de conocimiento."

    confidence = min(0.99, round(0.55 + (0.08 * min(signal_count, 3)) + (0.12 if similar else 0.0) + (0.08 if asset_key in ("high", "critical") else 0.0), 2))
    action_plan = _build_action_plan(severity, sla_risk, sla_margin_minutes, similar)

    return {
        "severity": severity,
        "riskScore": risk_score,
        "slaRisk": sla_risk,
        "confidence": confidence,
        "estimatedFixMinutes": estimated_fix_minutes,
        "slaMarginMinutes": sla_margin_minutes,
        "similarIncidents": similar,
        "recommendedAction": recommended_action,
        "actionPlan": action_plan,
    }


def triage_ticket(payload: Dict[str, Any] | None = None) -> Dict[str, Any]:
    data = payload or {}
    result = evaluate_triage(
        summary=data.get("summary", ""),
        description=data.get("description", ""),
        asset_criticality=data.get("assetCriticality", "medium"),
        minutes_remaining=int(data.get("minutesRemaining", 120)),
        history=data.get("history"),
    )
    return {
        "input": data,
        "triage": result,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
    }


if __name__ == "__main__":
    sample = triage_ticket({
        "summary": "Servidor principal caído por timeout en BD",
        "description": "Riesgo de breach de SLA en nodo crítico de producción",
        "assetCriticality": "critical",
        "minutesRemaining": 25,
        "history": [
            {
                "id": "INC-104",
                "summary": "Timeout en base de datos de producción por pool saturado",
                "description": "Servidor crítico lento y con caída de conexiones",
                "resolution": "Reiniciar pool de conexiones y escalar réplica de lectura.",
            }
        ],
    })
    print(sample)
