import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
PYTHON_CORE = ROOT_DIR / "python_core"
if str(PYTHON_CORE) not in sys.path:
    sys.path.insert(0, str(PYTHON_CORE))

try:
    from fastapi.testclient import TestClient
    from api import app
    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False


@unittest.skipUnless(HAS_FASTAPI, "fastapi no instalado en este entorno")
class TestTriageAPI(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_health_and_triage_endpoint(self):
        health_res = self.client.get("/health")
        self.assertEqual(health_res.status_code, 200)
        self.assertEqual(health_res.json(), {"status": "ok"})

        triage_res = self.client.post(
            "/triage",
            json={
                "summary": "Caida de servicio en nodo critico",
                "description": "Timeout y riesgo de breach de SLA",
                "assetCriticality": "critical",
                "minutesRemaining": 20,
            },
        )
        self.assertEqual(triage_res.status_code, 200)
        body = triage_res.json()
        self.assertIn("triage", body)
        self.assertEqual(body["triage"]["severity"], "P1")
        self.assertIn("actionPlan", body["triage"])
        self.assertGreater(len(body["triage"]["actionPlan"]), 0)

    def test_batch_triage_endpoint(self):
        res = self.client.post(
            "/triage/batch",
            json={
                "tickets": [
                    {
                        "summary": "Caida de produccion por timeout",
                        "description": "Breach de SLA inminente",
                        "assetCriticality": "critical",
                        "minutesRemaining": 15,
                    },
                    {
                        "summary": "Actualizacion de documentacion de inventario",
                        "description": "Tarea rutinaria sin impacto",
                        "assetCriticality": "low",
                        "minutesRemaining": 480,
                    },
                ]
            },
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["count"], 2)
        self.assertIn("summaryStats", data)
        self.assertEqual(data["summaryStats"]["total"], 2)
        self.assertEqual(data["summaryStats"]["p1Count"], 1)
        self.assertEqual(data["results"][0]["triage"]["severity"], "P1")
        self.assertEqual(data["results"][1]["triage"]["severity"], "P3")


if __name__ == "__main__":
    unittest.main()
