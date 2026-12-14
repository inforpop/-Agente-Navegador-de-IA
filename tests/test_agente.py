import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ.pop("ANTHROPIC_API_KEY", None)

from agent import AgenteNavegador
from agent.navegador import DEMO_BASE, url_segura
from agent.quantico import grover, escolher_com_grover
from app import app


def test_classico_encontra_precos():
    r = AgenteNavegador("classico", max_paginas=6).executar("Quanto custa a consultoria em agentes de IA?", DEMO_BASE)
    assert any("precos" in p["url"] for p in r["passos"])
    assert "150" in r["resposta"]


def test_quantico_encontra_contato():
    r = AgenteNavegador("quantico", max_paginas=8, semente=7).executar("Qual o WhatsApp de contato?", DEMO_BASE)
    assert "99961-8643" in r["resposta"]


def test_grover_amplifica():
    r = grover(16, [5])
    assert r["iteracoes"] == 3 and r["probabilidades"][5] > 0.95


def test_escolha_grover_prefere_marcado():
    scores = [0.1] * 15 + [0.9]
    acertos = sum(escolher_com_grover(scores, semente=s)[0] == 15 for s in range(200))
    assert acertos > 170


def test_ssrf_bloqueado():
    assert not url_segura("http://127.0.0.1/admin")[0]
    assert not url_segura("file:///etc/passwd")[0]


def test_rotas():
    c = app.test_client()
    assert c.get("/").status_code == 200
    assert c.get("/api/quantico/grover?n=32").get_json()["qubits"] == 5
    r = c.post("/api/classico/navegar", json={"objetivo": "artigos do blog", "url": ""})
    assert r.status_code == 200 and r.get_json()["passos"]
    assert c.post("/api/quantico/navegar", json={"objetivo": ""}).status_code == 400
