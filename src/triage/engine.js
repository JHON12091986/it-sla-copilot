function evaluateTriage({ summary = "", description = "", assetCriticality = "medium", minutesRemaining = 120 }) {
  const text = `${summary} ${description}`.toLowerCase();

  let severity = "P3";
  if (/(down|outage|caido|caída|critico|crítico|security|seguridad|ransomware|data loss)/i.test(text)) {
    severity = "P1";
  } else if (/(degraded|slow|lento|error|timeout|sla|breach|bloqueo)/i.test(text)) {
    severity = "P2";
  }

  const assetWeight = { low: 10, medium: 25, high: 45, critical: 65 }[assetCriticality.toLowerCase()] ?? 25;
  const severityWeight = { P1: 40, P2: 22, P3: 10 }[severity] ?? 10;
  const slaUrgency = minutesRemaining <= 30 ? 35 : minutesRemaining <= 120 ? 20 : 5;

  const riskScore = Math.min(100, assetWeight + severityWeight + slaUrgency);
  const slaRisk = riskScore >= 75 ? "HIGH" : riskScore >= 45 ? "MEDIUM" : "LOW";

  const recommendedAction =
    slaRisk === "HIGH"
      ? "Escalar de inmediato a guardia de infraestructura y revisar activos/dependencias vinculadas."
      : slaRisk === "MEDIUM"
      ? "Priorizar en cola activa y verificar historial reciente antes de que venza el SLA."
      : "Procesar en cola estándar y documentar contexto base.";

  return {
    severity,
    riskScore,
    slaRisk,
    recommendedAction
  };
}

module.exports = { evaluateTriage };
