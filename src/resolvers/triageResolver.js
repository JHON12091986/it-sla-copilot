import Resolver from "@forge/resolver";
import api, { route } from "@forge/api";

const resolver = new Resolver();

function tokenize(text) {
  return new Set(
    String(text || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase()
      .match(/[a-z0-9]{3,}/g) || []
  );
}

function extractPlainTextFromAdf(adf) {
  if (!adf) return "";
  if (typeof adf === "string") return adf;
  if (Array.isArray(adf)) return adf.map(extractPlainTextFromAdf).join(" ");
  if (typeof adf === "object") {
    const parts = [];
    if (typeof adf.text === "string") parts.push(adf.text);
    if (Array.isArray(adf.content)) parts.push(extractPlainTextFromAdf(adf.content));
    return parts.join(" ");
  }
  return "";
}

async function fetchIssueContextIfNeeded(issueKey, summary, description) {
  if (!issueKey || (summary && description)) {
    return { summary, description };
  }
  try {
    const response = await api.asApp().requestJira(
      route`/rest/api/3/issue/${issueKey}?fields=summary,description,priority`
    );
    if (!response.ok) {
      return { summary, description };
    }
    const data = await response.json();
    const fetchedSummary = data?.fields?.summary || "";
    const fetchedDescription = extractPlainTextFromAdf(data?.fields?.description);
    return {
      summary: summary || fetchedSummary,
      description: description || fetchedDescription,
    };
  } catch {
    return { summary, description };
  }
}

function findSimilar(summary, description, history = []) {
  if (!Array.isArray(history) || history.length === 0) return [];
  const target = tokenize(`${summary} ${description}`);
  if (target.size === 0) return [];

  return history
    .map((item) => {
      if (!item || typeof item !== "object") return null;
      const hist = tokenize(`${item.summary || ""} ${item.description || ""}`);
      if (hist.size === 0) return null;
      const union = new Set([...target, ...hist]);
      let inter = 0;
      for (const tok of target) {
        if (hist.has(tok)) inter += 1;
      }
      const similarity = union.size ? Number((inter / union.size).toFixed(2)) : 0;
      return similarity >= 0.22
        ? {
            id: item.id || "INC-REF",
            summary: item.summary || "",
            similarity,
            resolutionHint: item.resolution || "Revisar runbook previo del servicio.",
          }
        : null;
    })
    .filter(Boolean)
    .sort((a, b) => b.similarity - a.similarity)
    .slice(0, 3);
}

resolver.define("triageIssue", async (req) => {
  const payload = req?.payload && typeof req.payload === "object" ? req.payload : {};
  const issueKey = payload.issueKey || req?.context?.extension?.issue?.key || "";

  let summary = String(payload.summary || "").trim();
  let description = String(payload.description || "").trim();

  ({ summary, description } = await fetchIssueContextIfNeeded(issueKey, summary, description));

  const rawCriticality = String(payload.assetCriticality || "medium").toLowerCase().trim();
  const criticality = ["critical", "high", "medium", "low"].includes(rawCriticality)
    ? rawCriticality
    : "medium";

  const parsedMinutes = Number(payload.minutesRemaining);
  const minutesRemaining = Number.isFinite(parsedMinutes) ? parsedMinutes : 120;
  const history = Array.isArray(payload.history) ? payload.history : [];

  const text = `${summary} ${description}`
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();

  const p1Matches =
    text.match(
      /\b(?:down|outage|caido|caida|critico|critica|security|seguridad|ransomware|data loss)\b/g
    ) || [];
  const p2Matches =
    text.match(/\b(?:degraded|slow|lento|error|timeout|sla|breach|bloqueo|conexiones)\b/g) || [];

  const severity = p1Matches.length > 0 ? "P1" : p2Matches.length > 0 ? "P2" : "P3";
  const signals = p1Matches.length > 0 ? p1Matches.length : p2Matches.length;

  const assetScore =
    criticality === "critical" ? 65 : criticality === "high" ? 45 : criticality === "medium" ? 25 : 10;
  const sevScore = severity === "P1" ? 40 : severity === "P2" ? 22 : 10;
  const urgScore = minutesRemaining <= 30 ? 35 : minutesRemaining <= 120 ? 20 : 5;
  const similarIncidents = findSimilar(summary, description, history);
  const repeatBoost = similarIncidents.length > 0 ? 10 : 0;

  const riskScore = Math.min(100, assetScore + sevScore + urgScore + repeatBoost);
  const estimatedFixMinutes =
    (severity === "P1" ? 35 : severity === "P2" ? 90 : 240) + (criticality === "critical" ? 15 : 0);
  const slaMarginMinutes = minutesRemaining - estimatedFixMinutes;
  const slaRisk = riskScore >= 75 || slaMarginMinutes < 0 ? "HIGH" : riskScore >= 45 ? "MEDIUM" : "LOW";

  const confidence = Math.min(
    0.99,
    Number(
      (
        0.55 +
        0.08 * Math.min(signals, 3) +
        (similarIncidents.length > 0 ? 0.12 : 0) +
        (["high", "critical"].includes(criticality) ? 0.08 : 0)
      ).toFixed(2)
    )
  );

  const recommendedAction =
    riskScore >= 75 || slaMarginMinutes < 0
      ? "Escalar de inmediato a guardia de infraestructura, aplicar runbook de contingencia y revisar activos vinculados."
      : riskScore >= 45
      ? "Priorizar en cola activa y validar dependencias críticas antes de que se reduzca más el margen de SLA."
      : "Procesar en cola estándar y registrar contexto técnico en la base de conocimiento.";

  const actionPlan = [
    severity === "P1" || slaRisk === "HIGH"
      ? "Notificar de inmediato a guardia de infraestructura y abrir canal de incidente activo."
      : severity === "P2" || slaRisk === "MEDIUM"
      ? "Asignar a ingeniero de soporte nivel 2 y fijar seguimiento preventivo de SLA."
      : "Encolar en flujo estándar y validar ventana de mantenimiento programado.",
    slaMarginMinutes < 0
      ? `SLA en riesgo de breach por ${Math.abs(slaMarginMinutes)} min: solicitar excepción o reasignación prioritaria.`
      : `Margen estimado de SLA disponible: ${slaMarginMinutes} min.`,
    similarIncidents.length > 0
      ? `Aplicar referencia ${similarIncidents[0].id} (similitud ${similarIncidents[0].similarity}): ${similarIncidents[0].resolutionHint}`
      : "Capturar métricas base, logs recientes y dependencias del activo antes de aplicar cambios.",
  ];

  return {
    issueKey,
    severity,
    riskScore,
    slaRisk,
    confidence,
    estimatedFixMinutes,
    slaMarginMinutes,
    similarIncidents,
    recommendedAction,
    actionPlan,
  };
});

export const handler = resolver.getDefinitions();
