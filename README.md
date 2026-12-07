# IT-SLA & Asset Triage Copilot

Motor modular de triaje de incidentes TI, evaluación de riesgo de SLA, cálculo de margen de resolución, confianza estimada, búsqueda de incidentes similares y generación de plan de acción, acompañado de una API en FastAPI, consola web y módulo para Atlassian Forge (`jira:issuePanel`).

## Estructura principal
- `python_core/triage_engine.py`: núcleo de evaluación de severidad (`P1`/`P2`/`P3`), `riskScore`, `slaRisk`, `confidence`, `similarIncidents` y `actionPlan`.
- `python_core/api.py`: servicio FastAPI con `GET /health`, `GET /`, `POST /triage` y `POST /triage/batch` (`summaryStats`).
- `static/ui/index.html`: interfaz web para evaluar tickets individuales o lotes de muestra.
- `src/resolvers/triageResolver.js` y `manifest.yml`: integración con Atlassian Forge (`nodejs22.x`).
- `tests/`: pruebas unitarias (`test_triage_engine.py` y `test_api.py`).

## Pruebas locales
~~~powershell
python -m unittest discover -s tests -v
~~~

## Ejecutar API y consola web local
~~~powershell
Set-Location python_core
python -m uvicorn api:app --reload --host 127.0.0.1 --port 8000
~~~
Luego abre `http://127.0.0.1:8000`.
