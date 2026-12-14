"""
Computação Quântica aplicada à navegação.

O agente tem uma "fronteira" de links candidatos. Em vez de examinar um a um
(busca clássica: O(N) consultas), simulamos o ALGORITMO DE GROVER:

  1. n qubits em superposição uniforme sobre 2^n links (H⊗n)
  2. ORÁCULO: inverte a fase dos links "promissores" (score ≥ limiar)
  3. DIFUSÃO: inversão em torno da média (amplifica os marcados)
  4. Repete ~ π/4·√(N/M) vezes → O(√N) consultas
  5. MEDIÇÃO: colapsa num link, com alta probabilidade um dos promissores

Simulação exata de vetor de estado com NumPy (sem dependências pesadas,
ideal para o Heroku). O mesmo circuito roda no Qiskit — veja circuito_qiskit().
"""
from __future__ import annotations

import math

import numpy as np


def _n_qubits(n_itens: int) -> int:
    return max(1, math.ceil(math.log2(max(2, n_itens))))


def grover(n_itens: int, marcados: list[int], iteracoes: int | None = None) -> dict:
    """Simula Grover e devolve probabilidades finais e o histórico por iteração."""
    n = _n_qubits(n_itens)
    N = 2 ** n
    M = len(marcados)
    if iteracoes is None:
        iteracoes = 0 if M in (0, N) else max(1, int(math.floor(math.pi / 4 * math.sqrt(N / M))))

    estado = np.full(N, 1 / math.sqrt(N))           # H⊗n |0…0⟩
    oraculo = np.ones(N)
    oraculo[marcados] = -1                            # U_f: |x⟩ → (−1)^f(x)|x⟩
    historico = [float(np.sum(estado[marcados] ** 2)) if M else 0.0]
    for _ in range(iteracoes):
        estado = oraculo * estado                     # oráculo
        estado = 2 * estado.mean() - estado           # difusão: 2|s⟩⟨s| − I
        historico.append(float(np.sum(estado[marcados] ** 2)) if M else 0.0)

    probs = estado ** 2
    probs = probs / probs.sum()
    return {"qubits": n, "N": N, "M": M, "iteracoes": iteracoes,
            "probabilidades": probs, "historico_sucesso": historico}


def escolher_com_grover(scores: list[float], semente: int | None = None) -> tuple[int, dict]:
    """Escolhe o índice do próximo link a visitar usando Grover + medição."""
    rng = np.random.default_rng(semente)
    k = len(scores)
    if k == 1:
        return 0, {"estrategia": "Grover (trivial)", "candidatos": 1, "qubits": 1,
                   "iteracoes": 0, "consultas_oraculo": 0, "prob_sucesso": 1.0, "score_escolhido": scores[0],
                   "marcados": 1, "medido_marcado": True}

    melhor = max(scores)
    limiar = 0.8 * melhor if melhor > 0 else float("inf")
    marcados = [i for i, s in enumerate(scores) if s >= limiar and s > 0]
    r = grover(k, marcados)
    probs = r["probabilidades"][:k]                    # estados ≥ k não correspondem a links
    probs = probs / probs.sum()
    idx = int(rng.choice(k, p=probs))                  # MEDIÇÃO
    return idx, {
        "estrategia": "Grover (amplificação de amplitude)",
        "candidatos": k, "qubits": r["qubits"], "marcados": len(marcados),
        "iteracoes": r["iteracoes"], "consultas_oraculo": r["iteracoes"],
        "consultas_classicas_equivalentes": k,
        "prob_sucesso": round(float(probs[marcados].sum()) if marcados else 0.0, 4),
        "score_escolhido": scores[idx], "medido_marcado": idx in marcados,
        "probabilidades": [round(float(p), 4) for p in probs],
        "historico_sucesso": [round(h, 4) for h in r["historico_sucesso"]],
    }


def demo_grover(n_itens: int = 16, marcados: list[int] | None = None) -> dict:
    """Experimento didático para o painel: evolução da probabilidade por iteração."""
    marcados = marcados or [n_itens // 3]
    n = _n_qubits(n_itens)
    otimo = int(math.floor(math.pi / 4 * math.sqrt(2 ** n / len(marcados))))
    curva = grover(n_itens, marcados, iteracoes=max(otimo * 2 + 1, 4))["historico_sucesso"]
    final = grover(n_itens, marcados)
    return {"qubits": n, "N": 2 ** n, "marcados": marcados, "iteracoes_otimas": otimo,
            "curva_sucesso": [round(c, 4) for c in curva],
            "probabilidades": [round(float(p), 4) for p in final["probabilidades"]],
            "consultas_classicas_media": round((2 ** n + 1) / 2, 1)}


def circuito_qiskit(n_qubits: int, marcados: list[int]):  # pragma: no cover - opcional
    """Mesmo algoritmo como circuito Qiskit (pip install qiskit) — para rodar em hardware IBM."""
    from qiskit import QuantumCircuit
    qc = QuantumCircuit(n_qubits)
    qc.h(range(n_qubits))
    iters = max(1, int(math.floor(math.pi / 4 * math.sqrt(2 ** n_qubits / max(1, len(marcados))))))
    for _ in range(iters):
        for m in marcados:                                    # oráculo de fase
            bits = format(m, f"0{n_qubits}b")[::-1]
            for q, b in enumerate(bits):
                if b == "0":
                    qc.x(q)
            qc.h(n_qubits - 1); qc.mcx(list(range(n_qubits - 1)), n_qubits - 1); qc.h(n_qubits - 1)
            for q, b in enumerate(bits):
                if b == "0":
                    qc.x(q)
        qc.h(range(n_qubits)); qc.x(range(n_qubits))          # difusor
        qc.h(n_qubits - 1); qc.mcx(list(range(n_qubits - 1)), n_qubits - 1); qc.h(n_qubits - 1)
        qc.x(range(n_qubits)); qc.h(range(n_qubits))
    qc.measure_all()
    return qc
