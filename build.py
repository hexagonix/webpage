#!/usr/bin/env python3
# Gera o site do Hexagonix em dist/ a partir do repositório Doc.
# Sem --doc, clona o ramo main do Doc em .cache/Doc.
#
# Copyright (c) 2015-2026 Felipe Miguel Nery Lunkes, BSD-3-Clause

import argparse
import html
import json
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

from PIL import Image

RAIZ = Path(__file__).resolve().parent
SAIDA = RAIZ / "dist"
DOC_REMOTO = "https://github.com/hexagonix/Doc.git"
DOMINIO = "https://hx.lunx.me/"

# Área da tela do sistema dentro das capturas, sem a janela do QEMU
RECORTE_CAPTURA = (26, 86, 826, 686)
TOTAL_CAPTURAS = 10

IDIOMAS = {
    "en": {
        "pasta": "",
        "html_lang": "en",
        "og_locale": "en_US",
        "outro": "pt",
        "rotulo_outro": "PT",
        "pular": "Skip to content",
        "menu": [
            ("index.html", "Home"),
            ("about.html", "About"),
            ("features.html", "Features"),
            ("releases.html", "Releases"),
            ("gallery.html", "Gallery"),
            ("download.html", "Download"),
            ("contribute.html", "Contribute"),
        ],
        "meses": ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                  "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
        "data": "{mes} {dia}, {ano}",
        "lancado": "Released",
        "build": "Build",
        "commit": "Commit",
        "abas_lancamentos": [
            ("releases.html", "Supported"),
            ("projects.html", "Projects"),
            ("discontinued.html", "Discontinued"),
        ],
        "secoes_rel": ["Supported versions", "Development versions",
                       "Discontinued versions"],
        "descontinuadas_wrapper": "Discontinued versions of Hexagonix",
        "fonte_rel": "Generated from the release notes in the",
        "repo_doc": "Doc repository",
    },
    "pt": {
        "pasta": "pt/",
        "html_lang": "pt-BR",
        "og_locale": "pt_BR",
        "outro": "en",
        "rotulo_outro": "EN",
        "pular": "Pular para o conteúdo",
        "menu": [
            ("index.html", "Início"),
            ("about.html", "Sobre"),
            ("features.html", "Características"),
            ("releases.html", "Lançamentos"),
            ("gallery.html", "Galeria"),
            ("download.html", "Download"),
            ("contribute.html", "Contribuir"),
        ],
        "meses": ["jan.", "fev.", "mar.", "abr.", "mai.", "jun.",
                  "jul.", "ago.", "set.", "out.", "nov.", "dez."],
        "data": "{dia} {mes} {ano}",
        "lancado": "Lançado em",
        "build": "Build",
        "commit": "Commit",
        "abas_lancamentos": [
            ("releases.html", "Suportadas"),
            ("projects.html", "Projetos"),
            ("discontinued.html", "Descontinuadas"),
        ],
        "secoes_rel": ["Versões suportadas", "Versões de desenvolvimento",
                       "Versões descontinuadas"],
        "descontinuadas_wrapper": "Versões descontinuadas do Hexagonix",
        "fonte_rel": "Gerado a partir do anúncio de versões no",
        "repo_doc": "repositório Doc",
    },
}

# Páginas comuns aos dois idiomas, com título e descrição em cada um
PAGINAS = {
    "index.html": {
        "en": ("Hexagonix · A Unix-like operating system in x86 Assembly",
               "Hexagonix is a 32-bit Unix-like operating system written from scratch in x86 Assembly, built on the Hexagon kernel."),
        "pt": ("Hexagonix · Sistema operacional Unix-like em Assembly x86",
               "O Hexagonix é um sistema operacional Unix-like de 32 bits escrito do zero em Assembly x86, sobre o kernel Hexagon."),
    },
    "about.html": {
        "en": ("About · Hexagonix", "The history, components and inspirations of Hexagonix."),
        "pt": ("Sobre · Hexagonix", "A história, os componentes e as inspirações do Hexagonix."),
    },
    "features.html": {
        "en": ("Features · Hexagonix", "What the Hexagon kernel and the Hexagonix userland can do."),
        "pt": ("Características · Hexagonix", "O que o kernel Hexagon e o ambiente do Hexagonix oferecem."),
    },
    "gallery.html": {
        "en": ("Gallery · Hexagonix", "Screenshots of Hexagonix running in a virtual machine."),
        "pt": ("Galeria · Hexagonix", "Capturas de tela do Hexagonix em execução."),
    },
    "contribute.html": {
        "en": ("Contribute · Hexagonix", "How to contribute to Hexagonix: references, testing, the use of AI and what is not accepted."),
        "pt": ("Contribuir · Hexagonix", "Como contribuir com o Hexagonix: referências, testes, uso de IA e o que não é aceito."),
    },
    "download.html": {
        "en": ("Download · Hexagonix", "Get Hexagonix and run it in QEMU, VirtualBox or on a real machine."),
        "pt": ("Download · Hexagonix", "Baixe o Hexagonix e rode no QEMU, no VirtualBox ou em uma máquina real."),
    },
}

PAGINAS_REL = {
    "releases.html": {
        "en": ("Releases · Hexagonix", "Supported versions of Hexagonix and their changelog."),
        "pt": ("Lançamentos · Hexagonix", "Versões suportadas do Hexagonix e seus changelogs."),
    },
    "projects.html": {
        "en": ("Projects · Hexagonix", "Development projects that became Hexagonix releases."),
        "pt": ("Projetos · Hexagonix", "Projetos de desenvolvimento que deram origem às versões do Hexagonix."),
    },
    "discontinued.html": {
        "en": ("Discontinued versions · Hexagonix", "Older Hexagonix releases that no longer receive support."),
        "pt": ("Versões descontinuadas · Hexagonix", "Versões antigas do Hexagonix que não recebem mais suporte."),
    },
}


# Doc

def obter_doc(caminho, atualizar):
    if caminho:
        doc = Path(caminho).resolve()
        if not (doc / "Hexagonix" / "REL.pt.md").exists():
            sys.exit(f"{doc} não parece ser o repositório Doc")
        return doc

    doc = RAIZ / ".cache" / "Doc"
    if not doc.exists():
        doc.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "--depth", "1", "--branch", "main",
                        DOC_REMOTO, str(doc)], check=True)
    elif atualizar:
        subprocess.run(["git", "-C", str(doc), "pull", "--ff-only"], check=True)
    return doc


# Markdown do Doc, só o subconjunto que REL.md e CONTRIBUTING.md usam

def link_doc(destino):
    if re.match(r"^([a-z]+:|#)", destino):
        return destino
    return "https://github.com/hexagonix/Doc/blob/main/" + destino


def inline(texto):
    texto = html.escape(texto, quote=False)
    texto = texto.replace(":construction:", "⚠").replace(":heart:", "♥")
    # Trechos de código saem antes, para o * dentro deles não virar ênfase
    codigos = []
    def guardar(m):
        codigos.append(m.group(1))
        return f"\x00{len(codigos) - 1}\x00"
    texto = re.sub(r"`([^`]+)`", guardar, texto)
    texto = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", texto)
    texto = re.sub(r"(?<![\w*])\*([^*\s][^*]*)\*(?![\w*])", r"<em>\1</em>", texto)
    texto = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)",
                   lambda m: f'<a href="{link_doc(m.group(2))}">{m.group(1)}</a>', texto)
    return re.sub(r"\x00(\d+)\x00", lambda m: f"<code>{codigos[int(m.group(1))]}</code>", texto)


LISTA = re.compile(r"^(\s*)[-*] (?:\[[ x]\] )?(.*)$")


def markdown(linhas):
    saida = []
    paragrafo = []
    pilha = []  # níveis de recuo das listas abertas

    def fechar_paragrafo():
        if paragrafo:
            saida.append("<p>" + inline(" ".join(paragrafo)) + "</p>")
            paragrafo.clear()

    def fechar_listas(ate=-1):
        while pilha and pilha[-1] > ate:
            pilha.pop()
            saida.append("</li></ul>")

    codigo = None
    for linha in linhas:
        if linha.startswith("```"):
            fechar_paragrafo()
            fechar_listas()
            if codigo is None:
                codigo = []
            else:
                saida.append("<pre><code>" + html.escape("\n".join(codigo), quote=False) + "</code></pre>")
                codigo = None
            continue
        if codigo is not None:
            codigo.append(linha)
            continue
        if not linha.strip():
            fechar_paragrafo()
            continue
        if linha.startswith("### "):
            fechar_paragrafo()
            fechar_listas()
            titulo = linha[4:].strip()
            saida.append(f'<h2 id="{ancora(titulo)}">{inline(titulo)}</h2>')
            continue
        item = LISTA.match(linha)
        if item:
            fechar_paragrafo()
            recuo = len(item.group(1).expandtabs(2))
            if pilha and recuo > pilha[-1]:
                pilha.append(recuo)
                saida.append("<ul><li>")
            else:
                fechar_listas(recuo)
                if pilha and pilha[-1] == recuo:
                    saida.append("</li><li>")
                else:
                    pilha.append(recuo)
                    saida.append("<ul><li>")
            saida.append(inline(item.group(2)))
            continue
        if pilha and linha.startswith(" "):
            saida.append(" " + inline(linha.strip()))
            continue
        fechar_listas()
        if linha.startswith(">"):
            fechar_paragrafo()
            saida.append('<p class="aviso">' + inline(linha.lstrip("> ").strip()) + "</p>")
            continue
        paragrafo.append(linha.strip())

    fechar_paragrafo()
    fechar_listas()
    return "\n".join(saida)


# Estrutura do REL.md: seções "## " com blocos <details> aninhados

RUIDO = re.compile(r"^\s*(<div[^>]*>|</div>|<br>|<summary.*|<img .*|<!--.*-->|<p[^>]*>|</p>)\s*$")
DATA = re.compile(r"(?:\*\*)?(?:Data de lançamento|Release date)(?:\*\*)?:\s*(\d{2})/(\d{2})/(\d{4})")
BUILD = re.compile(r"\*\*BuildId[^*]*\*\*:\s*([0-9a-f-]+)")
COMMIT = re.compile(r"\*\*Commit\*\*:\s*\[([0-9a-f]+)\]\(([^)]+)\)")


class Bloco:
    def __init__(self, titulo):
        self.titulo = titulo
        self.linhas = []
        self.filhos = []


def ler_rel(arquivo):
    secoes = []
    pilha = None
    for linha in arquivo.read_text(encoding="utf-8").splitlines():
        if linha.startswith("## "):
            raiz = Bloco(linha[3:].strip())
            secoes.append(raiz)
            pilha = [raiz]
            continue
        if pilha is None:
            continue
        aberto = re.match(r'\s*<details title="([^"]+)"', linha)
        if aberto:
            novo = Bloco(aberto.group(1))
            pilha[-1].filhos.append(novo)
            pilha.append(novo)
            continue
        if linha.strip() == "</details>":
            if len(pilha) > 1:
                pilha.pop()
            continue
        if RUIDO.match(linha):
            continue
        pilha[-1].linhas.append(linha.replace("<br>", ""))
    return secoes


def metadados(bloco):
    meta = {}
    restantes = []
    for linha in bloco.linhas:
        if m := DATA.search(linha):
            meta["data"] = (int(m.group(1)), int(m.group(2)), int(m.group(3)))
            continue
        if m := BUILD.search(linha):
            meta["build"] = m.group(1)
            continue
        if m := COMMIT.search(linha):
            meta["commit"] = (m.group(1), m.group(2))
            continue
        restantes.append(linha)
    return meta, restantes


def formatar_data(data, idioma):
    dia, mes, ano = data
    cfg = IDIOMAS[idioma]
    return cfg["data"].format(dia=dia, mes=cfg["meses"][mes - 1], ano=ano)


def ancora(texto):
    texto = texto.lower()
    for de, para in (("áàâã", "a"), ("éê", "e"), ("í", "i"), ("óôõ", "o"), ("ú", "u"), ("ç", "c")):
        for c in de:
            texto = texto.replace(c, para)
    return re.sub(r"[^a-z0-9]+", "-", texto).strip("-")


def render_bloco(bloco, gemeo, idioma, nivel=0):
    # As datas vêm do bloco em português, que usa sempre dia/mês/ano
    meta, linhas = metadados(bloco)
    meta_pt, _ = metadados(gemeo)
    if "data" in meta_pt:
        meta["data"] = meta_pt["data"]
    cfg = IDIOMAS[idioma]

    titulo = re.sub(r"\s*\((?:\d{4}-\d{4})\)\s*", " ", bloco.titulo).strip()
    selos = []
    if "data" in meta:
        ano, mes, dia = meta["data"][2], meta["data"][1], meta["data"][0]
        selos.append(f'<time datetime="{ano:04d}-{mes:02d}-{dia:02d}">{cfg["lancado"]} {formatar_data(meta["data"], idioma)}</time>')
    if "commit" in meta:
        selos.append(f'<a href="{meta["commit"][1]}">{cfg["commit"]} {meta["commit"][0]}</a>')
    if "build" in meta:
        selos.append(f'<span>{cfg["build"]} {meta["build"][:8]}</span>')

    corpo = markdown(linhas)
    filhos = "\n".join(render_bloco(f, g, idioma, nivel + 1)
                       for f, g in zip(bloco.filhos, gemeo.filhos))

    classe = "versao" if nivel == 0 else "versao sub"
    return (f'<details class="{classe}" id="{ancora(titulo)}">\n'
            f'<summary><span class="nome">{html.escape(titulo)}</span>'
            + (f'<span class="selos">{"".join(selos)}</span>' if selos else "")
            + "</summary>\n"
            f'<div class="changelog">\n{corpo}\n{filhos}\n</div>\n</details>')


def blocos_da_secao(secao, gemeo, idioma):
    # Desfaz o bloco que só agrupa as versões descontinuadas
    pares = list(zip(secao.filhos, gemeo.filhos))
    while len(pares) == 1 and not any(l.strip() for l in pares[0][0].linhas):
        pares = list(zip(pares[0][0].filhos, pares[0][1].filhos))
    return pares


def gerar_lancamentos(doc, idioma):
    rel = ler_rel(doc / "Hexagonix" / f"REL.{idioma}.md")
    rel_pt = ler_rel(doc / "Hexagonix" / "REL.pt.md")
    if len(rel) != 3 or len(rel_pt) != 3:
        sys.exit(f"REL.{idioma}.md mudou de estrutura: esperava 3 seções")

    paginas = {}
    for i, nome in enumerate(("releases.html", "projects.html", "discontinued.html")):
        secao, gemeo = rel[i], rel_pt[i]
        intro = markdown(secao.linhas)
        pares = blocos_da_secao(secao, gemeo, idioma)
        blocos = "\n".join(render_bloco(b, g, idioma) for b, g in pares)
        paginas[nome] = (intro, blocos)

    # Versão mais recente, para a página inicial
    atual, atual_pt = rel[0].filhos[0], rel_pt[0].filhos[0]
    meta, _ = metadados(atual_pt)
    # Os itens de primeiro nível do changelog são os componentes que mudaram
    componentes = [re.sub(r":\s*$", "", m.group(1)) for linha in metadados(atual)[1]
                   if (m := re.match(r"^[-*] (.+)$", linha))]
    # O primeiro parágrafo do anúncio resume a versão
    resumo = next((l.strip() for l in metadados(atual)[1]
                   if l.strip() and not re.match(r"^\s*([-*>]|\*\*)", l)), "")
    ultimo = {
        "nome": atual.titulo,
        "resumo": inline(re.sub(r"\s*(Veja abaixo|See below).*$", "", resumo)),
        "data": formatar_data(meta["data"], idioma) if "data" in meta else "",
        "ancora": ancora(atual.titulo),
        "componentes": "\n".join(f"<li>{inline(c)}</li>" for c in componentes),
    }
    return paginas, ultimo


# Contribuidores, a partir do CREDITS do Doc (campos N, E, W e D)

ROTULOS_SITE = {"github.com": "GitHub", "linkedin.com": "LinkedIn", "twitter.com": "Twitter", "x.com": "X"}


def ler_creditos(doc):
    pessoas = []
    for linha in (doc / "CREDITS").read_text(encoding="utf-8").splitlines():
        m = re.match(r"^([NEWD]):\s*(.*)$", linha)
        if not m:
            continue
        campo, valor = m.groups()
        if campo == "N":
            pessoas.append({"nome": valor.strip(), "sites": [], "descricao": []})
        elif pessoas and campo in "WD":
            chave = "sites" if campo == "W" else "descricao"
            pessoas[-1][chave] += [v.strip() for v in valor.split(";") if v.strip()]
    return pessoas


def rotulo_site(url):
    dominio = re.sub(r"^https?://(www\.)?", "", url).split("/")[0]
    return ROTULOS_SITE.get(dominio, dominio)


def baixar_avatar(pessoa, destino):
    # A foto vem do GitHub listado em W. Sem rede ou sem GitHub, fica sem foto.
    github = next((s for s in pessoa["sites"] if "github.com/" in s), None)
    if not github:
        return None
    usuario = github.rstrip("/").split("/")[-1]
    arquivo = destino / f"{usuario}.png"
    try:
        with urllib.request.urlopen(f"https://github.com/{usuario}.png?size=160", timeout=15) as resposta:
            arquivo.write_bytes(resposta.read())
    except OSError:
        return None
    return arquivo.name


def gerar_contribuidores(doc):
    destino = SAIDA / "assets" / "img" / "pessoas"
    destino.mkdir(parents=True, exist_ok=True)
    cartoes = []
    for pessoa in ler_creditos(doc):
        avatar = baixar_avatar(pessoa, destino)
        foto = (f'<img src="{{{{root}}}}assets/img/pessoas/{avatar}" alt="" width="72" height="72">'
                if avatar else '<span class="sem-foto"></span>')
        etiquetas = "".join(f"<li>{html.escape(d)}</li>" for d in pessoa["descricao"])
        links = " · ".join(f'<a href="{html.escape(s)}">{rotulo_site(s)}</a>' for s in pessoa["sites"])
        cartoes.append(f'<article class="pessoa">{foto}<div><h3>{html.escape(pessoa["nome"])}</h3>'
                       f'<ul class="etiquetas">{etiquetas}</ul><p>{links}</p></div></article>')
    return '<div class="pessoas">\n' + "\n".join(cartoes) + "\n</div>"


# Página Contribuir, a partir do CONTRIBUTING.md do Doc

SECOES_CONTRIBUIR = {"en": "## :uk: English", "pt": "## :brazil: Português (Brasil)"}


def gerar_contribuir(doc, idioma):
    texto = (doc / "CONTRIBUTING.md").read_text(encoding="utf-8")
    if SECOES_CONTRIBUIR[idioma] not in texto:
        sys.exit(f"CONTRIBUTING.md sem a seção {SECOES_CONTRIBUIR[idioma]}")
    secao = texto.split(SECOES_CONTRIBUIR[idioma], 1)[1]
    secao = secao.split("</table>", 1)[1].split("<!-- Vai funcionar como <hr> -->", 1)[0]
    linhas = [l for l in secao.splitlines() if not RUIDO.match(l)]
    return markdown(linhas)


# Tamanho das imagens do lançamento mais recente, pela API do GitHub

def tamanhos_imagens():
    url = "https://api.github.com/repos/hexagonix/hexagonix/releases/latest"
    try:
        with urllib.request.urlopen(url, timeout=15) as resposta:
            arquivos = json.load(resposta)["assets"]
    except (OSError, ValueError, KeyError):
        return {}
    return {a["name"]: f"{max(1, round(a['size'] / 1048576))} MB" for a in arquivos}


# Imagens derivadas do Doc

def copiar_imagens(doc):
    img = doc / "Img"
    destino = SAIDA / "assets" / "img"
    (destino / "screens").mkdir(parents=True, exist_ok=True)

    for nome in ("banner.png", "hexagonix-logo-planet.svg", "hexagonix-logo-planet.png",
                 "hexagon-logo.svg", "hboot.png"):
        shutil.copy2(img / nome, destino / nome)

    # Logo sem o retângulo de fundo, para usar sobre a página
    planeta = (img / "hexagonix-logo-planet.svg").read_text(encoding="utf-8")
    planeta = re.sub(r'\s*<g [^>]*inkscape:label="fundo">.*?</g>', "", planeta, count=1, flags=re.S)
    (destino / "planet.svg").write_text(planeta, encoding="utf-8")

    # Fundo do topo da página: estrelas e planetas do banner
    banner = (img / "banner.svg").read_text(encoding="utf-8")
    camadas = []
    for camada in ("estrelas", "planetas"):
        m = re.search(r'(<g inkscape:groupmode="layer" inkscape:label="%s">.*?\n  </g>)' % camada, banner, re.S)
        if not m:
            sys.exit(f"camada {camada} não encontrada em banner.svg")
        camadas.append(m.group(1).replace(' inkscape:groupmode="layer"', "").replace("inkscape:label", "data-camada"))
    (destino / "ceu.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1500 500" preserveAspectRatio="xMidYMax slice">\n  '
        + "\n  ".join(camadas) + "\n</svg>\n", encoding="utf-8")

    for i in range(1, TOTAL_CAPTURAS + 1):
        origem = img / f"hexagonix-screenshot-{i}.png"
        captura = Image.open(origem).convert("RGB")
        if captura.size != (852, 715):
            sys.exit(f"{origem.name} mudou de tamanho, ajuste RECORTE_CAPTURA")
        captura.crop(RECORTE_CAPTURA).save(destino / "screens" / f"screen-{i:02d}.png", optimize=True)


# Páginas

def menu(idioma, atual):
    itens = []
    for arquivo, rotulo in IDIOMAS[idioma]["menu"]:
        ativo = atual == arquivo or (arquivo == "releases.html" and atual in PAGINAS_REL)
        marca = ' aria-current="page"' if ativo else ""
        itens.append(f'<a href="{arquivo}"{marca}>{rotulo}</a>')
    return "\n        ".join(itens)


def abas_lancamentos(idioma, atual):
    itens = []
    for arquivo, rotulo in IDIOMAS[idioma]["abas_lancamentos"]:
        marca = ' aria-current="page"' if arquivo == atual else ""
        itens.append(f'<a href="{arquivo}"{marca}>{rotulo}</a>')
    return "\n      ".join(itens)


def preencher(modelo, valores):
    def troca(m):
        chave = m.group(1)
        if chave not in valores:
            sys.exit(f"marcador {{{{{chave}}}}} sem valor")
        return valores[chave]
    return re.sub(r"\{\{(\w+)\}\}", troca, modelo)


def escrever_pagina(idioma, arquivo, titulo, descricao, corpo, extras):
    cfg = IDIOMAS[idioma]
    outro = IDIOMAS[cfg["outro"]]
    raiz = "../" if cfg["pasta"] else ""
    caminho = "" if arquivo == "index.html" else arquivo
    base = (RAIZ / "templates" / "base.html").read_text(encoding="utf-8")

    valores = {
        "lang": cfg["html_lang"],
        "og_locale": cfg["og_locale"],
        "title": html.escape(titulo),
        "description": html.escape(descricao),
        "canonical": DOMINIO + cfg["pasta"] + caminho,
        "url_en": DOMINIO + caminho,
        "url_pt": DOMINIO + "pt/" + caminho,
        "dominio": DOMINIO,
        "root": raiz,
        "pular": cfg["pular"],
        "menu": menu(idioma, arquivo),
        "outro_href": ("../" if cfg["pasta"] else "pt/") + arquivo,
        "outro_lang": outro["html_lang"],
        "outro_rotulo": cfg["rotulo_outro"],
    }
    valores.update(extras)
    valores["body"] = preencher(corpo, valores)
    destino = SAIDA / cfg["pasta"] / arquivo
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(preencher(base, valores), encoding="utf-8")


def gerar(doc):
    if SAIDA.exists():
        shutil.rmtree(SAIDA)
    shutil.copytree(RAIZ / "static", SAIDA / "assets")
    copiar_imagens(doc)
    contribuidores = gerar_contribuidores(doc)
    tamanhos = tamanhos_imagens()
    shutil.copy2(RAIZ / "CNAME", SAIDA / "CNAME")

    for idioma, cfg in IDIOMAS.items():
        lancamentos, ultimo = gerar_lancamentos(doc, idioma)
        extras = {
            "ultimo_nome": html.escape(ultimo["nome"]),
            "ultimo_data": ultimo["data"],
            "ultimo_ancora": ultimo["ancora"],
            "ultimo_componentes": ultimo["componentes"],
            "ultimo_resumo": ultimo["resumo"],
            "tamanho_img": tamanhos.get("hexagonix.img", ""),
            "tamanho_vdi": tamanhos.get("hexagonix.vdi", ""),
            "contribuir": gerar_contribuir(doc, idioma),
            "contribuidores": contribuidores.replace("{{root}}", "../" if cfg["pasta"] else ""),
        }

        for arquivo, textos in PAGINAS.items():
            corpo = (RAIZ / "templates" / idioma / arquivo).read_text(encoding="utf-8")
            escrever_pagina(idioma, arquivo, *textos[idioma], corpo, extras)

        modelo = (RAIZ / "templates" / idioma / "releases.html").read_text(encoding="utf-8")
        for i, (arquivo, textos) in enumerate(PAGINAS_REL.items()):
            intro, blocos = lancamentos[arquivo]
            escrever_pagina(idioma, arquivo, *textos[idioma], modelo, {
                **extras,
                "abas": abas_lancamentos(idioma, arquivo),
                "secao_titulo": cfg["secoes_rel"][i],
                "secao_intro": intro,
                "secao_blocos": blocos,
                "fonte_rel": cfg["fonte_rel"],
                "repo_doc": cfg["repo_doc"],
                "rel_link": f"https://github.com/hexagonix/Doc/blob/main/Hexagonix/REL.{idioma}.md",
            })


def main():
    args = argparse.ArgumentParser(description="Gera o site do Hexagonix em dist/")
    args.add_argument("--doc", help="caminho para uma cópia do repositório Doc")
    args.add_argument("--atualizar", action="store_true", help="atualiza a cópia em .cache/Doc")
    opcoes = args.parse_args()

    doc = obter_doc(opcoes.doc, opcoes.atualizar)
    gerar(doc)
    print(f"Site gerado em {SAIDA}")


if __name__ == "__main__":
    main()
