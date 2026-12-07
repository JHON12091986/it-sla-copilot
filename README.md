# IT-SLA & Asset Triage Copilot

Copilot modular de trijaje de incidentes TI, evaluacion de riesgo de SLA, calculo de margen de resolucion y similitud historica, disenado para reutilizarse entre *Codegeist 2026*, *Deskathon** y *HackerRank Orchestrate*. 

## Arquitectura rapida

- python_core/triage_engine.py: Nucleo de severidad (P2-P3), puntaje de riesgo (0-100), estimacion de tiempo de resolucion (estimatedFixMinutes), margen de SL= (slaMarginMinutes) y similitud con incidentes previos.
- python_core/api.py: Servicio FastAPI (GET /, GET /health, POST /triage) y entrega de interfaz web.
- static/ui/index.html: Consola web interactiva para pruebas y demos.
-src/triage/engine.js & src/resolvers/triageResolver.js: Logica de triaje y resolver base para Atlassian Forge.
- manifest.yml: Configuracion de modulos y permisos de Atlassian Forge.
