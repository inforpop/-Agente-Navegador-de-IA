# 🌐 Agente Navegador de IA — Python · Flask · Clássica e Quântica

📞 Meus Contatos: [www.inforpop.com](https://www.inforpop.com)
📱 WhatsApp: [55 21 99961-8643](https://wa.me/5521999618643)
✉️ Email: inforpop@hotmail.com
🔗 LinkedIn: [Pedro Paulo Ribeiro](https://www.linkedin.com/in/pedro-paulo-ribeiro-pcd-1451498/) (https://www.linkedin.com/in/pedro-paulo-ribeiro-pcd-1451498/)

![Qualidade · Agilidade · Simplicidade — Diploma em Ciência de Dados](static/img/diploma.png)

---

## O que é

Um **agente de IA que navega na web sozinho**. Você informa um **objetivo** ("Quanto custa a consultoria?")
e uma **URL inicial**; o agente repete o ciclo **PERCEBER → PENSAR → AGIR**:

1. **Perceber**: abre a página e lê o título, o texto e os links
2. **Pensar**: pontua a página e cada link pela relevância ao objetivo (BM25 simplificado)
3. **Agir**: escolhe o próximo link e continua, até achar evidência forte ou atingir o limite de páginas

No fim, reúne os trechos mais relevantes e redige a resposta, com **Claude (API Anthropic)** se a variável
`ANTHROPIC_API_KEY` estiver configurada, ou de forma **extrativa** (sem custo) se não estiver.

## As duas abas do dashboard

| | 🖥️ Computação Clássica | ⚛️ Computação Quântica |
|---|---|---|
| Escolha do próximo link | Best-first guloso (o link de maior pontuação) | **Algoritmo de Grover** simulado + medição |
| Consultas ao oráculo | O(N): avalia todos os candidatos | O(√N): ≈ π/4·√(N/M) iterações |
| Natureza | Determinística | Probabilística (a medição pode explorar outro link) |
| Extra | Gráfico de relevância por passo | Distribuição medida + **Laboratório de Grover** |

O simulador quântico é um vetor de estado exato em NumPy (leve para o Heroku). A função
`circuito_qiskit()` em `agent/quantico.py` monta o mesmo circuito no Qiskit para rodar em hardware IBM.

## Segurança

- Só `http`/`https`; endereços internos e privados são bloqueados (proteção contra SSRF)
- Respeita o `robots.txt` de cada site e se identifica com um User-Agent próprio
- Tempo limite de 8 s e no máximo 1,5 MB por página; no máximo 20 páginas por execução

## Site de demonstração

Deixe a URL em branco para usar um mini-site embutido (`demo://inforpop/`). Ele funciona sem internet,
ideal para apresentações. Exemplos de objetivos: *preços*, *contato*, *agente navegador*, *blog*.

## Estrutura

```
agente-navegador-ia/
├── app.py                 # Flask: rotas e API
├── agent/
│   ├── navegador.py       # "browser": download, robots.txt, SSRF, extração, site demo
│   ├── agente.py          # ciclo perceber→pensar→agir, relevância, resposta (Claude/extrativa)
│   └── quantico.py        # Grover (NumPy) + circuito Qiskit opcional
├── templates/index.html   # dashboard com as duas abas
├── static/                # imagem do cabeçalho e Chart.js local
├── tests/test_agente.py   # testes (pytest)
├── requirements.txt · Procfile · .python-version
```

## Rodar localmente

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
python app.py                   # abre em http://127.0.0.1:5000
pip install pytest && pytest -q # testes
```

## Implantação no Heroku

```bash
heroku login
git init && git add . && git commit -m "Agente navegador de IA"
heroku create agente-navegador-ia
heroku config:set ANTHROPIC_API_KEY=sua_chave      # opcional
git push heroku main
heroku open
```

## API

| Método | Rota | Corpo / parâmetros |
|---|---|---|
| POST | `/api/classico/navegar` | `{"objetivo": "...", "url": "...", "max_paginas": 6, "mesmo_dominio": true}` |
| POST | `/api/quantico/navegar` | igual ao anterior |
| GET | `/api/quantico/grover?n=16` | experimento didático do Grover |
| GET | `/saude` | verificação de saúde |

---
© Pedro Paulo Ribeiro — Inforpop · Qualidade · Agilidade · Simplicidade
