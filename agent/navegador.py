"""
Camada de navegação (o "browser" do agente).

- Baixa páginas com requests (timeout, limite de tamanho, User-Agent próprio)
- Respeita robots.txt
- Bloqueia endereços internos/privados (proteção contra SSRF)
- Extrai título, texto visível e links com BeautifulSoup
- Modo DEMO: um mini-site embutido, para apresentar o agente sem internet
"""
from __future__ import annotations

import ipaddress
import re
import socket
from dataclasses import dataclass, field
from urllib import robotparser
from urllib.parse import urljoin, urlparse, urldefrag

import requests
from bs4 import BeautifulSoup

USER_AGENT = "InforpopAgenteNavegador/1.0 (+https://www.inforpop.com)"
TIMEOUT = 8
MAX_BYTES = 1_500_000


@dataclass
class Pagina:
    url: str
    titulo: str = ""
    texto: str = ""
    links: list[tuple[str, str]] = field(default_factory=list)  # (url, texto do link)
    status: int = 0
    erro: str = ""


# --------------------------------------------------------------------------- #
# Mini-site de demonstração (funciona offline)
# --------------------------------------------------------------------------- #
DEMO_BASE = "demo://inforpop/"
DEMO_SITE = {
    "index": ("Inforpop — Início",
              "Bem-vindo ao site da Inforpop. Desenvolvimento de software desde 1987, "
              "ciência de dados e inteligência artificial.",
              [("servicos", "Serviços"), ("projetos", "Projetos"), ("blog", "Blog"), ("contato", "Contato")]),
    "servicos": ("Serviços",
                 "Oferecemos desenvolvimento web em Python e Flask, dashboards, ciência de dados, "
                 "agentes de IA, RAG para documentos e computação quântica aplicada.",
                 [("index", "Início"), ("precos", "Preços"), ("projetos", "Projetos")]),
    "precos": ("Preços",
               "Consultoria em agentes de IA a partir de R$ 150 por hora. Projetos de dashboard Flask "
               "com implantação no Heroku sob orçamento. Primeira conversa gratuita pelo WhatsApp.",
               [("servicos", "Serviços"), ("contato", "Contato")]),
    "projetos": ("Projetos",
                 "Agente de e-mail, agente de vendas, agente multimodal, agente de pesquisa, agente RAG, "
                 "sistema multiagente e agora o agente navegador.",
                 [("agente-navegador", "Agente navegador"), ("blog", "Blog"), ("index", "Início")]),
    "agente-navegador": ("Agente navegador",
                         "O agente navegador recebe um objetivo, visita páginas, escolhe os links mais "
                         "promissores e extrai a resposta. Na aba quântica, a escolha do próximo link usa "
                         "o algoritmo de Grover simulado.",
                         [("projetos", "Projetos"), ("blog", "Blog")]),
    "blog": ("Blog",
             "Artigos sobre os 40 anos da Tecnologia da Informação, Actor-Critic, Deep Q-Network, "
             "Policy Gradient e PCA.",
             [("index", "Início"), ("projetos", "Projetos")]),
    "contato": ("Contato",
                "WhatsApp 55 21 99961-8643, e-mail inforpop@hotmail.com, site www.inforpop.com.",
                [("index", "Início"), ("precos", "Preços")]),
}


def _demo(url: str) -> Pagina:
    chave = url.replace(DEMO_BASE, "").strip("/") or "index"
    if chave not in DEMO_SITE:
        return Pagina(url=url, status=404, erro="Página não encontrada no site de demonstração")
    titulo, texto, links = DEMO_SITE[chave]
    return Pagina(url=url, titulo=titulo, texto=texto, status=200,
                  links=[(DEMO_BASE + k, t) for k, t in links])


# --------------------------------------------------------------------------- #
# Segurança
# --------------------------------------------------------------------------- #
def url_segura(url: str) -> tuple[bool, str]:
    p = urlparse(url)
    if p.scheme not in ("http", "https"):
        return False, "Somente http e https são permitidos"
    if not p.hostname:
        return False, "URL sem domínio"
    try:
        infos = socket.getaddrinfo(p.hostname, None)
    except socket.gaierror:
        return False, "Domínio não encontrado"
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            return False, "Endereços internos não são permitidos"
    return True, ""


class Navegador:
    """Navegador HTTP simples, educado e seguro."""

    def __init__(self):
        self.sessao = requests.Session()
        self.sessao.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8"})
        self._robots: dict[str, robotparser.RobotFileParser | None] = {}

    def _pode(self, url: str) -> bool:
        p = urlparse(url)
        base = f"{p.scheme}://{p.netloc}"
        if base not in self._robots:
            rp = robotparser.RobotFileParser()
            try:
                r = self.sessao.get(base + "/robots.txt", timeout=TIMEOUT)
                rp.parse(r.text.splitlines() if r.status_code == 200 else [])
                self._robots[base] = rp
            except requests.RequestException:
                self._robots[base] = None
        rp = self._robots[base]
        return True if rp is None else rp.can_fetch(USER_AGENT, url)

    def abrir(self, url: str) -> Pagina:
        if url.startswith(DEMO_BASE):
            return _demo(url)
        ok, motivo = url_segura(url)
        if not ok:
            return Pagina(url=url, erro=motivo)
        if not self._pode(url):
            return Pagina(url=url, erro="Bloqueado pelo robots.txt do site")
        try:
            r = self.sessao.get(url, timeout=TIMEOUT, stream=True, allow_redirects=True)
            conteudo = r.raw.read(MAX_BYTES, decode_content=True)
            tipo = r.headers.get("Content-Type", "")
            if "html" not in tipo:
                return Pagina(url=r.url, status=r.status_code, erro=f"Conteúdo não-HTML ({tipo or 'desconhecido'})")
            return self._extrair(r.url, conteudo, r.status_code, r.encoding)
        except requests.RequestException as e:
            return Pagina(url=url, erro=f"Falha de rede: {e.__class__.__name__}")

    @staticmethod
    def _extrair(url: str, html: bytes, status: int, encoding: str | None) -> Pagina:
        sopa = BeautifulSoup(html, "html.parser", from_encoding=encoding)
        for tag in sopa(["script", "style", "noscript", "svg", "header", "footer", "nav", "form"]):
            tag.decompose()
        titulo = (sopa.title.string or "").strip() if sopa.title else ""
        texto = re.sub(r"\s+", " ", sopa.get_text(" ")).strip()
        links, vistos = [], set()
        for a in BeautifulSoup(html, "html.parser").find_all("a", href=True):
            destino, _ = urldefrag(urljoin(url, a["href"]))
            if destino.startswith(("http://", "https://")) and destino not in vistos:
                vistos.add(destino)
                links.append((destino, a.get_text(" ", strip=True)[:120]))
        return Pagina(url=url, titulo=titulo, texto=texto[:20000], links=links[:200], status=status)
