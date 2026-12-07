import Resolver from "@forge/resolver";

const resolver = new Resolver();

resolver.define("triageIssue", async (req) => {
  const payload = req?.payload || {};
  const summary = String(payload.summary || "");
  const description = String(payload.description || "");
  const criticality = String(payload.assetCriticality || "medium").toLowerCase();
  const minutesRemaining = Number(payload.minutesRemaining ?? 120);

  const text = `${summary} ${description}`.toLowerCase();
  const isP1 = /(down|outage|caido|caida|critico|critica|security|seguridad|produccion)/.test(text);
  const isP2 = /(degraded|slow|lento|error|timeout|sla|breach|bloqueo|conexiones)/.test(text);
  const severity = isP1 ? "P1" : isP2 ? "P2" : "P3";

  const assetScore = criticality === "critical" ? 65 : criticality === "high" ? 45 : criticality === "medium" ? 25 : 10;
  const sevScore = severity === "P1" ? 40 : severity === "P2" ? 22 : 10;
  const urgScore = minutesRemaining <= 30 ? 35 : minutesRemaining <= 120 ? 20 : 5;
  const riskScore = Math.min(100, assetScore + sevScore + urgScore);

  const eta = (severity === "P1" ? 35 : severity === "P2" ? 90 : 240) + (criticality === "critical" ? 15 : 0);
  const slaMarginMinutes = minutesRemaining - eta;
  const slaRisk = riskScore >= 75 || slaMarginMinutes < 0 ? "HIGH" : riskScore >= 45 ? "MEDIUM" : "LOW";

  return {
    severity,
    riskScore,
    slaRisk,
    estimatedFixMinutes: eta,
    slaMarginMinutes,
  };
});

export const handler = resolver.getDefinitions();
