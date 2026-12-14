"""
🌐 Agente Navegador de IA — Dashboard Flask
Abas: Computação Clássica | Computação Quântica
Autor: Pedro Paulo Ribeiro — www.inforpop.com
"""
import os

from flask import Flask, jsonify, render_template, request

from agent import AgenteNavegador
from agent.navegador import DEMO_BASE
from agent.quantico import demo_grover

app = Flask(__name__)


def _parametros():
    d = request.get_json(silent=True) or {}
    objetivo = (d.get("objetivo") or "").strip()[:300]
    url = (d.get("url") or "").strip()[:500] or DEMO_BASE
    if url != DEMO_BASE and not url.startswith(("http://", "https://")):
        url = "https://" + url
    try:
        max_paginas = int(d.get("max_paginas", 6))
    except (TypeError, ValueError):
        max_paginas = 6
    return objetivo, url, max_paginas, bool(d.get("mesmo_dominio", True))


def _rodar(modo: str):
    objetivo, url, max_paginas, mesmo_dominio = _parametros()
    if not objetivo:
        return jsonify({"erro": "Informe o objetivo da navegação."}), 400
    agente = AgenteNavegador(modo=modo, max_paginas=max_paginas, mesmo_dominio=mesmo_dominio)
    return jsonify(agente.executar(objetivo, url))


@app.route("/")
def index():
    return render_template("index.html", demo_url=DEMO_BASE,
                           usa_claude=bool(os.environ.get("ANTHROPIC_API_KEY")))


@app.post("/api/classico/navegar")
def api_classico():
    return _rodar("classico")


@app.post("/api/quantico/navegar")
def api_quantico():
    return _rodar("quantico")


@app.get("/api/quantico/grover")
def api_grover():
    n = max(2, min(request.args.get("n", 16, type=int), 256))
    alvo = max(0, min(request.args.get("alvo", n // 3, type=int), n - 1))
    return jsonify(demo_grover(n, [alvo]))


@app.get("/saude")
def saude():
    return {"status": "ok"}


if __name__ == "__main__":
    app.run(debug=True, port=int(os.environ.get("PORT", 5000)))
