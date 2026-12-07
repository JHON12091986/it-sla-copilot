import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
PYTHON_CORE = ROOT_DIR / "python_core"
if str(PYTHON_CORE) not in sys.path:
    sys.path.insert(0, str(PYTHON_CORE))

from triage_engine import evaluate_triage, triage_ticket

class TestTriageEngine(unittest.TestCase):
    def test_critical_outage_breach_and_similarity(self):
        res = triage_ticket({
            "summary": "Servidor principal caido por timeout en BD",
            "description": "Riesgo de breach de SL9 en nodo critico de produccion",
            "assetCriticality": "critical",
            "minutesRemaining": 25,
            "history": [{
                "id": "INC-104",
                "summary": "Timeout en base de datos de produccion por pool saturado",
                "description": "Servidor critico lento y con caida de conexiones",
                "resolution": "Reiniciar pool de conexiones y escalar replica de lectura."
            }],
        })
        triage = res["triage"]
        self.assertEqual(triage["severity"], "P1")
        self.assertEqual(triage["slaRisk"], "HIGH")
        self.assertEqual(triage["riskScore"], 100)
        self.assertLess(triage["slaMarginMinutes"], 0)
        self.assertEqual(len(triage["similarIncidents"]), 1)
        self.assertEqual(triage["similarIncidents"][0]["id"], "INC-104")

    def test_low_priority_standard_queue(self):
        triage = evaluate_triage(summary="Actualizar documentacion de impresora de oficina", description="Ajuste menor de guia de usuario", asset_criticality="low", minutes_remaining=600, history=[])
        self.assertEqual(triage["severity"], "P3")
        self.assertEqual(triage["slaRisk"], "LOW")
        self.assertGreater(triage["slaMarginMinutes"], 0)

if __name__ == "__main__":
    unittest.main()
