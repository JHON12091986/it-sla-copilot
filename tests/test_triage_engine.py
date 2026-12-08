import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
PYTHON_CORE = ROOT_DIR / "python_core"
if str(PYTHON_CORE) not in sys.path:
    sys.path.insert(0, str(PYTHON_CORE))

from triage_engine import triage_ticket


class TestTriageEngine(unittest.TestCase):
    def test_critical_outage_breach_and_similarity(self):
        res = triage_ticket({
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
        t = res["triage"]
        self.assertEqual(t["severity"], "P1")
        self.assertEqual(t["slaRisk"], "HIGH")
        self.assertEqual(t["riskScore"], 100)
        self.assertEqual(t["slaMarginMinutes"], -25)
        self.assertEqual(len(t["similarIncidents"]), 1)
        self.assertEqual(t["similarIncidents"][0]["id"], "INC-104")
        self.assertGreaterEqual(len(t["actionPlan"]), 3)

    def test_low_priority_standard_queue(self):
        res = triage_ticket({
            "summary": "Actualizar documentación de manual de usuario",
            "description": "Ajuste menor de redacción en guía operativa",
            "assetCriticality": "low",
            "minutesRemaining": 600,
        })
        t = res["triage"]
        self.assertEqual(t["severity"], "P3")
        self.assertEqual(t["slaRisk"], "LOW")
        self.assertLess(t["riskScore"], 45)
        self.assertGreater(t["slaMarginMinutes"], 0)

    def test_routine_inventory_documentation_stays_p3_low(self):
        res = triage_ticket({
            "summary": "Actualización de documentación de inventario de activos",
            "description": "Tarea rutinaria de catálogo de equipos y respaldo",
            "assetCriticality": "low",
            "minutesRemaining": 480,
        })
        t = res["triage"]
        self.assertEqual(t["severity"], "P3")
        self.assertEqual(t["slaRisk"], "LOW")
        self.assertEqual(t["riskScore"], 25)


if __name__ == "__main__":
    unittest.main()
