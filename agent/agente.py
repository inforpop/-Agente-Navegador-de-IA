"""
🌐 Agente navegador — ciclo PERCEBER → PENSAR → AGIR.

O agente recebe um OBJETIVO e uma URL inicial. A cada passo:
  1. PERCEBE: abre a página atual e lê título, texto e links
  2. PENSA:  pontua a página e cada link em relação ao objetivo
  3. AGE:    escolhe o próximo link (estratégia clássica ou quântica)
Ao final, extrai os trechos mais relevantes e redige a resposta
(com a API da Anthropic, se houver ANTHROPIC_API_KEY, ou de forma extrativa).
"""
from __future__ import annotations

import math
import os
import re
import time
import unicodedata
from collections import Counter
from urllib.parse import urlparse

from .navegador import Navegador, Pagina, DEMO_BASE
from . import quantico

STOP = set("""a o e é de da do das dos em no na nos nas um uma uns umas para por com sem que qual quais
como se ao aos à às ou mas mais menos muito sobre entre the of and to in for on with is are what how
""".split())


def normalizar(t: str) -> str:
    t = unicodedata.normalize("NFKD", t.lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def tokens(t: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9$]+", normalizar(t)) if w not in STOP and len(w) > 1]


def relevancia(objetivo: list[str], texto: str) -> float:
    """Pontuação tipo BM25 simplificada: cobertura dos termos + frequência saturada."""
    if not objetivo or not texto:
        return 0.0
    cont = Counter(tokens(texto))
    if not cont:
        return 0.0
    termos = set(objetivo)
    cobertura = sum(1 for t in termos if cont[t]) / len(termos)
    freq = sum(cont[t] / (cont[t] + 1.5) for t in termos) / len(termos)
    return round(0.7 * cobertura + 0.3 * freq, 4)


def melhores_trechos(objetivo: list[str], texto: str, n: int = 3) -> list[str]:
    frases = [f.strip() for f in re.split(r"(?<=[.!?])\s+", texto) if 20 < len(f.strip()) < 400]
    pont = sorted(((relevancia(objetivo, f), f) for f in frases), reverse=True)
    return [f for s, f in pont[:n] if s > 0]


def redigir_resposta(objetivo: str, evidencias: list[dict]) -> tuple[str, str]:
    """Usa Claude (Anthropic) se configurado; senão, resposta extrativa."""
    if not evidencias:
        return "Não encontrei informação relevante para o objetivo nas páginas visitadas.", "extrativo"
    chave = os.environ.get("ANTHROPIC_API_KEY")
    if chave:
        try:
            import anthropic
            cliente = anthropic.Anthropic(api_key=chave)
            contexto = "\n".join(f"[{i+1}] {e['url']}: {e['trecho']}" for i, e in enumerate(evidencias))
            msg = cliente.messages.create(
                model=os.environ.get("ANTHROPIC_MODEL", "claude-haiku-5-5"),
                max_tokens=400,
                messages=[{"role": "user", "content":
                           f"Objetivo do usuário: {objetivo}\n\nTrechos coletados pelo agente navegador:\n"
                           f"{contexto}\n\nResponda em português, em até 5 frases, citando as fontes [n]. "
                           f"Use apenas os trechos."}],
            )
            return msg.content[0].text, "claude"
        except Exception as e:  # sem quebrar o dashboard se a API falhar
            print("Falha na API da Anthropic:", e)
    linhas = [f"• {e['trecho']} [{i+1}]" for i, e in enumerate(evidencias[:4])]
    return "\n".join(linhas), "extrativo"


class AgenteNavegador:
    def __init__(self, modo: str = "classico", max_paginas: int = 8, mesmo_dominio: bool = True,
                 navegador: Navegador | None = None, semente: int | None = None):
        self.modo = modo
        self.max_paginas = max(1, min(int(max_paginas), 20))
        self.mesmo_dominio = mesmo_dominio
        self.nav = navegador or Navegador()
        self.semente = semente

    def _escolher(self, fronteira: list[dict], passo: int) -> tuple[dict, dict]:
        """Decide qual link visitar. Retorna (link escolhido, detalhes da decisão)."""
        if self.modo == "quantico":
            idx, info = quantico.escolher_com_grover(
                [f["score"] for f in fronteira],
                semente=None if self.semente is None else self.semente + passo)
            return fronteira.pop(idx), info
        # clássico: best-first (guloso) — maior pontuação; desempate por ordem de descoberta
        idx = max(range(len(fronteira)), key=lambda i: (fronteira[i]["score"], -i))
        info = {"estrategia": "best-first guloso", "candidatos": len(fronteira),
                "score_escolhido": fronteira[idx]["score"], "consultas_oraculo": len(fronteira)}
        return fronteira.pop(idx), info

    def executar(self, objetivo: str, url_inicial: str) -> dict:
        inicio = time.perf_counter()
        if url_inicial.rstrip("/") + "/" == DEMO_BASE:
            url_inicial = DEMO_BASE + "index"
        termos = tokens(objetivo)
        dominio = urlparse(url_inicial).netloc if not url_inicial.startswith(DEMO_BASE) else "inforpop"
        visitados: set[str] = set()
        fronteira: list[dict] = [{"url": url_inicial, "texto": "início", "score": 1.0, "origem": None}]
        passos, evidencias = [], []
        consultas_total = 0

        while fronteira and len(passos) < self.max_paginas:
            alvo, decisao = self._escolher(fronteira, len(passos))
            consultas_total += decisao.get("consultas_oraculo", 0)
            if alvo["url"] in visitados:
                continue
            visitados.add(alvo["url"])

            pag: Pagina = self.nav.abrir(alvo["url"])
            score_pag = relevancia(termos, pag.titulo + " " + pag.texto)
            trechos = melhores_trechos(termos, pag.texto) if not pag.erro else []
            for t in trechos[:2]:
                evidencias.append({"url": pag.url, "titulo": pag.titulo, "trecho": t,
                                   "score": relevancia(termos, t)})

            novos = 0
            for url, ancora in pag.links:
                if url in visitados or any(f["url"] == url for f in fronteira):
                    continue
                if self.mesmo_dominio and not url.startswith(DEMO_BASE) and urlparse(url).netloc != dominio:
                    continue
                # o link herda um pouco da relevância da página onde foi encontrado
                s = round(0.75 * relevancia(termos, ancora + " " + url.replace("-", " ").replace("/", " "))
                          + 0.25 * score_pag, 4)
                fronteira.append({"url": url, "texto": ancora or url, "score": s, "origem": pag.url})
                novos += 1
            fronteira = sorted(fronteira, key=lambda f: -f["score"])[:32]

            passos.append({"passo": len(passos) + 1, "url": pag.url, "titulo": pag.titulo or alvo["texto"],
                           "status": pag.status, "erro": pag.erro, "relevancia": score_pag,
                           "links_novos": novos, "trechos": trechos, "decisao": decisao})
            # critério de parada: evidência forte encontrada
            if score_pag >= 0.95 and len(evidencias) >= 2:
                break

        evidencias = sorted(evidencias, key=lambda e: -e["score"])[:6]
        resposta, motor = redigir_resposta(objetivo, evidencias)
        return {
            "modo": self.modo, "objetivo": objetivo, "url_inicial": url_inicial,
            "passos": passos, "evidencias": evidencias, "resposta": resposta, "motor_resposta": motor,
            "metricas": {
                "paginas_visitadas": len(passos),
                "melhor_relevancia": max((p["relevancia"] for p in passos), default=0),
                "consultas_oraculo": consultas_total,
                "tempo_s": round(time.perf_counter() - inicio, 2),
            },
        }
