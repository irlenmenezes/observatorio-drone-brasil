#!/usr/bin/env python3
"""
Monta a pagina do Observatorio do Drone no Brasil a partir de obs-drone.json.

Tudo e renderizado no build, nao no navegador: os graficos saem como SVG inline e
cada recorte tem tabela HTML de verdade. Isso e proposital. Grafico desenhado por
JavaScript nao e lido por LLM e vira uma pagina vazia para quem cita. Aqui o numero
esta no codigo-fonte, entao Google, Perplexity e ChatGPT leem sem executar nada.

Uso:  python obs_build.py    ->  ../../observatorio-drone/index.html
"""
import json
import math
import re
import os
import shutil
from pathlib import Path

BASE = Path(__file__).parent
DADOS = BASE / "obs-drone.json"
import obs_peso
try:  # cartão de compartilhamento e selo (20/11/2026); precisa de Playwright + Chrome
    import obs_card
except Exception:  # noqa: clone sem Playwright gera a página sem as imagens novas
    obs_card = None
# Saida: OBS_DESTINO, senao a pasta irma "observatorio-drone" (layout de producao),
# senao ./site (layout de um clone do repositorio)
_padrao = BASE.parent / "observatorio-drone"
DESTINO = Path(os.environ.get("OBS_DESTINO") or (_padrao if _padrao.exists() else BASE / "site"))
CANONICA = "https://irlenmenezes.com.br/observatorio-drone-brasil/"
REPO = "https://github.com/irlenmenezes/observatorio-drone-brasil"  # codigo, edicoes e checksums
DOI = "10.5281/zenodo.24311430"  # Zenodo, DOI de conceito (aponta sempre para a versao mais recente); 17/11/2026
DOI_URL = "https://doi.org/" + DOI
ICONE = "https://irlenmenezes.com.br/wp-content/uploads/2025/06/cropped-irlen_asterisco_aprimorado"  # o mesmo do site

d = obs_peso.normaliza(json.loads(DADOS.read_text(encoding="utf-8")))
META, RES = d["meta"], d["resumo"]
# comparacao entre as duas ultimas bases (obs_diff.py). Opcional: sem duas
# bases guardadas a secao "movimento" simplesmente nao entra.
DIFF_ARQ = BASE / "obs-diff.json"
DIFF = json.loads(DIFF_ARQ.read_text(encoding="utf-8")) if DIFF_ARQ.exists() else None
if DIFF and DIFF.get("base_atual") != META["data_base"]:
    DIFF = None  # diff velho nao pode descrever base nova
# Secao Agro (obs_agro.py, 14/11/2026): opcional. So entra com obs-agro.json da MESMA base ANAC
# da pagina; OBS_SEM_AGRO=1 (a rotina liga quando o download do MAPA falha) tira a secao.
AGRO_ARQ = BASE / "obs-agro.json"
AGRO = None
if AGRO_ARQ.exists() and not os.environ.get("OBS_SEM_AGRO"):
    AGRO = json.loads(AGRO_ARQ.read_text(encoding="utf-8"))
    if AGRO.get("meta", {}).get("base_anac") != META["data_base"]:
        AGRO = None  # agro de outra base nao descreve esta pagina
# edicoes anteriores guardadas (obs-drone-AAAA-MM-DD.json), para o arquivo de versoes
EDICOES = sorted(p.name[10:20] for p in BASE.glob("obs-drone-????-??-??.json")
                 if p.name[10:20] != META["data_base"])

MESES_PT = ["jan", "fev", "mar", "abr", "mai", "jun",
            "jul", "ago", "set", "out", "nov", "dez"]


def num(n) -> str:
    return f"{n:,}".replace(",", ".")


def pct(x, casas=1) -> str:
    return f"{x * 100:.{casas}f}".replace(".", ",") + "%"


def rotulo_mes(m: str, curto=False) -> str:
    a, mes = m.split("-")
    return f"{MESES_PT[int(mes) - 1]}/{a[2:] if curto else a}"


def data_br(iso: str) -> str:
    a, m, dia = iso.split("-")
    return f"{dia}/{m}/{a}"


def esc(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;"))


# ----------------------------------------------------------------- graficos
def escala(vmax, divisoes=4):
    """Passo e topo em numero redondo. Sem isso o eixo sai com tick tipo 4.875."""
    bruto = vmax / divisoes
    exp = 10 ** math.floor(math.log10(bruto))
    passo = next(m * exp for m in (1, 2, 2.5, 5, 10) if bruto <= m * exp)
    topo = passo * divisoes
    while topo < vmax:
        topo += passo
    return passo, topo


def colunas(dados, chave_x, chave_y, destaque=None, alt_texto="", parciais=(), nota_parcial=""):
    """Grafico de colunas em SVG. dados = lista de dicts."""
    W, H, PAD_L, PAD_R, PAD_T, EIXO = 900, 300, 54, 14, 26, 38
    plot_w, plot_h = W - PAD_L - PAD_R, H - PAD_T
    vmax = max(x[chave_y] for x in dados)
    passo, topo = escala(vmax)
    banda = plot_w / len(dados)
    larg = min(24, banda - 6)
    r = 4

    partes = [f'<svg viewBox="0 0 {W} {H + EIXO}" role="img" aria-label="{esc(alt_texto)}" '
              f'class="ch">']
    # grade: hairline solida, um passo fora da superficie
    for i in range(int(round(topo / passo)) + 1):
        v = passo * i
        y = PAD_T + plot_h - (v / topo) * plot_h
        partes.append(f'<line class="grid" x1="{PAD_L}" y1="{y:.1f}" x2="{W - PAD_R}" y2="{y:.1f}"/>')
        partes.append(f'<text class="tick" x="{PAD_L - 8}" y="{y + 4:.1f}" text-anchor="end">'
                      f'{num(int(v))}</text>')

    for i, item in enumerate(dados):
        v = item[chave_y]
        h = (v / topo) * plot_h
        x = PAD_L + i * banda + (banda - larg) / 2
        y = PAD_T + plot_h - h
        parcial = item[chave_x] in parciais
        # ênfase por opacidade, não por matiz novo: o pico se destaca sem inventar cor
        cls = ("bar parcial" if parcial else
               "bar destaque" if item[chave_x] == destaque else "bar")
        dica = (f'<title>{rotulo_mes(item[chave_x])}: {num(v)}'
                f'{" (mês incompleto)" if parcial else ""}</title>')
        # a area de hover cobre a banda inteira, nao so a barra fina
        alvo = (f'<rect class="hit" x="{PAD_L + i * banda:.1f}" y="{PAD_T}" '
                f'width="{banda:.1f}" height="{plot_h:.1f}"/>')
        if h < r:
            marca = (f'<rect class="{cls}" x="{x:.1f}" y="{y:.1f}" width="{larg:.1f}" '
                     f'height="{max(h, 1):.1f}"/>')
        else:
            marca = (f'<path class="{cls}" d="M{x:.1f} {PAD_T + plot_h:.1f} L{x:.1f} {y + r:.1f} '
                     f'Q{x:.1f} {y:.1f} {x + r:.1f} {y:.1f} L{x + larg - r:.1f} {y:.1f} '
                     f'Q{x + larg:.1f} {y:.1f} {x + larg:.1f} {y + r:.1f} '
                     f'L{x + larg:.1f} {PAD_T + plot_h:.1f} Z"/>')
        partes.append(f'<g class="col">{dica}{alvo}{marca}</g>')
        # rotulo direto so no pico: numero em toda barra vira ruido
        if item[chave_x] == destaque:
            partes.append(f'<text class="valor" x="{x + larg / 2:.1f}" y="{y - 7:.1f}" '
                          f'text-anchor="middle">{num(v)}</text>')
        # eixo x: rotula o suficiente para orientar, sem empilhar texto
        passo_rot = max(1, round(len(dados) / 9))
        if i % passo_rot == 0 or i == len(dados) - 1:
            partes.append(f'<text class="tick" x="{x + larg / 2:.1f}" y="{H + 18}" '
                          f'text-anchor="middle">{rotulo_mes(item[chave_x], True)}</text>')

    partes.append(f'<line class="eixo" x1="{PAD_L}" y1="{PAD_T + plot_h}" '
                  f'x2="{W - PAD_R}" y2="{PAD_T + plot_h}"/>')
    partes.append("</svg>")
    return "".join(partes)


def barras_h(itens, total_ref=None, cor="s1", limite=None, ranking=True, cores=None):
    """Barras horizontais em HTML: texto real, responsivo, sem clipping."""
    mostrados = itens[:limite] if limite else itens
    vmax = max(v for _, v in mostrados) or 1
    linhas = []
    for i, (rotulo, v) in enumerate(mostrados):
        share = f'<span class="sh">{pct(v / total_ref)}</span>' if total_ref else ""
        pos = f'<span class="bh-r">{i + 1:02d}</span>' if ranking else ""
        c = cores[i] if cores else cor
        # o atraso escalonado faz a lista "preencher" de cima para baixo
        atraso = f"--i:{min(i, 15)}"
        linhas.append(
            f'<div class="bh" style="{atraso}">'
            f'<div class="bh-l">{pos}<span>{esc(rotulo)}</span></div>'
            f'<div class="bh-t"><i class="{c}" style="--w:{v / vmax * 100:.2f}%"></i></div>'
            f'<div class="bh-v"><b>{num(v)}</b>{share}</div></div>')
    return '<div class="bhs">' + "".join(linhas) + "</div>"


def tabela(cabecalhos, linhas, resumo=None):
    ths = "".join(f"<th{' class=n' if i else ''}>{esc(c)}</th>" for i, c in enumerate(cabecalhos))
    trs = []
    for ln in linhas:
        tds = "".join(f"<td{' class=n' if i else ''}>{c}</td>" for i, c in enumerate(ln))
        trs.append(f"<tr>{tds}</tr>")
    cap = f"<caption>{esc(resumo)}</caption>" if resumo else ""
    return (f'<div class="tw"><table>{cap}<thead><tr>{ths}</tr></thead>'
            f'<tbody>{"".join(trs)}</tbody></table></div>')


_contador = [0]


def bloco(id_, titulo, chapeu, corpo, nota=None, tabela_html=None,
          rotulo_tab="Ver todos os dados", etiqueta=None):
    """Uma seção do relatório. A numeração editorial 01→10 dá sequência de leitura."""
    _contador[0] += 1
    n = (f'<div class="nota"><span class="nota-t">Como este número foi apurado</span>'
         f'<p>{nota}</p></div>') if nota else ""
    t = (f'<details><summary><span>{rotulo_tab}</span></summary>{tabela_html}</details>'
         ) if tabela_html else ""
    tag = f'<span class="sec-tag">{esc(etiqueta)}</span>' if etiqueta else ""
    planilha = {"crescimento": "serie-mensal", "vencimentos": "vencimentos", "estados": "empresas-por-uf",
                "modelos": "modelos", "fabricantes": "fabricantes", "atividade": "ramos", "peso": "peso",
                "agro-estados": "agro-estados", "agro-municipios": "agro-municipios"}.get(id_)
    recursos = (f'<p class="sec-recursos"><a href="csv/{planilha}.csv" download>Baixar tabela (CSV)</a>'
                ' · <a href="#dados">Fontes e edição</a></p>') if planilha else ""
    return (f'<section id="{id_}" class="sec">'
            f'<div class="sec-h"><span class="sec-n">{_contador[0]:02d}</span>'
            f'<div class="sec-t"><h2>{titulo}</h2>{tag}<p class="chapeu">{chapeu}</p></div></div>'
            f'<div class="sec-c">{corpo}{n}{t}{recursos}</div></section>')



# ------------------------------------------------------------------ boletim mensal mais recente
# Descoberto no WordPress a cada build, para a pagina sempre linkar o boletim novo (link interno a partir da
# pagina que o Google mais visita). Se a API falhar, fica o padrao abaixo e o build segue.
BOLETIM_PADRAO = ("drones-no-brasil-novembro-2026-193-mil-cadastrados-anac-sisant-numeros",
                  "Drones no Brasil em novembro de 2026: 193 mil cadastrados")
POST_AGRO = "drones-agricolas-anac-registro-mapa-sipeagro-cruzamento-2026"
POST_AGRO_MUN = "onde-estao-cnpjs-de-pulverizacao-com-drone-mapa-por-municipio-sisant-2026"
MESES_SLUG = {"marco": "março"}


def _boletim_mais_recente():
    import re as _re, html as _h, urllib.request as _u
    padrao = _re.compile(r"^drones-no-brasil-([a-z]+)-(\d{4})-\d+-mil-cadastrados-anac-sisant-numeros$")
    if os.environ.get("OBS_BOLETIM_OFFLINE"):
        s, t = BOLETIM_PADRAO
        return s, t, padrao.match(s).group(1)
    try:
        req = _u.Request("https://irlenmenezes.com.br/wp-json/wp/v2/posts?search=cadastrados%20sisant"
                         "&per_page=40&orderby=date&order=desc&_fields=slug,title",
                         headers={"User-Agent": "Mozilla/5.0 (build do Observatorio do Drone)"})
        with _u.urlopen(req, timeout=20) as r:
            posts = json.load(r)
        for p in posts:
            m = padrao.match(p.get("slug", ""))
            if m:
                titulo = _h.unescape(_re.sub(r"<[^>]+>", "", p["title"]["rendered"])).strip()
                return p["slug"], titulo, MESES_SLUG.get(m.group(1), m.group(1))
    except Exception as e:  # noqa
        print(f"aviso: boletim mais recente nao veio do WordPress ({e}); usando o padrao")
    s, t = BOLETIM_PADRAO
    return s, t, padrao.match(s).group(1)


BOL_SLUG, BOL_TITULO, BOL_MES = _boletim_mais_recente()
BOL_URL = f"https://irlenmenezes.com.br/{BOL_SLUG}/"
BOL_FRASE = f' Os destaques do mês estão no <a href="{BOL_URL}">boletim de {BOL_MES}</a>.'
print(f"boletim linkado: {BOL_SLUG}")


# ------------------------------------------------------------------ conteudo
serie = d["serie"]
# O primeiro mês da janela retroativa também é truncado: os registros que
# venceram/saíram já não estão neste arquivo. Não compará-lo com mês cheio.
mes_limite = serie[0]["mes"]
parciais = {s["mes"] for s in serie if s.get("parcial")} | {mes_limite}
completos = [s for s in serie if s["mes"] not in parciais]
pico = max(completos, key=lambda s: s["novos"])


def status_mes(s):
    if s["mes"] == mes_limite:
        return "borda da janela"
    if s.get("parcial"):
        return "parcial na data da base"
    return "mês completo"


mes_parcial = next((s for s in serie if s.get("parcial")), None)
ritmo = mes_parcial["novos"] / mes_parcial["dias"] if mes_parcial else 0

venc = d["vencimentos"]
venc12 = venc[:12]
venc_pico = max(venc12, key=lambda v: v["qtd"])
soma12 = sum(v["qtd"] for v in venc12)

uf_emp = sorted(d["uf"]["empresas"].items(), key=lambda x: -x[1])
uf_frota = d["uf"]["frota"]
uf_limpa = d["uf"]["frota_sem_enxame"]
total_emp = sum(d["uf"]["empresas"].values())

modelos = d["modelos"]
fabs = d["fabricantes"]
# o obs_apura grava os grupos de ramo sem acento (chave estável); acento só na exibição (20/11/2026)
ROTULO_RAMO = {"Agricola / pulverizacao": "Agrícola / pulverização",
               "Seguranca publica e defesa civil": "Segurança pública e defesa civil",
               "Inspecao tecnica": "Inspeção técnica", "Nao informado": "Não informado",
               "Fiscalizacao e orgaos estatais": "Fiscalização e órgãos estatais"}
ramos = [(ROTULO_RAMO.get(r, r), n) for r, n in d["ramos"].items()]
peso = d["peso"]
# 250 g exatos em linha própria (27/12/2026): o corte da ANAC é "até 250 g", com os 250 incluídos
exatos250 = d["peso_250g_exatos"]
FAIXAS_PESO = [("Abaixo de 250 g", peso[obs_peso.LEVE]), ("250 g exatos", exatos250),
               ("Mais de 250 g a 2 kg", peso[obs_peso.MEDIA] - exatos250),
               ("2 a 25 kg", peso[obs_peso.GRANDE]), ("25 kg ou mais", peso[obs_peso.PESADA])]
assert sum(n for _, n in FAIXAS_PESO) == d["resumo"]["total"], "faixas de peso nao somam o total"
prefixo = d["uso"]["prefixo"]
conc = d["concentracao"]

T = RES["total"]
dji = next(f for f in fabs if f["marca"] == "DJI")
ate250 = d["peso_ate_250g"]
recreativo = prefixo.get("PR", 0)
nao_recreativo = prefixo.get("PP", 0)
avancado = prefixo.get("PS", 0)

# ---------------------------------------------------------- curva de concentracao
def curva():
    W, H, PAD_L, PAD_R, PAD_T, PAD_B = 900, 300, 58, 20, 22, 40
    pw, ph = W - PAD_L - PAD_R, H - PAD_T - PAD_B
    pontos = [(0, 0)] + [(c["top"] / conc[-1]["top"], c["share"]) for c in conc]
    coords = [(PAD_L + x * pw, PAD_T + ph - y * ph) for x, y in pontos]
    dpath = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in coords)
    partes = [f'<svg viewBox="0 0 {W} {H}" role="img" class="ch" '
              f'aria-label="Curva de concentração da frota empresarial">']
    for i in range(5):
        y = PAD_T + ph - (i / 4) * ph
        partes.append(f'<line class="grid" x1="{PAD_L}" y1="{y:.1f}" x2="{W - PAD_R}" y2="{y:.1f}"/>')
        partes.append(f'<text class="tick" x="{PAD_L - 8}" y="{y + 4:.1f}" text-anchor="end">{i * 25}%</text>')
    partes.append(f'<path class="area" d="{dpath} L{coords[-1][0]:.1f} {PAD_T + ph} L{PAD_L} {PAD_T + ph} Z"/>')
    partes.append(f'<path class="linha" d="{dpath}"/>')
    for (x, y), c in zip(coords[1:], conc):
        partes.append(f'<circle class="pt" cx="{x:.1f}" cy="{y:.1f}" r="5"/>')
        partes.append(f'<title>top {num(c["top"])} empresas: {pct(c["share"])} da frota</title>')
    for idx in (0, len(conc) - 1):
        x, y = coords[idx + 1]
        # afasta o rotulo da propria curva: colado, ele lê como parte da linha
        dx = 14 if idx == 0 else -11
        dy = 20 if idx == 0 else -15  # o primeiro ponto fica no joelho da curva: rotulo abaixo, senao a linha corta
        partes.append(f'<text class="valor" x="{x + dx:.1f}" y="{y + dy:.1f}" '
                      f'text-anchor="{"start" if idx == 0 else "end"}">{pct(conc[idx]["share"])}</text>')
        partes.append(f'<text class="tick" x="{x:.1f}" y="{PAD_T + ph + 20:.1f}" '
                      f'text-anchor="{"start" if idx == 0 else "end"}">top {num(conc[idx]["top"])}</text>')
    partes.append(f'<line class="eixo" x1="{PAD_L}" y1="{PAD_T + ph}" x2="{W - PAD_R}" y2="{PAD_T + ph}"/>')
    partes.append("</svg>")
    return "".join(partes)


# ------------------------------------------------------------------- secoes
secoes = []

secoes.append(bloco(
    "crescimento",
    "Quantos drones entram no cadastro por mês",
    f"Na base de {data_br(META['data_base'])}, {rotulo_mes(pico['mes'])} reúne o maior volume de "
    f"emissões estimadas entre os meses completos: {num(pico['novos'])}. "
    "São registros ainda presentes no arquivo, não vendas nem uma medida do crescimento do mercado.",
    # o mes corrente fica fora do grafico: 4 dias ao lado de meses fechados
    # desenharia um despencar que nao aconteceu. O numero vai no texto e na tabela.
    colunas(completos, "mes", "novos", destaque=pico["mes"],
            alt_texto=f"Emissões de cadastro por mês, de {rotulo_mes(completos[0]['mes'])} a "
                      f"{rotulo_mes(completos[-1]['mes'])}, com pico de {num(pico['novos'])}"),
    nota="A ANAC não publica a data do cadastro, só a validade. Como a validade é de 24 meses, "
         "a data de emissão é a validade menos 24 meses, e o script confere essa premissa antes "
         "de usar. Cada barra conta <strong>emissões</strong>: primeiro cadastro e renovação "
         "entram juntos. A série descreve a coorte de registros sobreviventes no arquivo desta edição: "
         "registros vencidos, cancelados ou renovados podem desaparecer de meses anteriores entre edições. "
         f"{rotulo_mes(mes_limite)} é a borda inicial truncada pela janela de validade de 24 meses, "
         "não um mês inteiro de mercado. O gráfico exclui essa borda e o mês corrente incompleto; "
         "ambos aparecem identificados na tabela. Não é uma série histórica de vendas nem de estoque por mês."
         + (f" Até {data_br(META['data_base'])}, {rotulo_mes(mes_parcial['mes'])} tem "
            f"{num(mes_parcial['novos'])} registros com emissão estimada no mês em {mes_parcial['dias']} dias."
            if mes_parcial else ""),
    tabela_html=tabela(
        ["Mês", "Emissões", "Acumulado no período"],
        [[rotulo_mes(s["mes"]) + (f" ({status_mes(s)})" if s["mes"] in parciais else ""),
          num(s["novos"]), num(s["acumulado"])] for s in serie],
        f"Emissões estimadas dos registros presentes no SISANT, por mês. Fonte: ANAC, base de {data_br(META['data_base'])}."),
    etiqueta="Janela da base atual"
))

if DIFF:
    # A diferenca de totais entre duas bases e um SALDO e esconde tres movimentos.
    # Comparando codigo a codigo da para separar: codigo novo, renovacao e saida.
    dias = DIFF["dias"]
    saldo = DIFF["saldo"]
    novos_cod, renov, saidas = DIFF["codigos_novos"], DIFF["renovacoes"], DIFF["saidas"]
    recad = DIFF["recadastros_mesma_serie"]
    de, ate = data_br(DIFF["base_anterior"]), data_br(DIFF["base_atual"])
    ate250_novos = DIFF["novos_por_peso"].get(obs_peso.LEVE, 0) + DIFF["novos_250g_exatos"]
    mov = [("Códigos novos no arquivo", novos_cod, "s1"),
           ("Renovações (mesmo código, validade nova)", renov, "s3"),
           ("Saídas (código que sumiu do arquivo)", saidas, "s2")]
    vmax = max(v for _, v, _ in mov)
    mov_html = '<div class="bhs">' + "".join(
        f'<div class="bh" style="--i:{i}"><div class="bh-l"><span>{esc(r)}</span></div>'
        f'<div class="bh-t"><i class="{c}" style="--w:{v / vmax * 100:.2f}%"></i></div>'
        f'<div class="bh-v"><b>{num(v)}</b><span class="sh">{num(round(v / dias))}/dia</span></div></div>'
        for i, (r, v, c) in enumerate(mov)) + "</div>"
    secoes.append(bloco(
        "movimento",
        f"O que entrou e o que saiu em {dias} dias",
        f"Entre {de} e {ate}, o saldo de códigos únicos foi {num(saldo) if saldo < 0 else '+' + num(saldo)}. "
        f"Entraram {num(novos_cod)} códigos novos e saíram {num(saidas)}; outros {num(renov)} "
        f"códigos tiveram a validade adiantada. São movimentos do cadastro, não de compra e venda."
        + BOL_FRASE,
        mov_html,
        nota=f"Comparação código a código (CODIGO_AERONAVE) entre os dois arquivos guardados, de "
             f"{de} e {ate}, {dias} dias"
             + (". A janela padrão é de 30 dias; não havia base arquivada exatamente nessa distância, "
                "então esta é a mais próxima" if DIFF.get("janela_ajustada")
                else ", a janela padrão do Observatório (cerca de 30 dias entre a base atual e a anterior, "
                     "para que os períodos sejam comparáveis entre edições)")
             + f". <strong>Código novo</strong> é o que não existia no arquivo "
             f"anterior; <strong>renovação</strong> é o mesmo código com validade adiantada; "
             f"<strong>saída</strong> é o código que estava e não está mais. Das saídas, "
             f"{num(DIFF['saidas_ja_vencidas'])} tinham validade até {ate} (venceram) e "
             f"{num(DIFF['saidas_antes_do_prazo'])} saíram antes do prazo (cancelamento ou transferência; "
             f"o arquivo não diz qual). Código novo não é sempre drone novo: {num(recad)} dos códigos novos "
             f"têm o mesmo número de série de um código que saiu, isto é, a mesma aeronave voltou com "
             f"código diferente ({num(DIFF['recadastros_mesmo_dono'])} com o mesmo dono, o resto trocou "
             f"de dono). Após descontar os recadastros reconhecidos, restam {num(DIFF['aeronaves_novas'])} códigos de entrada "
             "sem essa correspondência; o número não prova que sejam aeronaves recém-compradas. "
             f"Dos códigos novos, {num(ate250_novos)} ({pct(ate250_novos / novos_cod)}) declaram até 250 g e "
             f"{num(DIFF['novos_pf'])} ({pct(DIFF['novos_pf'] / novos_cod)}) estão em nome de pessoa física. "
             f"Os {num(DIFF['linhas_atual'] - DIFF['codigos_atual'])} códigos repetidos do arquivo contam uma vez aqui.",
        tabela_html=tabela(
            ["Movimento", "Registros", "Por dia"],
            [["Códigos novos", num(novos_cod), num(round(novos_cod / dias))],
             ["… dos quais recadastro da mesma aeronave", num(recad), num(round(recad / dias))],
             ["… entradas sem recadastro reconhecido", num(DIFF["aeronaves_novas"]), num(round(DIFF["aeronaves_novas"] / dias))],
             ["Renovações", num(renov), num(round(renov / dias))],
             ["Saídas", num(saidas), num(round(saidas / dias))],
             ["… já vencidas na data da base", num(DIFF["saidas_ja_vencidas"]), ""],
             ["… antes do prazo", num(DIFF["saidas_antes_do_prazo"]), ""],
             ["Saldo (códigos únicos)", f"{saldo:+,}".replace(",", "."), num(round(saldo / dias))]],
            f"Movimento do cadastro entre as bases de {de} e {ate}. Fonte: ANAC, dois arquivos SISANT "
            f"comparados pelo código da aeronave."),
        rotulo_tab="Ver a decomposição completa",
        etiqueta=f"{dias} dias, janela fixa"
    ))

secoes.append(bloco(
    "vencimentos",
    "A onda de vencimentos que ninguém avisa",
    f"Cadastro do SISANT vale 24 meses; confira sua validade. Nos próximos 12 meses "
    f"vencem {num(soma12)} registros desta edição, com pico de {num(venc_pico['qtd'])} em "
    f"{rotulo_mes(venc_pico['mes'])}. Quando o cadastro é exigido, confira a situação antes de operar.",
    colunas(venc12, "mes", "qtd", destaque=venc_pico["mes"],
            alt_texto=f"Cadastros que vencem em cada um dos próximos 12 meses, com pico de "
                      f"{num(venc_pico['qtd'])} em {rotulo_mes(venc_pico['mes'])}"),
    nota=f"Contagem direta do campo DATA_VALIDADE, sem inferência nenhuma. Os {num(RES['vencidos'])} "
         "registros já vencidos na data da base ficam de fora. O gráfico mostra os 12 meses "
         "seguintes, que é a janela em que dá para agir; a tabela abaixo traz os 24. A onda "
         "reflete os vencimentos constantes no arquivo de hoje; eles podem mudar em próximas edições.",
    tabela_html=tabela(
        ["Mês", "Cadastros que vencem"],
        [[rotulo_mes(v["mes"]), num(v["qtd"])] for v in venc],
        f"Vencimentos de cadastro SISANT por mês. Fonte: ANAC, base de {data_br(META['data_base'])}."),
    etiqueta="Prazo correndo"
))

GRADE = {"RR": (3, 0), "AP": (5, 0), "AM": (2, 1), "PA": (4, 1), "MA": (5, 1), "CE": (6, 1), "RN": (7, 1),
         "AC": (1, 2), "RO": (2, 2), "MT": (3, 2), "TO": (4, 2), "PI": (5, 2), "PE": (6, 2), "PB": (7, 2),
         "MS": (3, 3), "GO": (4, 3), "BA": (5, 3), "SE": (6, 3), "AL": (7, 3),
         "DF": (4, 4), "MG": (5, 4), "ES": (6, 4), "SP": (4, 5), "RJ": (5, 5),
         "PR": (4, 6), "SC": (4, 7), "RS": (4, 8)}
REGIAO = {"N": ("Norte", "var(--r-n)", ["AC", "AM", "AP", "PA", "RO", "RR", "TO"]),
          "NE": ("Nordeste", "var(--r-ne)", ["AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"]),
          "CO": ("Centro-Oeste", "var(--r-co)", ["DF", "GO", "MS", "MT"]),
          "SE": ("Sudeste", "var(--r-se)", ["ES", "MG", "RJ", "SP"]),
          "S": ("Sul", "var(--r-s)", ["PR", "RS", "SC"])}
UF_REG = {u: k for k, (_, _, us) in REGIAO.items() for u in us}
uf_emp_map = dict(d["uf"]["empresas"])


def mapa_uf():
    """Mapa em grade (cada estado um quadrado): cor = regiao, intensidade = empresas. Sem geometria externa."""
    vmax = max(v for k, v in uf_emp_map.items() if k in GRADE)
    T_, S_ = 62, 56
    tiles = []
    for uf, (c, r) in GRADE.items():
        n = uf_emp_map.get(uf, 0)
        a = 0.28 + 0.72 * math.sqrt(n / vmax)
        cor = REGIAO[UF_REG[uf]][1]
        txt = "var(--ink)" if a < 0.62 else "#fff"
        x, y = c * T_, r * T_
        tiles.append(f'<g class="ut"><title>{uf}: {num(n)} empresas</title>'
                     f'<rect x="{x}" y="{y}" width="{S_}" height="{S_}" rx="4" fill="{cor}" fill-opacity="{a:.2f}"/>'
                     f'<text x="{x + S_ / 2}" y="{y + 25}" text-anchor="middle" font-size="13" font-weight="500" fill="{txt}">{uf}</text>'
                     f'<text x="{x + S_ / 2}" y="{y + 43}" text-anchor="middle" font-size="12" fill="{txt}">{num(n)}</text></g>')
    svg = (f'<svg viewBox="0 0 {8 * T_} {9 * T_ - 6}" role="img" aria-label="Mapa em grade do Brasil com o número de empresas com drone por estado">'
           + "".join(tiles) + '</svg>')
    reg = []
    for k, (nome, cor, us) in REGIAO.items():
        tot = sum(uf_emp_map.get(u, 0) for u in us)
        reg.append((tot, f'<li style="--c:{cor}"><span class="rn">{num(tot)}</span><div><b>{nome}</b>'
                         f'<span>{" · ".join(us)}</span></div></li>'))
    reg_html = "".join(h for _, h in sorted(reg, reverse=True))
    ex = uf_emp_map.get("EX", 0)
    return (f'<div class="mapa"><div>{svg}</div><div><ul class="reg">{reg_html}</ul>'
            f'<p class="mapa-nota">Empresas por região, pela sede do CNPJ. Cor = região; quanto mais forte, mais empresas. '
            f'Sede no exterior: {num(ex)}.</p></div></div>')


cob = d["uf"]["cobertura"]
secoes.append(bloco(
    "estados",
    "Onde as empresas de drone têm sede",
    f"{esc(uf_emp[0][0])} concentra {num(uf_emp[0][1])} das {num(total_emp)} empresas com drone "
    f"cadastrado ({pct(uf_emp[0][1] / total_emp)}), seguido por {esc(uf_emp[1][0])} "
    f"({num(uf_emp[1][1])}) e {esc(uf_emp[2][0])} ({num(uf_emp[2][1])}). O recorte é pela UF "
    f"do endereço cadastral do CNPJ, não por onde o drone voa.",
    mapa_uf() + barras_h([(uf, n) for uf, n in uf_emp], total_ref=total_emp, limite=12),
    nota="O arquivo da ANAC não traz estado nem município. A localização aqui vem do CNPJ "
         f"consultado na base da Receita, então cobre a fatia empresarial: {num(RES['pj'])} "
         f"registros de {num(T)} ({pct(RES['pj'] / T)}), em {num(cob['cnpjs_com_uf'])} CNPJs "
         f"resolvidos de {num(cob['cnpjs_total'])}. CPF vem mascarado no arquivo e não há como "
         "localizar. <strong>Isso indica onde ficam as sedes dos CNPJs registrados, não a frota total nem a demanda.</strong> "
         "A coluna de frota sem shows de luz existe porque um único espetáculo de drones "
         "registra mais de mil aeronaves em um CNPJ só e distorceria o ranking.",
    tabela_html=tabela(
        ["UF", "Empresas", "% das empresas", "Frota", "Frota sem shows de luz"],
        [[uf, num(n), pct(n / total_emp), num(uf_frota.get(uf, 0)), num(uf_limpa.get(uf, 0))]
         for uf, n in uf_emp],
        f"Empresas com drone cadastrado pela UF do endereço cadastral do CNPJ. Fonte: ANAC cruzado "
        f"com Receita Federal, base de {data_br(META['data_base'])}. EX = sede no exterior."),
    etiqueta="Recorte empresarial"
))

def comparar_modelos():
    # Só os modelos efetivamente publicados: nenhuma inferência de vendas ou dado ausente.
    opcoes = "".join(f'<option value="{m["qtd"]}" data-modelo="{esc(m["modelo"].title())}">'
                     f'{esc(m["modelo"].title())}</option>' for m in modelos)
    if len(modelos) < 2:
        return ""
    primeiras = f"{modelos[0]['modelo'].title()}: {num(modelos[0]['qtd'])} registros; " + (
        f"{modelos[1]['modelo'].title()}: {num(modelos[1]['qtd'])} registros.")
    return (f'<details class="comparador"><summary>Comparar modelos desta edição</summary>'
            f'<p class="mudo">Compare registros dos {len(modelos)} modelos da tabela. Não é volume de vendas '
            'nem comparação de especificações.</p>'
            '<div class="comp-g" id="comp-modelos" hidden>'
            f'<label>Modelo A<select id="modelo-a">{opcoes}</select></label>'
            f'<label>Modelo B<select id="modelo-b">{opcoes}</select></label></div>'
            f'<p id="comp-resultado" role="status" aria-live="polite">{esc(primeiras)}</p>'
            '<noscript><p>Use a tabela abaixo para comparar todos os modelos publicados.</p></noscript></details>')


secoes.append(bloco(
    "modelos",
    "Os modelos mais cadastrados no SISANT",
    f"O {esc(modelos[0]['modelo'].title())} lidera com {num(modelos[0]['qtd'])} unidades. "
    f"Os dez modelos mais registrados somam {num(sum(m['qtd'] for m in modelos[:10]))} aeronaves, "
    f"{pct(sum(m['qtd'] for m in modelos[:10]) / T)} de tudo que está cadastrado. Cadastro mede "
    f"frota registrada, não venda do mês nem horas voadas.",
    barras_h([(m["modelo"].title(), m["qtd"]) for m in modelos], total_ref=T, limite=15) + comparar_modelos(),
    nota="O campo MODELO é digitado à mão e o mesmo drone aparece com várias grafias. O Mini 4 Pro, "
         "por exemplo, vinha escrito de três formas diferentes. As grafias são unificadas antes de "
         "contar, senão o pódio sai errado. Códigos internos de fábrica só são traduzidos quando a "
         "própria base concorda, em pelo menos 80% das linhas, sobre qual modelo é.",
    tabela_html=tabela(
        ["Modelo", "Unidades", "% da base"],
        [[m["modelo"].title(), num(m["qtd"]), pct(m["qtd"] / T, 2)] for m in modelos],
        f"Modelos mais registrados no SISANT. Fonte: ANAC, base de {data_br(META['data_base'])}."),
    etiqueta="Dado exclusivo"
))

secoes.append(bloco(
    "fabricantes",
    "A dependência de um fabricante só",
    f"A DJI responde por {num(dji['qtd'])} das {num(T)} aeronaves cadastradas, "
    f"{pct(dji['qtd'] / T)} do total. A segunda colocada tem "
    f"{pct(fabs[1]['qtd'] / T)}.",
    barras_h([(f["marca"], f["qtd"]) for f in fabs], total_ref=T, limite=8),
    nota="O campo FABRICANTE também é livre e vem sujo, com razão social inteira, marca escrita "
         "errada e até o modelo no lugar da marca. As variações são agrupadas por marca antes de "
         "contar. Sem isso, mais de mil aeronaves da DJI apareciam sob um fabricante chamado “D”.",
    etiqueta="Concentração de marca"
))

secoes.append(bloco(
    "atividade",
    "Para que o brasileiro usa drone",
    f"O ramo recreativo reúne {num(d['ramos'].get('Recreativo', 0))} registros "
    f"({pct(d['ramos'].get('Recreativo', 0) / T)}). "
    f"Os demais ramos somam {num(T - d['ramos'].get('Recreativo', 0))}, incluindo "
    f"{num(d['ramos'].get('Nao informado', 0))} não informados e {num(d['ramos'].get('Outros', 0))} "
    "em outros ramos. Isso não permite classificar todos como profissionais.",
    barras_h([(r, n) for r, n in ramos], total_ref=T, limite=10),
    nota='O ramo declarado é um campo livre agrupado. Não equivale à categoria de uso do cadastro: '
         'por isso este recorte e o <a href="#uso">prefixo do código</a> têm números diferentes. '
         'Ramo ou prefixo não comprovam trabalho remunerado nem atividade efetiva.',
    tabela_html=tabela(
        ["Ramo de atividade", "Aeronaves", "% da base"],
        [[r, num(n), pct(n / T, 2)] for r, n in ramos],
        f"Ramo de atividade declarado no cadastro. Fonte: ANAC, base de {data_br(META['data_base'])}. "
        f"Os mais de 2 mil rótulos livres do arquivo foram agrupados em categorias."),
    etiqueta="2.030 rótulos agrupados"
))

leg = [("Não recreativo (PP)", nao_recreativo, "s1"),
       ("Recreativo (PR)", recreativo, "s2"),
       ("Operação avançada (PS)", avancado, "s3")]
segmentos = "".join(
    f'<i class="{c}" style="width:{v / T * 100:.2f}%" title="{esc(r)}: {num(v)}"></i>'
    for r, v, c in leg)
legenda = "".join(f'<span class="lg"><i class="{c}"></i>{esc(r)} <b>{num(v)}</b> '
                  f'<span class="sh">{pct(v / T)}</span></span>' for r, v, c in leg)
secoes.append(bloco(
    "uso",
    "Recreativo ou não recreativo, pela letra do cadastro",
    f"A própria matrícula entrega a classificação. {pct(nao_recreativo / T)} das aeronaves "
    f"têm prefixo PP, de uso não recreativo. O prefixo PS identifica operação avançada. "
    "Esta classificação não equivale a atividade profissional remunerada.",
    f'<div class="pilha">{segmentos}</div><div class="lgs">{legenda}</div>',
    nota="<strong>PR é recreativo e PP é não recreativo.</strong> O macete de que “PP é de "
         "particular” circula muito e está errado. PS identifica operação avançada e casa "
         f"exatamente com os {num(avancado)} registros de tipo de uso avançado no arquivo. "
         'Veja também a distribuição por <a href="#atividade">ramo declarado</a>, que é outra variável.',
    etiqueta="Pela matrícula"
))

peso_cores = ["o1", "o1", "o2", "o3", "o4"]  # as duas primeiras formam o "até 250 g"
secoes.append(bloco(
    "peso",
    "O peso da frota e a regra dos 250 g",
    f"{num(ate250)} registros declaram peso máximo de decolagem de até 250 g, {pct(ate250 / T)} da base. "
    "O RBAC 100 da ANAC exclui do âmbito do regulamento operações civis com peso em voo até 250 g, "
    "a até 120 m acima do solo e em linha de visada visual (VLOS) ou visual estendida (EVLOS). "
    "Isso não dispensa as exigências aplicáveis do DECEA para acesso ao espaço aéreo.",
    # faixa de peso é dimensão ORDENADA, então rampa ordinal (claro→escuro) e
    # sem numeração de ranking: a ordem aqui é o peso, não o tamanho da barra
    barras_h(FAIXAS_PESO, total_ref=T,
             ranking=False, cores=peso_cores),
    nota=f"Faixas montadas sobre o peso máximo de decolagem declarado pelo dono. São {num(exatos250)} registros "
         "com 250 g exatos; o arquivo não diz se é o peso medido ou um valor arredondado. "
         "PMD declarado no cadastro não é necessariamente o peso em voo usado pela norma. "
         'Fonte: <a href="https://www.anac.gov.br/assuntos/legislacao/legislacao-1/boletim-de-pessoal/2026/bps-v-21-no-24-15-a-19-06-2026/rbac-100-emd-00/visualizar_ato_normativo">RBAC 100, itens 100.1(d)–(e)</a>, '
         'e requisitos do <a href="https://www.decea.mil.br/">DECEA</a> (ICA 100-40). '
         "A faixa de 25 kg ou mais é "
         "quase toda drone agrícola de pulverização, que puxa a média para cima e responde por "
         "boa parte da frota profissional pesada.",
    etiqueta="Peso declarado"
))

top_ops = d["top_operadores"][:10]
secoes.append(bloco(
    "concentracao",
    "A frota empresarial é muito concentrada",
    f"As 50 maiores empresas detêm {pct(conc[0]['share'])} de toda a frota empresarial. "
    f"Metade da frota está em menos de 500 CNPJs, de um universo de {num(RES['cnpjs'])}.",
    curva(),
    nota="Frota grande não é sinônimo de mercado grande. Os maiores operadores da lista são "
         "empresas de show de drone de luz, onde um único espetáculo usa mais de mil aeronaves "
         "com uma equipe pequena. Por isso a métrica de mercado por estado conta empresas, "
         "não aeronaves.",
    tabela_html=tabela(
        ["Recorte", "Aeronaves", "% da frota empresarial"],
        [[f"As {num(c['top'])} maiores empresas", num(c["aeronaves"]), pct(c["share"])]
         for c in conc],
        f"Concentração da frota empresarial. Fonte: ANAC, base de {data_br(META['data_base'])}."
    ) + tabela(
        ["Operador", "Frota", "UF", "Ramo declarado"],
        [[esc(o["nome"]), num(o["frota"]), o["uf"] or "—", esc(o["ramo"])] for o in top_ops],
        f"Dez maiores frotas empresariais. EX = sede no exterior."),
    rotulo_tab="Ver a tabela e os dez maiores operadores",
    etiqueta="Frota PJ"
))

# ------------------------------------------------------------- secao agro
AG = None
if AGRO:
    try:
        import obs_agro_html
        AG = obs_agro_html.monta(AGRO, {"num": num, "pct": pct, "esc": esc, "data_br": data_br,
                                        "bloco": bloco, "barras_h": barras_h})
        secoes.extend(AG["secoes"])
    except Exception as e:  # noqa  a secao agro nunca derruba a pagina
        print(f"aviso: secao agro fora ({type(e).__name__}: {e})")
        AG = None
        AGRO = None

# --------------------------------------------------------------------- HTML
# O hero traz UMA figura heroica (o total). Os tiles trazem o resto, sem repetir
# esse numero: dashboard que repete o mesmo valor duas vezes desperdica o topo.
# Rotulo diz exatamente o que foi contado: o arquivo tem CPF mascarado, entao
# "pessoa fisica" e contagem de AERONAVES em nome de CPF, nao de pessoas distintas.
# O ritmo diario, quando ha duas bases, separa codigo novo de renovacao.
if DIFF:
    tile_ritmo = ("Códigos novos por dia", num(round(DIFF["codigos_novos"] / DIFF["dias"])),
                  f"entre {data_br(DIFF['base_anterior'])} e {data_br(DIFF['base_atual'])}")
elif mes_parcial:
    tile_ritmo = ("Emissões estimadas por dia", num(round(ritmo)),
                  f"Registros da edição; {rotulo_mes(mes_parcial['mes'])}")
else:
    tile_ritmo = ("Pico estimado", num(pico["novos"]), rotulo_mes(pico["mes"]))
tiles = [
    ("Registros em nome de CPF", num(RES["pf"]), pct(RES["pf"] / T) + " de toda a base; não pessoas distintas"),
    ("CNPJs com cadastro", num(RES["cnpjs"]), f"{num(RES['pj'])} registros no CNPJ"),
    tile_ritmo,
    ("Participação da DJI no cadastro", pct(dji["qtd"] / T), f"{num(dji['qtd'])} registros"),
]
tiles_html = "".join(
    f'<div class="tile" style="--i:{i}"><span class="tl">{l}</span>'
    f'<strong class="tv">{v}</strong><span class="td">{s}</span></div>'
    for i, (l, v, s) in enumerate(tiles))

INDICE = [("crescimento", "Crescimento")] + ([("movimento", "Entradas e saídas")] if DIFF else []) + [
          ("vencimentos", "Vencimentos"),
          ("estados", "Por estado"), ("modelos", "Modelos"), ("fabricantes", "Fabricantes"),
          ("atividade", "Atividade"), ("uso", "Tipo de uso"),
          ("peso", "Peso"), ("concentracao", "Concentração")] + (AG["indice"] if AG else []) + [
          ("perguntas", "Perguntas"), ("metodologia", "Metodologia"), ("dados", "Dados e citação")]
# o indice fixo do topo leva so a entrada principal de cada grupo; a folha "Explorar" leva todas
indice = "".join(f'<a href="#{i}">{t}</a>' for i, t in INDICE if not i.startswith("agro-"))

ICO = {
 "topo": '<rect x="3" y="3" width="7" height="7" rx="1.6"/><rect x="14" y="3" width="7" height="7" rx="1.6"/><rect x="3" y="14" width="7" height="7" rx="1.6"/><rect x="14" y="14" width="7" height="7" rx="1.6"/>',
 "crescimento": '<path d="M3 17l6-6 4 4 7-8"/><path d="M15 7h5v5"/>',
 "estados": '<path d="M12 21s-7-6.1-7-11a7 7 0 0114 0c0 4.9-7 11-7 11z"/><circle cx="12" cy="10" r="2.5"/>',
 "modelos": '<circle cx="6" cy="6" r="2.6"/><circle cx="18" cy="6" r="2.6"/><circle cx="6" cy="18" r="2.6"/><circle cx="18" cy="18" r="2.6"/><path d="M8 8l8 8M16 8l-8 8"/><rect x="10" y="10" width="4" height="4" rx="1"/>',
 "mais": '<path d="M12 5v14M5 12h14"/>',
}


def _dock_item(i, rot):
    return (f'<a href="#{i}" data-s="{i}"><span class="ic"><svg viewBox="0 0 24 24" aria-hidden="true">{ICO[i]}</svg></span>'
            f'<span class="lb">{rot}</span></a>')


dock_html = (
    '<nav class="dock" aria-label="Navegação principal">'
    + _dock_item("topo", "Panorama") + _dock_item("crescimento", "Crescimento")
    + '<a class="mais" href="#explorar" role="button" aria-controls="explorar" aria-expanded="false"><span class="ic">'
      f'<svg viewBox="0 0 24 24" aria-hidden="true">{ICO["mais"]}</svg></span><span class="lb">Explorar</span></a>'
    + _dock_item("estados", "Estados") + _dock_item("modelos", "Modelos")
    + '</nav>'
    '<div class="sheet" id="explorar" role="dialog" aria-modal="true" aria-labelledby="sh-t">'
    '<a class="sheet-bg" href="#topo" aria-label="Fechar"></a>'
    '<div class="sheet-in"><div class="sheet-h"><h2 id="sh-t">Explorar o Observatório</h2>'
    '<a class="sheet-x" href="#topo" aria-label="Fechar">&times;</a></div><div class="sheet-g">'
    + '<a href="#topo"><span>00</span>Panorama</a>'
    + "".join(f'<a href="#{i}"><span>{n:02d}</span>{t}</a>' for n, (i, t) in enumerate(INDICE, 1))
    + '</div></div></div>'
)
N_RECORTES = len(secoes)
POR_EXTENSO = {9: "Nove", 10: "Dez", 11: "Onze", 12: "Doze", 13: "Treze", 14: "Catorze", 15: "Quinze", 16: "Dezesseis"}
JSON_ATUAL = f"dados/observatorio-drone-brasil-{META['data_base']}.json"

# Autor: mesmo @id da Person que o Yoast publica no resto do site, para o Google juntar as duas
# (20/11/2026). sameAs = os perfis que a página /sobre/ já declara.
AUTOR_ID = "https://irlenmenezes.com.br/#/schema/person/2e1d7a26cae25ced41645437d455cc6a"
ORCID = "0009-0001-7988-0340"  # criado por ele em 20/11/2026
ORCID_URL = "https://orcid.org/" + ORCID
AUTOR_SAMEAS = [ORCID_URL, "https://github.com/irlenmenezes", "https://www.linkedin.com/in/irlenmenezes/",
                "https://www.youtube.com/@Irlenmenezes", "https://www.instagram.com/vinnaum/", "https://x.com/vinnaum"]
AUTOR = {"@type": "Person", "@id": AUTOR_ID, "name": "Irlen Menezes", "url": "https://irlenmenezes.com.br/sobre/",
         "identifier": {"@type": "PropertyValue", "propertyID": "ORCID", "value": ORCID, "url": ORCID_URL},
         "jobTitle": "Cientista de dados",
         "alumniOf": {"@type": "CollegeOrUniversity", "name": "PUC Minas"},
         "knowsAbout": ["Legislação e regulação de drones no Brasil", "RBAC 100", "ICA 100-40", "SISANT"],
         "sameAs": AUTOR_SAMEAS}

# Planilhas CSV da edição corrente (20/11/2026): URL fixa, sobrescrita a cada build.
# Jornalista abre no Excel, então vai com ; e BOM (o Excel em português lê certo).
CSVS = [("resumo", "resumo"), ("serie-mensal", "série mensal"), ("vencimentos", "vencimentos"),
        ("empresas-por-uf", "empresas por UF"), ("modelos", "modelos"), ("fabricantes", "fabricantes"),
        ("ramos", "ramos de atividade"), ("peso", "faixas de peso"),
        ("edicoes", "totais por edição")]
if AG:
    CSVS += [("agro-estados", "agro por estado"), ("agro-municipios", "agro por município (recortes publicados)")]


def historico_edicoes():
    # Lê somente totais já publicados, preserva versões/metodologia. Não reconstrói
    # vendas, não preenche meses sem snapshot e não reescreve arquivos históricos.
    por_data = {}
    caminhos = list((BASE / "dados").glob("observatorio-drone-brasil-????-??-??.json"))
    caminhos += list(BASE.glob("obs-drone-????-??-??.json"))
    for p in caminhos:
        try:
            h = json.loads(p.read_text(encoding="utf-8"))
            m, r = h["meta"], h["resumo"]
            if m["data_base"] != p.stem[-10:] or m["registros"] != r["total"]:
                continue
            if not all(isinstance(r.get(k), int) for k in ("total", "pf", "pj", "cnpjs")):
                continue
            if r["pf"] + r["pj"] != r["total"]:
                continue
            por_data[m["data_base"]] = (r, m.get("versao_metodo", "—"))
        except (OSError, ValueError, KeyError, TypeError):
            continue
    por_data[META["data_base"]] = (RES, META.get("versao_metodo", "—"))
    return sorted(por_data.items())


HIST = historico_edicoes()

# Cartão de compartilhamento (og:image) e selo para embed. Gerados ANTES do HTML porque as
# metatags só entram se a imagem existir. Se o Playwright falhar, usa o cartão mais recente que
# já estiver na pasta (número de uma edição anterior é melhor que link sem imagem).
OG_REL = None
if obs_card:
    try:
        _cards = obs_card.gera(DESTINO, T, RES["pf"], RES["pj"], META["data_base"], completos)
        OG_REL = _cards["og"]
        print(f"cartao og: {OG_REL} · selo: {_cards['selo']}")
    except Exception as e:  # noqa
        print(f"AVISO: cartao/selo nao gerados ({e})")
if not OG_REL:
    _velhos = sorted((DESTINO / "og").glob("observatorio-drone-brasil-*.png")) if (DESTINO / "og").exists() else []
    OG_REL = f"og/{_velhos[-1].name}" if _velhos else None
OG_URL = CANONICA + OG_REL if OG_REL else None
TEM_SELO = (DESTINO / "selo.png").exists()

_ds = ({
    "@type": "Dataset",
    "@id": CANONICA + "#dataset",
    "name": "Observatório do Drone no Brasil",
    "alternateName": ["Observatório do Drone", "Observatório de Drones do Brasil", "Observatório de drones"],
    "description": f"Panorama do cadastro de drones no Brasil apurado sobre o arquivo público "
                   f"SISANT da ANAC: {num(T)} registros no arquivo, emissões estimadas, vencimentos, "
                   f"distribuição por estado, modelos, fabricantes e ramo de atividade. "
                   f"Base de {data_br(META['data_base'])}.",
    "url": CANONICA,
    "keywords": ["drone", "SISANT", "ANAC", "cadastro de drone", "Brasil", "RPAS"],
    "temporalCoverage": f"{serie[0]['mes']}/{serie[-1]['mes']}",
    "spatialCoverage": {"@type": "Place", "name": "Brasil"},
    "datePublished": "2026-08-05",
    "dateModified": META["data_base"],
    "version": META["data_base"],
    "isAccessibleForFree": True,
    "sameAs": [REPO, DOI_URL],
    "identifier": {"@type": "PropertyValue", "propertyID": "DOI", "value": DOI, "url": DOI_URL},
    "citation": f"MENEZES, Irlen. Observatório do Drone no Brasil, base ANAC de {data_br(META['data_base'])}. "
                f"Apuração sobre o SISANT. {CANONICA}. DOI: {DOI}",
    "measurementTechnique": "Contagem direta sobre o arquivo público SISANT (ANAC), com normalização "
                            "de fabricante, modelo e ramo de atividade; data de emissão derivada da "
                            "validade menos 24 meses; UF obtida pelo CNPJ na Receita Federal.",
    # DataDownload: sem isso o Google Dataset Search lista o conjunto sem "baixar".
    "distribution": [
        {"@type": "DataDownload", "encodingFormat": "application/json",
         "name": f"Dados consolidados, base de {data_br(META['data_base'])}",
         "contentUrl": CANONICA + JSON_ATUAL},
        {"@type": "DataDownload", "encodingFormat": "application/json",
         "name": "Dados consolidados, edição corrente",
         "contentUrl": CANONICA + "observatorio-drone-brasil.json"},
    ] + [{"@type": "DataDownload", "encodingFormat": "text/csv",
          "name": f"Planilha CSV: {rot}, base de {data_br(META['data_base'])}",
          "contentUrl": CANONICA + f"csv/{arq}.csv"} for arq, rot in CSVS],
    # O Google valida o isBasedOn como um Dataset COMPLETO e independente, entao ele
    # precisa dos campos obrigatorios por conta propria. Sem "description" da erro
    # critico na inspecao de URL (flagado em 07/08/2026). O "creator" tambem precisa
    # ser Organization: GovernmentOrganization e subtipo valido em schema.org, mas o
    # validador do Google reclama do tipo. "license" fica de fora de proposito: e
    # campo opcional e eu nao tenho a licenca da ANAC confirmada na fonte.
    "isBasedOn": {"@type": "Dataset", "name": "SISANT - Sistema de Aeronaves Não Tripuladas",
                  "description": "Base pública de cadastro de aeronaves não tripuladas mantida "
                                 "pela ANAC e publicada em dados abertos, com atualização diária "
                                 "e histórico mensal. Traz código do cadastro, validade, operador, "
                                 "tipo de uso, fabricante, modelo, peso máximo de decolagem e ramo "
                                 "de atividade de cada drone registrado no Brasil.",
                  "creator": {"@type": "Organization",
                              "name": "Agência Nacional de Aviação Civil (ANAC)",
                              "url": "https://www.gov.br/anac/"},
                  "url": "https://sistemas.anac.gov.br/dadosabertos/"},
    "creator": AUTOR,
    "license": "https://creativecommons.org/licenses/by/4.0/",
    "variableMeasured": [
        {"@type": "PropertyValue", "name": "Registros no arquivo SISANT", "value": T},
        {"@type": "PropertyValue", "name": "Registros em nome de pessoa física (CPF)", "value": RES["pf"]},
        {"@type": "PropertyValue", "name": "CNPJs com cadastro", "value": RES["cnpjs"]},
        {"@type": "PropertyValue", "name": "Participação da DJI no cadastro",
         "value": round(dji["qtd"] / T * 100, 1), "unitText": "%"},
    ],
})
if OG_URL:
    _ds["image"] = OG_URL

_data = data_br(META["data_base"])
_mes = rotulo_mes(META["data_base"][:7], curto=False)
_pf, _pj, _emp = RES["pf"], RES["pj"], RES["cnpjs"]
_agro = next((n for r, n in ramos if r.lower().startswith("agric")), 0)
UF_NOME = {"SP": "São Paulo", "MG": "Minas Gerais", "PR": "Paraná", "RJ": "Rio de Janeiro", "SC": "Santa Catarina",
           "RS": "Rio Grande do Sul", "GO": "Goiás", "MT": "Mato Grosso", "BA": "Bahia", "DF": "Distrito Federal",
           "ES": "Espírito Santo", "PA": "Pará", "MS": "Mato Grosso do Sul", "PE": "Pernambuco", "CE": "Ceará",
           "RO": "Rondônia", "MA": "Maranhão", "TO": "Tocantins", "RN": "Rio Grande do Norte", "AM": "Amazonas",
           "AL": "Alagoas", "SE": "Sergipe", "PB": "Paraíba", "PI": "Piauí", "RR": "Roraima", "AC": "Acre", "AP": "Amapá"}
_u = [(UF_NOME.get(u, u), n) for u, n in uf_emp[:3]]
_tm = modelos[0]
if DIFF:
    _saldo = f"{DIFF['saldo']:+,}".replace(",", ".")
    _mov = (f"Entre {data_br(DIFF['base_anterior'])} e {data_br(DIFF['base_atual'])} entraram "
            f"{num(DIFF['codigos_novos'])} códigos novos (cerca de {num(round(DIFF['codigos_novos'] / DIFF['dias']))} por dia) "
            f"e saíram {num(DIFF['saidas'])}, um saldo de {_saldo} códigos únicos.")
else:
    _mov = f"O pico foi de {num(pico['novos'])} emissões em {rotulo_mes(pico['mes'])}."

titulo = f"Quantos drones tem no Brasil? {num(T)} | Observatório do Drone"
# 17/11/2026: com "cadastrados" o title tinha 73 car. e o Google cortava a marca no resultado
# (mostrava so "Quantos drones tem no Brasil? 193.411 cadastrados"). Assim fica em ~61 car.
# 15/11/2026: o nome do projeto nao aparecia em title/H1/og, e a pagina nao saia nem na busca
# pelo proprio nome. A marca vai no fim do title e na frente do og:title (compartilhamento).
og_titulo = f"Observatório do Drone no Brasil: {num(T)} registros na ANAC ({_mes})"
descricao = (f"O cadastro de drones da ANAC tem {num(T)} registros (base de {_data}): "
             f"{num(_pf)} em CPF e {num(_pj)} em CNPJ. Dados por mês, estado, modelo e ramo.")

LIMITES_TOTAL = (f"O total conta as linhas do arquivo, incluídos {num(RES['vencidos'])} registros vencidos "
                 "que ainda constam nele; um código pode aparecer mais de uma vez. "
                 "Não é contagem de aeronaves únicas, frota em voo ou vendas. Drone sem cadastro não entra.")
RESPOSTA = (f"<strong>O arquivo de drones cadastrados na ANAC tem {num(T)} registros</strong>, na base de {_data}. "
            f"{num(_pf)} estão em nome de pessoa física e {num(_pj)} em nome de {num(_emp)} CNPJs. "
            f"{_mov} {LIMITES_TOTAL}")

# 21/11/2026 (v2, pedido dele: "grafico animado alto padrao, padrao ouro da ciencia de dados" e o
# "buraco branco" do desktop): grafico de abertura na coluna da direita, abaixo do numero.
# Dois paineis com o MESMO eixo X (nunca dois eixos Y no mesmo plano):
#  - em cima, os cadastros vigentes acumulados pelo mes de emissao (curva monotona Fritsch-Carlson,
#    sem overshoot), com destaque na fatia emitida a partir do mes em que a curva passa da metade;
#  - embaixo, as emissoes de cada mes, pico em destaque e mes corrente vazado.
# Animacao so com prefers-reduced-motion:no-preference, e ela termina sozinha. Hover por mes so com
# CSS (sem JS): linha-guia, ponto na curva e etiqueta com o mes, as emissoes e o acumulado.
# O SVG NAO comeca com "<svg viewBox", senao ganha a caixa de rolagem dos graficos de secao.
MESES_EXT = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
             "setembro", "outubro", "novembro", "dezembro"]


def _tangentes(xs, ys):
    """Tangentes da interpolacao cubica monotona (Fritsch-Carlson)."""
    n = len(xs)
    dl = [(ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i]) for i in range(n - 1)]
    m = [dl[0]] + [((dl[i - 1] + dl[i]) / 2 if dl[i - 1] * dl[i] > 0 else 0.0) for i in range(1, n - 1)] + [dl[-1]]
    for i in range(n - 1):
        if dl[i] == 0:
            m[i] = m[i + 1] = 0.0
            continue
        a, b = m[i] / dl[i], m[i + 1] / dl[i]
        h = a * a + b * b
        if h > 9:
            t = 3 / math.sqrt(h)
            m[i], m[i + 1] = t * a * dl[i], t * b * dl[i]
    return m


def _trecho(xs, ys, m, i0, i1):
    out = [f"M{xs[i0]:.1f},{ys[i0]:.1f}"]
    for i in range(i0, i1):
        dx = (xs[i + 1] - xs[i]) / 3
        out.append(f"C{xs[i] + dx:.1f},{ys[i] + m[i] * dx:.1f} {xs[i + 1] - dx:.1f},{ys[i + 1] - m[i + 1] * dx:.1f} "
                   f"{xs[i + 1]:.1f},{ys[i + 1]:.1f}")
    return "".join(out)


def grafico_abertura():
    s = serie
    n = len(s)
    fim = s[-1]["acumulado"]
    W, H = 460, 312
    x0, x1 = 6, 404                      # sobra a direita para o rotulo do ponto final
    passo_x = (x1 - x0) / n
    T0, T1 = 40, 184                     # painel do acumulado (T1 = linha de base)
    B0, B1 = 226, 280                    # painel das emissoes por mes
    _, topo = escala(fim, 2)
    ya = lambda v: T1 - (T1 - T0) * v / topo
    bmax = max(x["novos"] for x in s)
    yb = lambda v: B1 - (B1 - B0) * v / bmax

    # vertices do acumulado: inicio da janela (zero) e o fim de cada mes; o mes corrente termina
    # no dia da base, nao no fim do mes
    xs, ys = [x0], [T1]
    for i, x in enumerate(s):
        frac = (x["dias"] / 30) if x.get("parcial") and x.get("dias") else 1
        xs.append(x0 + passo_x * (i + min(frac, 1)))
        ys.append(ya(x["acumulado"]))
    m = _tangentes(xs, ys)
    curva_d = _trecho(xs, ys, m, 0, n)

    # mes em que a curva passa da metade: a fatia emitida dali em diante vai em destaque
    k = next(i for i, x in enumerate(s) if x["acumulado"] >= fim / 2)
    antes = s[k - 1]["acumulado"] if k else 0
    fatia = (fim - antes) / fim
    a_mes, m_mes = s[k]["mes"].split("-")
    nome_k = MESES_EXT[int(m_mes) - 1]
    ano_base = META["data_base"][:4]
    desde = f"de {nome_k} para cá" if a_mes == ano_base else f"de {nome_k} de {a_mes} para cá"
    titulo = f"Mais da metade dos registros da série tem emissão estimada {desde}"

    area_tudo = curva_d + f"L{xs[-1]:.1f},{T1}L{x0},{T1}Z"
    area_fatia = _trecho(xs, ys, m, k, n) + f"L{xs[-1]:.1f},{T1}L{xs[k]:.1f},{T1}Z"

    g = []
    # grade e linha de base do painel de cima
    for v in (topo / 2, topo):
        y = ya(v)
        g.append(f'<line class="hc-g" x1="{x0}" y1="{y:.1f}" x2="{x1}" y2="{y:.1f}"/>'
                 f'<text class="hc-gt" x="{x0}" y="{y - 5:.1f}">{num(int(v / 1000))} mil</text>')
    g.append(f'<line class="hc-base" x1="{x0}" y1="{T1}" x2="{x1}" y2="{T1}"/>')
    g.append(f'<text class="hc-k" x="{x0}" y="14">ACUMULADO, PELO MÊS DE EMISSÃO</text>')
    g.append(f'<path class="hc-a" d="{area_tudo}"/><path class="hc-a2" d="{area_fatia}"/>')
    g.append(f'<path class="hc-l" d="{curva_d}" pathLength="1"/>')
    # marcador da metade e a anotacao
    xk = xs[k]
    g.append(f'<g class="hc-anot"><line class="hc-mk" x1="{xk:.1f}" y1="{T1}" x2="{xk:.1f}" y2="{T0 + 4}"/>'
             f'<text class="hc-t" x="{xk - 8:.1f}" y="{T0 + 14}" text-anchor="end"><tspan class="hc-bold">{pct(fatia, 0)} dos cadastros</tspan></text>'
             f'<text class="hc-t2" x="{xk - 8:.1f}" y="{T0 + 30}" text-anchor="end">emitidos {desde.replace("de ", "desde ", 1).replace(" para cá", "")}</text></g>')
    # ponto final com pulso e rotulo
    xf, yf = xs[-1], ys[-1]
    g.append(f'<circle class="hc-pulso" cx="{xf:.1f}" cy="{yf:.1f}" r="4"/>'
             f'<circle class="hc-fim" cx="{xf:.1f}" cy="{yf:.1f}" r="4"/>'
             f'<text class="hc-fv" x="{xf + 9:.1f}" y="{yf + 4:.1f}">{num(round(fim / 1000))} mil</text>'
             f'<text class="hc-fd" x="{xf + 9:.1f}" y="{yf + 19:.1f}">{data_br(META["data_base"])[:5]}</text>')

    # painel de baixo: emissoes por mes
    g.append(f'<text class="hc-k" x="{x0}" y="{B0 - 10}">EMISSÕES POR MÊS</text>')
    larg_b = passo_x * 0.68
    pico_i = max((i for i, x in enumerate(s) if x["mes"] not in parciais), key=lambda i: s[i]["novos"])
    for i, x in enumerate(s):
        cx = x0 + passo_x * (i + .5)
        y = yb(x["novos"])
        cls = "hc-b parc" if x["mes"] in parciais else ("hc-b pico" if i == pico_i else "hc-b")
        g.append(f'<rect class="{cls}" style="--i:{i}" x="{cx - larg_b / 2:.1f}" y="{y:.1f}" '
                 f'width="{larg_b:.1f}" height="{B1 - y:.1f}"/>')
    cxp = x0 + passo_x * (pico_i + .5)
    g.append(f'<text class="hc-pv" x="{cxp:.1f}" y="{yb(s[pico_i]["novos"]) - 7:.1f}" text-anchor="middle">'
             f'{num(s[pico_i]["novos"])} em {rotulo_mes(s[pico_i]["mes"], True)}</text>')
    g.append(f'<line class="hc-base" x1="{x0}" y1="{B1}" x2="{x1}" y2="{B1}"/>')
    # eixo X: primeiro, meio e ultimo mes
    for i, anc in ((0, "start"), (n // 2, "middle"), (n - 1, "end")):
        xx = x0 if anc == "start" else (x0 + passo_x * (i + .5) if anc == "middle" else x1)
        g.append(f'<text class="hc-gt" x="{xx:.1f}" y="{B1 + 17}" text-anchor="{anc}">{rotulo_mes(s[i]["mes"], True)}</text>')

    # hover por mes, em HTML por cima do SVG (posicoes em %, o texto fica nitido e do tamanho certo
    # em qualquer tela): linha-guia, ponto na curva e etiqueta com o mes, as emissoes e o acumulado
    ov = []
    alt_m = B1 / H * 100
    for i, x in enumerate(s):
        esq = x0 + passo_x * i
        lado = "d" if i < n * 0.55 else "e"
        rot = rotulo_mes(x["mes"]) + (f" ({status_mes(x)})" if x["mes"] in parciais else "")
        ov.append(f'<div class="hc-m" style="left:{esq / W * 100:.3f}%;width:{passo_x / W * 100:.3f}%;height:{alt_m:.3f}%">'
                  f'<i class="hc-guia" style="top:{(T0 - 6) / B1 * 100:.2f}%"></i>'
                  f'<i class="hc-pto" style="left:{(xs[i + 1] - esq) / passo_x * 100:.2f}%;top:{ys[i + 1] / B1 * 100:.2f}%"></i>'
                  f'<span class="hc-tip {lado}" style="top:{(T0 - 4) / B1 * 100:.2f}%"><b>{rot}</b>'
                  f'{num(x["novos"])} emissões<br>acumulado {num(x["acumulado"])}</span></div>')

    resumo = (f"Dos {num(fim)} registros da série estimada na edição de {_data}, {pct(fatia, 0)} "
              f"têm emissão estimada {desde.replace(' para cá', '')}. O mês completo com mais emissões estimadas foi "
              f"{rotulo_mes(s[pico_i]['mes'])}, com {num(s[pico_i]['novos'])}. A borda inicial e o mês corrente parcial não representam meses completos.")
    svg = (f'<svg class="hc" viewBox="0 0 {W} {H}" role="img" aria-labelledby="hc-tt hc-dd">'
           f'<title id="hc-tt">{esc(titulo)}</title><desc id="hc-dd">{esc(resumo)}</desc>{"".join(g)}</svg>')
    parcial_txt = (f" {rotulo_mes(mes_parcial['mes'])} vai até o dia {int(META['data_base'][8:])}."
                   if mes_parcial else "")
    return (f'\n    <figure class="hc-f">'
            f'<figcaption class="hc-cab"><span class="hc-tit">{esc(titulo)}</span>'
            f'<span class="hc-sub">Registros presentes nesta edição, somados pelo mês de emissão estimado. '
            f'Primeiro cadastro e renovação contam como emissão. Barras vazadas indicam bordas incompletas.</span></figcaption>'
            f'<div class="hc-w">{svg}<div class="hc-ov" aria-hidden="true">{"".join(ov)}</div></div>'
            f'<p class="hc-fonte">Fonte: SISANT/ANAC, base de {_data}.{parcial_txt} '
            f'<a href="#crescimento">Mês a mês na seção 01</a></p></figure>')


HERO_GRAF = grafico_abertura()


def resumo_rapido():
    top_uf = UF_NOME.get(uf_emp[0][0], uf_emp[0][0])
    itens = [
        ("Dimensão do cadastro", f"{num(T)} registros na base de {_data}; {num(_emp)} CNPJs.",
         "#resposta", "Como ler o número"),
        ("Movimento recente" if DIFF else "Emissões estimadas",
         _mov, "#movimento" if DIFF else "#crescimento", "Ver movimento" if DIFF else "Ver série"),
        ("Mercado", f"{pct(dji['qtd'] / T)} dos registros são da DJI; {top_uf} concentra "
         f"{num(uf_emp[0][1])} CNPJs localizados.", "#mercado", "Explorar mercado"),
        ("Agro", f"{num(AGRO['frota_anac']['drones_agricolas'])} drones agrícolas com cadastro vigente "
         f"no recorte da ANAC; {pct(AGRO['cruzamento']['drones_agricolas_com_numero_no_mapa'] / AGRO['frota_anac']['drones_agricolas'])} "
         "com número em registro ativo do MAPA.", "#agro", "Ver cruzamento") if AG else
        ("Uso declarado", f"{num(nao_recreativo)} registros de uso não recreativo pelo prefixo PP.",
         "#uso", "Ver classificação"),
    ]
    return ('<section id="panorama" class="resumo-rapido" aria-labelledby="resumo-t">'
            '<div class="resumo-cab"><span class="k">Leitura rápida</span><h2 id="resumo-t">O Observatório em 60 segundos</h2>'
            f'<p>O que esta edição de {_data} permite concluir. São indicadores de cadastro, não vendas, voos ou demanda comprovada.</p></div>'
            '<div class="resumo-grid">' + "".join(
                f'<div class="resumo-item"><h3>{esc(t)}</h3><p>{esc(v)}</p><a href="{url}">{esc(rot)}</a></div>'
                for t, v, url, rot in itens) + '</div></section>')


ATALHOS = [("Panorama", "#panorama", "Resumo da edição"),
           ("Imprensa", "#imprensa", "Dados e citação"),
           ("Pilotos", "#pilotos", "Modelos e documentação"),
           ("Mercado", "#mercado", "Empresas, marcas e segmentos")]
if AG:
    ATALHOS += [("Agro", "#agro", "ANAC, MAPA e IBGE")]
ATALHOS_HTML = ('<nav class="atalhos" aria-label="Explorar por objetivo">'
                + "".join(f'<a href="{url}"><strong>{esc(t)}</strong><span>{esc(desc)}</span></a>'
                          for t, url, desc in ATALHOS) + '</nav>')
ROTAS_HTML = ('<div class="rotas"><section id="pilotos"><h3>Para pilotos</h3>'
              '<p><a href="#modelos">Modelos cadastrados</a> · <a href="#peso">Faixas de peso e regra dos 250 g</a> · '
              '<a href="#vencimentos">Vencimentos</a> · <a href="https://irlenmenezes.com.br/ferramentas/">Ferramentas gratuitas</a></p>'
              '</section><section id="mercado"><h3>Para decisões de mercado</h3>'
              '<p><a href="#estados">Empresas por sede</a> · <a href="#atividade">Ramos declarados</a> · '
              '<a href="#fabricantes">Fabricantes</a> · <a href="#concentracao">Concentração</a> · '
              '<a href="#historico">Comparação de edições</a>. São sinais para investigar, não demanda comprovada.</p></section></div>')
RESUMO_RAPIDO = resumo_rapido()


FAQ = [
    ("Quantos drones tem no Brasil?",
     f"O arquivo SISANT da ANAC tem {num(T)} registros de drones, na base de {_data}. "
     f"São {num(_pf)} em nome de pessoa física e {num(_pj)} em nome de {num(_emp)} CNPJs. "
     f"{LIMITES_TOTAL} Este Observatório atualiza os números a cada edição."),
    ("Quantos drones existem no Brasil, contando os que não têm cadastro?",
     "O arquivo SISANT não permite responder a isso. Drone sem registro não aparece no arquivo da ANAC; "
     "um equipamento inativo pode continuar com cadastro vigente e um código pode aparecer mais de uma vez. "
     "Qualquer estimativa maior que o cadastro é cálculo de mercado, não registro."),
    ("Quantos drones agrícolas e de pulverização tem no Brasil?",
     f"{num(_agro)} aeronaves do cadastro da ANAC declaram ramo agrícola ou de pulverização, {pct(_agro / T)} da base. "
     f"O ramo é declarado pelo próprio operador. Números maiores que circulam na imprensa, como 35 mil, "
     f"são estimativas e não saem do cadastro da ANAC."),
    ("Quantas empresas têm drone cadastrado no Brasil?",
     f"{num(_emp)} empresas (CNPJ) têm drone cadastrado, somando {num(_pj)} aeronaves. "
     f"{_u[0][0]} concentra {num(_u[0][1])} empresas, seguido de {_u[1][0]} ({num(_u[1][1])}) e {_u[2][0]} ({num(_u[2][1])}). "
     f"O estado vem do CNPJ consultado na Receita Federal, porque o arquivo da ANAC não traz UF."),
    ("Quantos drones cadastrados são da DJI?",
     f"{num(dji['qtd'])} aeronaves, {pct(dji['qtd'] / T)} do cadastro. O modelo mais cadastrado é o "
     f"{_tm['modelo'].title().replace('Dji', 'DJI')} ({num(_tm['qtd'])})."),
    ("Qual o drone mais vendido do Brasil?",
     f"O cadastro da ANAC não registra venda, então não existe ranking oficial de vendas. O que dá para contar é o "
     f"modelo mais cadastrado: o {modelos[0]['modelo'].title().replace('Dji', 'DJI')} ({num(modelos[0]['qtd'])}), "
     f"seguido do {modelos[1]['modelo'].title().replace('Dji', 'DJI')} ({num(modelos[1]['qtd'])}) e do "
     f"{modelos[2]['modelo'].title().replace('Dji', 'DJI')} ({num(modelos[2]['qtd'])}). Como o cadastro vale 24 meses, "
     f"o ranking mostra registros presentes no arquivo desta edição, não voos efetivos nem vendas."),
    ("Quantos drones são cadastrados por mês?",
     f"{_mov} O pico da série foi de {num(pico['novos'])} emissões em {rotulo_mes(pico['mes'])}. "
     f"Emissão estimada soma primeiro cadastro e renovação entre registros presentes na base, não todos os cadastros historicamente emitidos."),
    ("Quantos drones têm até 250 g?",
     f"{num(ate250)} aeronaves, {pct(ate250 / T)} do cadastro, declaram peso máximo de decolagem de até 250 g: "
     f"{num(FAIXAS_PESO[0][1])} abaixo disso e {num(exatos250)} com 250 g exatos. O restante se divide em mais de "
     f"250 g a 2 kg ({num(FAIXAS_PESO[2][1])}), 2 a 25 kg ({num(FAIXAS_PESO[3][1])}) e 25 kg ou mais ({num(FAIXAS_PESO[4][1])})."),
    ("Qual estado tem mais drones no Brasil?",
     f"Entre as empresas, {_u[0][0]}: {num(_u[0][1])} dos {num(sum(n for _, n in uf_emp))} CNPJs com estado identificado ({pct(_u[0][1] / sum(n for _, n in uf_emp))}) têm sede lá. "
     f"Para o total não dá para responder, porque o arquivo da ANAC não informa o estado e o CPF vem mascarado. "
     f"Sede também não diz onde o drone voa."),
    ("Quantos cadastros de drone vencem nos próximos 12 meses?",
     f"{num(soma12)} cadastros vencem nos 12 meses que começam em {rotulo_mes(venc12[0]['mes'])}, com pico em "
     f"{rotulo_mes(venc_pico['mes'])} ({num(venc_pico['qtd'])}). O cadastro no SISANT vale 24 meses."),
    ("O que é o Observatório do Drone no Brasil?",
     "É um observatório de dados abertos sobre drones no Brasil, mantido por Irlen Menezes. Toda semana ele conta o "
     "cadastro de drones da ANAC (SISANT), cruza a frota agrícola com o registro do MAPA e a área plantada do IBGE "
     "e publica os números com método, dados em JSON e código aberto no GitHub. Não é um órgão do governo."),
    ("De onde vêm esses números e com que frequência são atualizados?",
     "Da contagem direta do arquivo público SISANT, da ANAC, sem estimativa de mercado. "
     "O script roda toda semana com a base mais recente, confere a consistência antes de publicar e guarda cada edição. "
     "Os dados consolidados ficam abertos em JSON, com método e código no GitHub."),
]
if AG:
    # mesma regra da secao agro (ramo + modelo de pulverizador, so vigente), para a pagina nao ter dois numeros
    FAQ[2] = (FAQ[2][0], AG["faq_agro"])
    FAQ.insert(3, AG["faq_mapa"])
FAQ_HTML = "".join(f'<div class="q"><h3>{esc(q)}</h3><p>{esc(a)}</p></div>' for q, a in FAQ)
LEIA = [(BOL_SLUG, f"Boletim de {BOL_MES}: " + (BOL_TITULO.split(": ", 1)[1] if ": " in BOL_TITULO else BOL_TITULO))]
if AG:
    LEIA += [(POST_AGRO, "Quantos drones agrícolas da ANAC estão no registro do MAPA, estado por estado"),
             (POST_AGRO_MUN, "Em que cidade estão as empresas de pulverização com drone")]
LEIA += [
    ("frota-drones-brasil-serie-historica-2022-2026", "A série histórica de quatro anos de drone no Brasil"),
    ("quantos-drones-cadastrados-brasil-2026-numeros-sisant", "Quantos drones existem no Brasil: como ler os números do SISANT"),
    ("cadastro-sisant-vencendo-como-renovar-2026", "Cadastro do SISANT venceu? Como renovar"),
    ("cadastro-sisant-drone-passo-a-passo-2026", "Como cadastrar o drone no SISANT, passo a passo"),
]
LEIA_HTML = ('<div class="leia"><h3>Para entender e usar os números</h3><ul>'
             + "".join(f'<li><a href="https://irlenmenezes.com.br/{sl}/">{esc(t)}</a></li>' for sl, t in LEIA)
             + '</ul></div>')

_hoje = META["processado_em"][:10]
_webpage = {
    "@type": "WebPage", "@id": CANONICA + "#webpage", "url": CANONICA, "name": titulo,
    "description": descricao, "inLanguage": "pt-BR",
    "datePublished": "2026-08-05", "dateModified": _hoje,
    "about": {"@id": CANONICA + "#dataset"}, "mainEntity": {"@id": CANONICA + "#dataset"},
    "breadcrumb": {"@id": CANONICA + "#breadcrumb"},
    "isPartOf": {"@type": "WebSite", "name": "Irlen Menezes", "url": "https://irlenmenezes.com.br/"},
    "author": {"@type": "Person", "@id": AUTOR_ID, "name": "Irlen Menezes", "url": "https://irlenmenezes.com.br/sobre/"},
    "publisher": {"@type": "Person", "@id": AUTOR_ID, "name": "Irlen Menezes", "url": "https://irlenmenezes.com.br/sobre/"},
}
if OG_URL:
    _webpage["primaryImageOfPage"] = {"@type": "ImageObject", "url": OG_URL, "width": 1200, "height": 630}
_faq = {"@type": "FAQPage", "@id": CANONICA + "#faq", "inLanguage": "pt-BR",
        "mainEntity": [{"@type": "Question", "name": q,
                        "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in FAQ]}
_crumb = {"@type": "BreadcrumbList", "@id": CANONICA + "#breadcrumb", "name": "Trilha de navegação", "itemListElement": [
    {"@type": "ListItem", "position": 1, "name": "Início", "item": "https://irlenmenezes.com.br/"},
    {"@type": "ListItem", "position": 2, "name": "Ferramentas", "item": "https://irlenmenezes.com.br/ferramentas/"},
    {"@type": "ListItem", "position": 3, "name": "Observatório do Drone no Brasil", "item": CANONICA}]}
_ds["dateModified"] = _hoje
if AG:
    _ds["description"] += AG["ds_desc"]
    _ds["keywords"] = _ds["keywords"] + AG["keywords"]
    _ds["variableMeasured"] = _ds["variableMeasured"] + AG["ds_vars"]
    _ds["isBasedOn"] = [_ds["isBasedOn"]] + AG["ds_base"]
    _ds["measurementTechnique"] += (" Drones agrícolas cruzados com o registro de aviação agrícola do MAPA pelos "
                                    "9 dígitos do número da aeronave e com a área plantada da PAM/IBGE; só agregados.")
jsonld = json.dumps({"@context": "https://schema.org", "@graph": [_webpage, _ds, _faq, _crumb]},
                    ensure_ascii=False, indent=1)

# CSS fora da f-string: chave dupla em folha deste tamanho é fonte garantida de bug.
# Folha editorial (20/09/2026). A anterior (premium navy/amarelo) esta em obs_build.py.bak-20260920-premium.
CSS = """
/* Observatório do Drone: folha editorial (20/09/2026).
   Direção: jornalismo de dados impresso, não dashboard. Papel, serifa nos títulos,
   mono nos números e rótulos, uma tinta e um acento. Nada de gradiente, vidro,
   sombra colorida ou ornamento. Fontes locais (fonts/). */
/* 25/12/2026: fontes de reserva com a métrica das definitivas (sem salto de layout na troca) */
@font-face{font-family:"Inter Reserva";src:local("Arial");ascent-override:90.49%;descent-override:22.56%;line-gap-override:0%;size-adjust:107.06%}
@font-face{font-family:"Plex Reserva";src:local("Consolas");ascent-override:93.96%;descent-override:25.21%;line-gap-override:0%;size-adjust:109.1%}
@font-face{font-family:"Big Shoulders Display";src:url(fonts/big-shoulders-display-800.woff2) format("woff2");font-weight:700 900;font-display:swap}
@font-face{font-family:"IBM Plex Mono";src:url(fonts/ibm-plex-mono-400.woff2) format("woff2");font-weight:400;font-display:swap}
@font-face{font-family:"IBM Plex Mono";src:url(fonts/ibm-plex-mono-500.woff2) format("woff2");font-weight:500;font-display:swap}
@font-face{font-family:"Inter";src:url(fonts/inter-latin.woff2) format("woff2");font-weight:100 900;font-display:swap}
:root{
 --papel:#f2f4f2; --sup:#ffffff; --sup2:#e8ece9;
 --ink:#14181d; --ink2:#56606b; --mudo:#7a848e;
 --borda:#d7dde1; --fio:#c3cbd1; --grade:#dfe5e8; --eixo:#9aa5ad;
 --tinta:#1d5a8a; --acento:#c2410c; --verde:#15803d; --hi:#d9961a;
 --s1:#1d5a8a; --s2:#c2410c; --s3:#15803d;
 --o1:#cfe0ee; --o2:#8fb4d1; --o3:#4f86b0; --o4:#1d5a8a;
 --linkc:#1d5a8a;
 --r-n:#4d8c3e; --r-ne:#7f5500; --r-co:#a584dc; --r-se:#8e3a6e; --r-s:#008caa;
 --cond:"Big Shoulders Display","Barlow Condensed","Arial Narrow","Roboto Condensed",Impact,sans-serif;
 --serif:Inter,"Inter Reserva",system-ui,-apple-system,"Segoe UI",sans-serif;
 --mono:"IBM Plex Mono","Plex Reserva",ui-monospace,Consolas,monospace;
 --sans:Inter,"Inter Reserva",system-ui,-apple-system,"Segoe UI",sans-serif;
 color-scheme:light;
}
@media (prefers-color-scheme:dark){ :root:where(:not([data-theme=light])){__ESCURO__} }
:root[data-theme=dark]{__ESCURO__}

*,*::before,*::after{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-padding-top:70px;-webkit-text-size-adjust:100%}
body{margin:0;background:var(--papel);color:var(--ink);
 font:400 17px/1.65 var(--sans);-webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}
.wrap{width:min(1080px,100% - 40px);margin-inline:auto}
a{color:var(--linkc);text-decoration:underline;text-underline-offset:3px;text-decoration-color:var(--fio)}
a:hover{text-decoration-color:currentColor}
.k{font-family:var(--mono);font-size:12px;font-weight:500;letter-spacing:.12em;text-transform:uppercase;color:var(--ink2)}

/* ---------------------------------------------------------------- hero */
.hero{padding:56px 0 0}
.hero-top{display:flex;justify-content:space-between;gap:24px;align-items:center;flex-wrap:wrap;
 padding-bottom:18px;border-bottom:1px solid var(--ink)}
.hero-top .marca{display:flex;align-items:center;gap:10px;font-family:var(--serif);letter-spacing:-.02em}
.hero-top .marca img{width:26px;height:26px;display:block;flex:none}
.hero-top .marca-t{display:flex;flex-direction:column;gap:1px;line-height:1.2}
.hero-top .marca-n{font-weight:700;font-size:15px}
.hero-top .marca-p{font-family:var(--sans);font-weight:400;font-size:12px;letter-spacing:0;color:var(--ink2)}
@media(min-width:640px){.hero-top .marca-t{flex-direction:row;align-items:baseline;gap:8px}}
.atualiza{margin:0;padding:9px 0;border-bottom:1px solid var(--grade);font-family:var(--mono);font-size:12px;color:var(--ink2)}
.atualiza b{color:var(--ink);font-weight:500}
.tema{margin-left:12px;border:1px solid var(--fio);background:transparent;color:var(--ink);border-radius:999px;padding:4px 12px;font:500 11.5px var(--mono);letter-spacing:.06em;text-transform:uppercase;cursor:pointer}
.tema:hover{border-color:var(--ink)}
.hero-g{display:grid;grid-template-columns:minmax(0,1.04fr) minmax(0,.96fr);gap:52px;align-items:start;
 padding:40px 0 34px;border-bottom:1px solid var(--fio)}
h1{font-family:var(--serif);font-weight:800;font-size:clamp(34px,4.6vw,56px);line-height:1.04;
 letter-spacing:-.03em;margin:18px 0 0;max-width:17ch}
.sub{margin:22px 0 0;font-size:clamp(16px,1.5vw,19px);line-height:1.55;color:var(--ink2);max-width:54ch;
 font-family:var(--serif);font-weight:400}
.fonte{margin:22px 0 0;font-size:13.5px;color:var(--ink2);line-height:1.6;max-width:60ch}
.fonte.autor{margin-top:8px}
.figura{border-left:1px solid var(--fio);padding-left:28px}
.figura .fl{display:block}
.figura .fv{display:block;font-family:var(--cond);font-weight:800;font-size:clamp(64px,8.4vw,112px);
 line-height:.9;letter-spacing:-.01em;margin:6px 0 10px;font-variant-numeric:tabular-nums}
.figura .fd{font-size:14.5px;color:var(--ink2);line-height:1.55;margin:0}
.fdelta{display:inline-block;margin-top:14px;font-family:var(--mono);font-size:12.5px;color:var(--acento);
 border-bottom:1px solid var(--acento);padding-bottom:2px}

/* --------------------------------------------------------------- figuras */
.tiles{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:0;margin-top:0;
 border-bottom:1px solid var(--fio)}
.tile{padding:16px 22px 18px 0;border-top:2px solid var(--ink);border-right:0;margin-right:22px}
.tile:last-child{margin-right:0}
.tile .tl{display:block;font-family:var(--mono);font-size:11.5px;letter-spacing:.08em;text-transform:uppercase;color:var(--ink2)}
.tile .tv{display:block;font-family:var(--cond);font-size:64px;font-weight:800;letter-spacing:0;
 line-height:1;margin:6px 0 6px;color:var(--ink);font-variant-numeric:tabular-nums}
.tile .td{font-size:13px;color:var(--mudo)}

/* ----------------------------------------------------------- índice fixo */
.idx{position:sticky;top:0;z-index:30;background:var(--papel);border-bottom:1px solid var(--fio);padding:0}
.idx-in{display:flex;gap:26px;overflow-x:auto;scrollbar-width:none}
.idx-in::-webkit-scrollbar{display:none}
.idx{padding:10px 0}
.idx-in{gap:6px}
.idx a{white-space:nowrap;font:600 13px var(--serif);color:var(--ink2);text-decoration:none;padding:7px 14px;border-radius:999px;border:1px solid transparent}
.idx a:hover{color:var(--ink);border-color:var(--fio)}
.idx a.on{background:var(--ink);color:var(--papel)}

/* -------------------------------------------------------------- seções */
main{padding-top:8px}
.sec{padding:48px 0 38px;border-bottom:1px solid var(--fio)}
.sec-h{display:grid;grid-template-columns:64px 1fr;gap:20px;margin-bottom:28px}
.sec-n{font-family:var(--mono);font-size:13px;color:var(--acento);padding-top:14px;font-variant-numeric:tabular-nums}
h2{font-family:var(--serif);font-size:clamp(26px,3.2vw,38px);font-weight:800;letter-spacing:-.025em;line-height:1.1;margin:0}
.sec-tag{display:inline-block;margin-top:12px;font-family:var(--mono);font-size:11px;letter-spacing:.1em;
 text-transform:uppercase;color:var(--ink2)}
.chapeu{margin:16px 0 0;font-size:17.5px;line-height:1.6;color:var(--ink);max-width:62ch;font-family:var(--serif)}
.sec-c{padding-left:84px}

/* ------------------------------------------------------ nota de método */
.nota{margin:26px 0 0;padding:14px 0 0;border-top:1px solid var(--grade);max-width:72ch}
.nota-t{display:block;font-family:var(--mono);font-size:11px;letter-spacing:.1em;text-transform:uppercase;color:var(--ink2);margin-bottom:8px}
.nota p{margin:0;font-size:14px;line-height:1.65;color:var(--ink2)}
.nota strong{color:var(--ink);font-weight:600}

/* ------------------------------------------------------ barras e gráficos */
.chw{overflow-x:auto;margin:0 -6px;padding:0 6px}
svg.ch{display:block;width:100%;min-width:640px;height:auto;overflow:visible;font-family:var(--mono)}
.grid{stroke:var(--grade);stroke-width:1;stroke-dasharray:2 4}
.eixo{stroke:var(--eixo);stroke-width:1}
.tick{fill:var(--mudo);font-size:11px;font-family:var(--mono);font-variant-numeric:tabular-nums}
.valor{fill:var(--ink);font-size:12.5px;font-weight:500;font-family:var(--mono)}
.bar{fill:var(--tinta);opacity:.9}
.bar.destaque{fill:var(--hi);opacity:1}
.bar.parcial{fill:none;stroke:var(--tinta);stroke-width:1.2;stroke-dasharray:3 3;opacity:.8}
.col:hover .bar{opacity:1}
.hit{fill:transparent}
.col:hover .hit{fill:var(--ink);opacity:.05}
.linha{fill:none;stroke:var(--tinta);stroke-width:2;stroke-linejoin:round;stroke-linecap:round}
.area{fill:var(--tinta);opacity:.06}
.pt{fill:var(--papel);stroke:var(--tinta);stroke-width:2}
.bhs{display:flex;flex-direction:column;gap:9px}
.bh{display:grid;grid-template-columns:minmax(118px,200px) 1fr minmax(118px,auto);gap:16px;align-items:center}
.bh-l{display:flex;align-items:baseline;gap:9px;font-size:14.5px;color:var(--ink);overflow-wrap:anywhere}
.bh-r{font-family:var(--mono);font-size:11px;color:var(--mudo);font-variant-numeric:tabular-nums;flex:none}
.bh-t{background:transparent;border:0;border-left:1px solid var(--eixo);height:16px;overflow:hidden}
.bh-t i{display:block;height:100%;width:var(--w);min-width:2px}
.bh-v{display:flex;gap:8px;justify-content:flex-end;align-items:baseline;font-family:var(--mono);font-size:13px;font-variant-numeric:tabular-nums}
.bh-v b{font-weight:500;color:var(--ink)}
.sh{color:var(--mudo);font-weight:400;font-size:12px}
i.s1{background:var(--s1)} i.s2{background:var(--s2)} i.s3{background:var(--s3)}
i.o1{background:var(--o1)} i.o2{background:var(--o2)} i.o3{background:var(--o3)} i.o4{background:var(--o4)}
.pilha{display:flex;height:34px;overflow:hidden;gap:2px;background:transparent}
.pilha i{display:block;height:100%}
.lgs{display:flex;flex-wrap:wrap;gap:8px 26px;margin-top:14px}
.lg{display:flex;align-items:center;gap:8px;font-size:13.5px;color:var(--ink2)}
.lg i{width:10px;height:10px;flex:none}
.lg b{color:var(--ink);font-family:var(--mono);font-variant-numeric:tabular-nums;font-weight:500}

/* -------------------------------------------------------------- tabelas */
details{margin:22px 0 0;border-top:1px solid var(--grade)}
summary{cursor:pointer;font-family:var(--mono);font-size:12px;letter-spacing:.06em;text-transform:uppercase;
 color:var(--ink2);padding:13px 0;list-style:none;display:flex;align-items:center;gap:9px}
summary::-webkit-details-marker{display:none}
summary::before{content:"";width:6px;height:6px;flex:none;border-right:1.5px solid currentColor;border-bottom:1.5px solid currentColor;
 transform:rotate(-45deg);transition:transform .2s}
details[open] summary::before{transform:rotate(45deg)}
summary:hover{color:var(--ink)}
.tw{overflow-x:auto}
.tw+.tw{margin-top:18px}
table{border-collapse:collapse;width:100%;font-size:13.5px;min-width:440px}
caption{caption-side:bottom;text-align:left;padding:10px 0;font-size:12.5px;color:var(--mudo);line-height:1.55}
th,td{padding:9px 12px;text-align:left;border-bottom:1px solid var(--grade)}
th{font-family:var(--mono);font-weight:500;color:var(--ink2);font-size:11px;letter-spacing:.06em;text-transform:uppercase;
 border-bottom:1px solid var(--ink);background:transparent}
td.n,th.n{text-align:right;font-family:var(--mono);font-variant-numeric:tabular-nums}
tbody tr:last-child td{border-bottom:none}
tbody tr:hover{background:var(--sup2)}

/* --------------------------------------------------------- metodologia */
#metodologia ol{margin:0;padding-left:22px}
#metodologia li{margin-bottom:13px;color:var(--ink2);line-height:1.66}
#metodologia li::marker{color:var(--acento);font-family:var(--mono)}
#metodologia strong{color:var(--ink);font-weight:600}
/* ------------------------------------------------ dados, versoes, citacao */
.dados-g{display:grid;grid-template-columns:1.2fr 1fr;gap:34px 48px}
.dados-g h3{font-family:var(--mono);font-size:11.5px;letter-spacing:.08em;text-transform:uppercase;color:var(--ink2);font-weight:500;margin:0 0 10px}
.dados-g h3+ul+h3{margin-top:22px}
.ficha{display:grid;grid-template-columns:max-content 1fr;gap:8px 18px;margin:0;font-size:14.5px;line-height:1.55}
.ficha dt{font-family:var(--mono);font-size:12px;color:var(--mudo);padding-top:2px}
.ficha dd{margin:0;color:var(--ink)}
.ficha a,.edicoes a,.citar a{color:var(--linkc);text-decoration:underline;text-decoration-color:var(--fio);text-underline-offset:3px}
.edicoes{list-style:none;margin:0;padding:0;font-size:14.5px;line-height:1.6}
.edicoes li{padding:5px 0;border-top:1px solid var(--grade)}
.edicoes li:first-child{border-top:0;padding-top:0}
.edicoes .k{font-family:var(--mono);font-size:12px;color:var(--acento);margin-right:8px}
@media(max-width:760px){.dados-g{grid-template-columns:1fr}}
.citar{margin-top:26px;padding:20px 0 0;border-top:1px solid var(--ink);font-size:14px;line-height:1.65;color:var(--ink2);max-width:72ch}
.citar b{color:var(--ink)}
.citar code{display:block;margin-top:10px;padding:12px 14px;border-left:2px solid var(--acento);background:var(--sup2);color:var(--ink);
 font-family:var(--mono);font-size:12.5px;line-height:1.65;overflow-wrap:anywhere}
footer{margin-top:0;padding:34px 0 60px;font-size:13.5px;color:var(--ink2)}
footer p{margin:0 0 6px}

/* ------------------------------------------------------------- mapa em grade */
.mapa{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,.9fr);gap:36px;align-items:start;margin:4px 0 30px}
.mapa svg{width:100%;height:auto;display:block}
.mapa .ut text{font-family:var(--mono);pointer-events:none}
.mapa .ut rect{stroke:var(--papel);stroke-width:2}
.reg{margin:0;padding:0;list-style:none}
.reg li{display:grid;grid-template-columns:minmax(96px,max-content) 1fr;gap:6px 18px;align-items:center;padding:12px 0;border-top:1px solid var(--grade)}
.reg li:first-child{border-top:2px solid var(--ink)}
.reg .rn{font-family:var(--cond);font-weight:800;font-size:44px;line-height:1;color:color-mix(in srgb,var(--c) 82%,#000);white-space:nowrap}
.reg li>div{min-width:0}
.reg b{display:block;font-size:15px}
.reg span{font-family:var(--mono);font-size:11px;color:var(--ink2);letter-spacing:.04em}
.mapa-nota{font-family:var(--mono);font-size:11.5px;color:var(--mudo);margin:10px 0 0}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme=light])) .reg .rn{color:color-mix(in srgb,var(--c) 55%,#fff)}}
:root[data-theme=dark] .reg .rn{color:color-mix(in srgb,var(--c) 55%,#fff)}
@media(max-width:760px){.mapa{grid-template-columns:1fr}.reg li{grid-template-columns:1fr;gap:2px}.reg .rn{font-size:40px}.ficha{grid-template-columns:1fr;gap:2px}.ficha dd{overflow-wrap:anywhere;margin-bottom:10px}}
/* ---------------------------------------------------------------- movimento */
@keyframes preenche{from{width:0}to{width:var(--w)}}
@media (prefers-reduced-motion:no-preference){
 .bh-t i{animation:preenche .7s cubic-bezier(.22,.7,.25,1) both;animation-delay:calc(var(--i,0)*40ms)}
}
@media (prefers-reduced-motion:reduce){
 *,*::before,*::after{animation-duration:.001ms!important;animation-iteration-count:1!important;transition-duration:.001ms!important;scroll-behavior:auto!important}
}

/* resposta direta + perguntas (02/11/2026) */
/* 21/11/2026: a caixa com barra laranja (cara de IA) virou texto com fio fino; o grafico de abertura
   animado (dois paineis, mesmo eixo X) ocupa a coluna da direita, abaixo do numero */
.resp{margin:22px 0 0;max-width:58ch;padding-top:18px;border-top:1px solid var(--fio)}
.resp-t{margin:0;font-size:clamp(16px,1.45vw,18px);line-height:1.6;color:var(--ink)}
.resp-t strong{font-weight:800}
.hc-f{margin:24px 0 0;padding-top:18px;border-top:1px solid var(--fio)}
.hc-cab{display:block}
.hc-tit{display:block;font-family:var(--serif);font-weight:800;font-size:clamp(17px,1.45vw,19px);line-height:1.28;letter-spacing:-.012em;color:var(--ink)}
.hc-sub{display:block;margin-top:6px;font-size:13px;line-height:1.5;color:var(--ink2)}
.hc-w{position:relative;margin-top:14px}
svg.hc{display:block;width:100%;height:auto;overflow:visible;font-family:var(--mono);font-variant-numeric:tabular-nums}
.hc-g{stroke:var(--grade);stroke-width:1;stroke-dasharray:2 4}
.hc-base{stroke:var(--eixo);stroke-width:1}
.hc-gt{fill:var(--mudo);font-size:11px}
.hc-k{fill:var(--ink2);font-size:10.5px;letter-spacing:.08em}
.hc-a{fill:var(--tinta);opacity:.07}
.hc-a2{fill:var(--tinta);opacity:.2}
.hc-l{fill:none;stroke:var(--tinta);stroke-width:2.4;stroke-linejoin:round;stroke-linecap:round}
.hc-mk{stroke:var(--ink2);stroke-width:1;stroke-dasharray:2 3}
.hc-t{fill:var(--ink);font-size:12px}
.hc-t2{fill:var(--ink2);font-size:11.5px}
.hc-bold{font-weight:600}
.hc-fim{fill:var(--tinta);stroke:var(--papel);stroke-width:2}
.hc-pulso{fill:none;stroke:var(--tinta);stroke-width:1.5;opacity:0}
.hc-fv{fill:var(--ink);font-size:13px;font-weight:600}
.hc-fd{fill:var(--mudo);font-size:11px}
.hc-b{fill:var(--tinta);opacity:.42}
.hc-b.pico{fill:var(--hi);opacity:1}
.hc-b.parc{fill:none;stroke:var(--tinta);stroke-width:1;stroke-dasharray:2 2;opacity:.75}
.hc-pv{fill:var(--ink);font-size:11.5px;font-weight:500}
.hc-fonte{margin:8px 0 0;font-family:var(--mono);font-size:11.5px;line-height:1.5;color:var(--mudo)}
.hc-fonte a{color:var(--linkc)}
.hc-ov{position:absolute;inset:0}
.hc-m{position:absolute;top:0;cursor:crosshair;-webkit-tap-highlight-color:transparent}
.hc-guia{position:absolute;left:50%;bottom:0;width:1px;margin-left:-.5px;background:var(--ink2);opacity:0}
.hc-pto{position:absolute;width:10px;height:10px;margin:-5px 0 0 -5px;box-sizing:border-box;border:2px solid var(--tinta);
 background:var(--papel);border-radius:50%;opacity:0}
.hc-tip{position:absolute;z-index:2;white-space:nowrap;font:400 12px/1.45 var(--mono);color:var(--ink2);background:var(--papel);
 border:1px solid var(--fio);border-radius:4px;padding:6px 9px;opacity:0;pointer-events:none;font-variant-numeric:tabular-nums}
.hc-tip b{display:block;color:var(--ink);font-weight:600}
.hc-tip.d{left:calc(50% + 10px)} .hc-tip.e{right:calc(50% + 10px)}
.hc-m:hover .hc-guia{opacity:.5}
.hc-m:hover .hc-pto,.hc-m:hover .hc-tip{opacity:1}
.hc-w:hover .hc-anot{opacity:.15;transition:opacity .2s}
@media (prefers-reduced-motion:no-preference){
 .hc-l{stroke-dasharray:1;stroke-dashoffset:1;animation:hc-traco 1.9s cubic-bezier(.33,.7,.2,1) .25s forwards}
 .hc-a,.hc-a2{animation:hc-surge 1s ease-out 1.25s backwards}
 .hc-b{transform-box:fill-box;transform-origin:center bottom;animation:hc-sobe .55s cubic-bezier(.2,.7,.2,1) backwards;animation-delay:calc(.3s + var(--i) * 30ms)}
 .hc-anot,.hc-pv{animation:hc-surge .6s ease-out 1.95s backwards}
 .hc-fim,.hc-fv,.hc-fd{animation:hc-surge .4s ease-out 2.05s backwards}
 .hc-pulso{transform-box:fill-box;transform-origin:center;animation:hc-pulso 1.6s ease-out 2.2s 3}
}
@keyframes hc-traco{to{stroke-dashoffset:0}}
@keyframes hc-surge{from{opacity:0}}
@keyframes hc-sobe{from{transform:scaleY(0)}}
@keyframes hc-pulso{0%{opacity:.8;transform:scale(1)}100%{opacity:0;transform:scale(3.4)}}
.faq{display:grid;gap:0;max-width:74ch}
.faq .q{padding:18px 0;border-top:1px solid var(--fio)}
.faq .q:first-child{border-top:0;padding-top:0}
.faq h3{margin:0 0 6px;font-family:var(--serif);font-weight:700;font-size:19px;line-height:1.3;letter-spacing:-.01em}
.faq p{margin:0;font-size:16.5px;line-height:1.65;color:var(--ink2)}
.leia{margin-top:30px;padding:18px 20px;border:1px solid var(--borda);border-radius:10px;background:var(--sup);max-width:74ch}
.leia h3{margin:0 0 10px;font:500 12px var(--mono);letter-spacing:.08em;text-transform:uppercase;color:var(--ink2)}
.leia ul{margin:0;padding-left:18px}
.leia li{margin:6px 0;font-size:15.5px;line-height:1.5}
/* ---------------------------------------------------------------- mobile */
@media(max-width:900px){ .hero-g{grid-template-columns:1fr;gap:26px} .figura{border-left:0;padding-left:0;border-top:1px solid var(--fio);padding-top:22px} .tiles{grid-template-columns:repeat(2,minmax(0,1fr))} .tile:nth-child(2){border-right:0} .tile:nth-child(3){padding-left:0;border-top:1px solid var(--grade)} .tile:nth-child(4){border-top:1px solid var(--grade)} }
@media(max-width:700px){
 .wrap{width:min(1080px,100% - 32px)}
 .hero{padding:34px 0 0}
 .sec{padding:38px 0 30px}
 .sec-h{grid-template-columns:1fr;gap:6px;margin-bottom:20px}
 .sec-n{padding-top:0}
 .sec-c{padding-left:0}
 .bh{grid-template-columns:1fr;gap:5px}
 .bh-v{justify-content:flex-start}
 .chapeu{font-size:17px}
 .tile .tv{font-size:32px}
}
@media print{.idx,details,footer{display:none}}

/* ---- dock inferior (mobile) estilo Politicometro ---- */
.dock,.sheet{display:none}
@media (max-width:900px){
 .idx{display:none}
 body{padding-bottom:calc(92px + env(safe-area-inset-bottom,0px))}
 .dock{position:fixed;left:0;right:0;bottom:0;z-index:60;display:grid;grid-template-columns:repeat(5,1fr);align-items:end;
  background:var(--sup);border-top:1px solid var(--fio);padding:6px 4px calc(8px + env(safe-area-inset-bottom,0px));box-shadow:0 -6px 20px rgba(0,0,0,.08)}
 .dock a{display:flex;flex-direction:column;align-items:center;gap:3px;min-height:52px;padding:2px 2px 0;color:var(--ink2);
  text-decoration:none;font:600 11.5px/1.15 var(--sans);text-align:center;-webkit-tap-highlight-color:transparent}
 .dock .ic{display:grid;place-items:center;width:52px;height:30px;border-radius:999px;transition:background .15s}
 .dock .ic svg{width:22px;height:22px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
 .dock a.on{color:var(--ink)}
 .dock a.on .ic{background:var(--sup2)}
 .dock a.on .lb{font-weight:700}
 .dock a:focus-visible{outline:2px solid var(--tinta);outline-offset:2px;border-radius:10px}
 .dock .mais{margin-top:-30px;color:var(--ink)}
 .dock .mais .ic{width:58px;height:58px;border-radius:50%;background:var(--ink);color:var(--papel);
  box-shadow:0 0 0 4px var(--sup),0 0 0 5px var(--fio),0 8px 20px rgba(0,0,0,.28)}
 .dock .mais.on .ic{background:var(--ink)}
 .dock .mais .ic svg{width:26px;height:26px;stroke-width:2.2}
 .dock .mais .lb{margin-top:5px}
 .sheet{position:fixed;inset:0;z-index:70}
 .sheet:target,.sheet.aberto{display:block}
 .sheet-bg{position:absolute;inset:0;background:rgba(10,14,18,.55)}
 .sheet-in{position:absolute;left:0;right:0;bottom:0;max-height:82vh;overflow:auto;background:var(--sup);border-radius:18px 18px 0 0;
  padding:16px 16px calc(24px + env(safe-area-inset-bottom,0px));box-shadow:0 -10px 30px rgba(0,0,0,.3);animation:obs-up .22s ease-out}
 .sheet-h{display:flex;justify-content:space-between;align-items:center;margin-bottom:12px}
 .sheet-h h2{font:600 17px var(--sans);margin:0;color:var(--ink)}
 .sheet-x{font-size:28px;line-height:1;color:var(--ink2);padding:4px 12px;text-decoration:none}
 .sheet-g{display:grid;grid-template-columns:1fr 1fr;gap:8px}
 .sheet-g a{display:flex;gap:10px;align-items:baseline;padding:13px 12px;border:1px solid var(--fio);border-radius:12px;
  color:var(--ink);text-decoration:none;font:600 14px/1.25 var(--sans)}
 .sheet-g a span{font:500 11px var(--mono);color:var(--mudo)}
 .sheet-g a:focus-visible{outline:2px solid var(--tinta);outline-offset:2px}
}
@keyframes obs-up{from{transform:translateY(24px);opacity:.4}to{transform:none;opacity:1}}
@media (prefers-reduced-motion:reduce){.sheet-in{animation:none}.dock .ic{transition:none}}
@media print{.dock,.sheet{display:none!important}}
"""

ESCURO = ("--papel:#0f1317;--sup:#161b20;--sup2:#1d242b;"
          "--ink:#eef1f3;--ink2:#a9b3bc;--mudo:#7d8791;"
          "--borda:#2a323a;--fio:#37414a;--grade:#222a31;--eixo:#56626c;"
          "--tinta:#7fb3dc;--acento:#f08a52;--verde:#5fc27f;--hi:#e8ae3c;"
          "--s1:#7fb3dc;--s2:#f08a52;--s3:#5fc27f;"
          "--o1:#27394a;--o2:#3f6788;--o3:#6aa0cc;--o4:#b5d4ec;"
          "--linkc:#9ccbf0;color-scheme:dark;")
CSS = CSS.replace("__ESCURO__", ESCURO)
if AG:
    CSS += AG["css"]

# ------------------------------------------------ compartilhar, citar e embedar (20/11/2026)
OG_META = ""
if OG_URL:
    _og_alt = f"Cadastro de drones no Brasil: {num(T)} registros no arquivo da ANAC, base de {data_br(META['data_base'])}. Observatório do Drone no Brasil."
    OG_META = (f'<meta property="og:image" content="{OG_URL}">\n'
               f'<meta property="og:image:secure_url" content="{OG_URL}">\n'
               '<meta property="og:image:type" content="image/png">\n'
               '<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n'
               f'<meta property="og:image:alt" content="{esc(_og_alt)}">\n'
               f'<meta name="twitter:image" content="{OG_URL}">\n'
               f'<meta name="twitter:image:alt" content="{esc(_og_alt)}">\n')

CSV_LINKS = " · ".join(f'<a href="csv/{arq}.csv" download>{rot}</a>' for arq, rot in CSVS)

# Frase e selo prontos para colar. O link é o que importa: cada site que cola leva o leitor (e
# o robô de busca) para a página com a base mais nova, em vez de cada um escrever o crédito do seu jeito.
_frase_html = (f'Segundo o <a href="{CANONICA}">Observatório do Drone no Brasil</a>, o país tem '
               f'{num(T)} registros no cadastro de drones da ANAC (base de {data_br(META["data_base"])}).')
_selo_alt = "Cadastro de drones no Brasil: total de registros no arquivo da ANAC, atualizado pelo Observatório do Drone"
_selo_html = (f'<a href="{CANONICA}"><img src="{CANONICA}selo.png" width="320" height="100" '
              f'alt="{_selo_alt}" loading="lazy"></a>')
_selo_bloco = (f'''<div>
     <span class="k">Selo que se atualiza sozinho</span>
     <div class="usar-prev usar-selo"><a href="{CANONICA}"><img src="selo.png?v={META['data_base']}" width="320" height="100" alt="{_selo_alt}" loading="lazy" decoding="async"></a></div>
     <textarea id="cod-selo" readonly rows="4" spellcheck="false" aria-label="Código HTML do selo">{esc(_selo_html)}</textarea>
     <button type="button" class="copiar" data-alvo="cod-selo" hidden>Copiar código do selo</button>
    </div>''') if TEM_SELO else ""
USAR_HTML = f'''<div class="usar" id="usar">
    <h3>Use este número no seu site</h3>
    <p>Copie e cole onde for citar. O link leva o leitor para a base mais nova, e o selo troca o número
     sozinho a cada atualização, sem você precisar editar nada.</p>
    <div class="usar-g">
    <div>
     <span class="k">Frase com link</span>
     <p class="usar-prev">{_frase_html}</p>
     <textarea id="cod-frase" readonly rows="4" spellcheck="false" aria-label="Código HTML da frase com link">{esc(_frase_html)}</textarea>
     <button type="button" class="copiar" data-alvo="cod-frase" hidden>Copiar código da frase</button>
    </div>
    {_selo_bloco}
    </div>
   </div>'''

CSS += """
/* rotas editoriais e resumo (30/12/2026), sem dependência de JS */
.atalhos{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin:22px 0}
.atalhos a{display:flex;flex-direction:column;gap:3px;min-height:66px;padding:10px 13px;border:1px solid var(--fio);
 background:var(--sup);border-radius:8px;text-decoration:none;color:var(--ink)}
.atalhos a:hover{border-color:var(--tinta)}
.atalhos a strong{font-size:15px}.atalhos a span{font-size:12px;color:var(--ink2)}
.atalhos a:focus-visible,.resumo-rapido a:focus-visible,.rotas a:focus-visible,.comp-g select:focus-visible{outline:2px solid var(--tinta);outline-offset:2px}
.resumo-rapido{padding:20px 0 24px;border-bottom:1px solid var(--fio)}
.resumo-cab p{color:var(--ink2);margin:10px 0 18px;font-size:15px;max-width:74ch}
.resumo-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.resumo-item{padding:15px 18px;border:1px solid var(--borda);background:var(--sup);border-radius:8px;min-width:0}
.resumo-item h3,.rotas h3{font:700 17px/1.35 var(--serif);margin:0 0 8px}
.resumo-item p,.rotas p{font-size:14.5px;margin:0 0 10px;color:var(--ink2)}
.resumo-item a,.sec-recursos{font-size:13px}
.rotas{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px;margin:20px 0}
.rotas section{padding:14px 0;border-top:1px solid var(--fio)}
.comp-g{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:12px 0}
.comp-g[hidden]{display:none}
.comp-g label{display:block;font-size:14px;font-weight:600}
.comp-g select{display:block;width:100%;max-width:100%;min-height:44px;border:1px solid var(--fio);background:var(--sup);color:var(--ink);padding:8px;font:inherit;margin-top:4px}
#comp-resultado{font-size:14px;color:var(--ink2)}
.imprensa-recursos{padding:18px 0;margin-bottom:20px;border-bottom:1px solid var(--fio)}
.imprensa-recursos h3{margin:0 0 8px;font:700 20px var(--serif)}
.imprensa-recursos p{margin:10px 0;font-size:15px;max-width:74ch}
.imprensa-recursos textarea{width:100%;max-width:74ch;min-height:96px;padding:10px;background:var(--sup2);border:1px solid var(--fio);color:var(--ink);font:13px/1.5 var(--mono)}
.imprensa-recursos ul{padding-left:18px;font-size:14px}
@media(max-width:600px){.resumo-grid,.rotas,.comp-g{grid-template-columns:1fr}.atalhos{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media print{.atalhos,.comp-g,.copiar{display:none!important}}
/* usar este número (20/11/2026) */
.usar{margin-top:30px;padding-top:20px;border-top:1px solid var(--ink);max-width:980px}
.usar h3{font-family:var(--mono);font-size:11.5px;letter-spacing:.08em;text-transform:uppercase;color:var(--ink2);font-weight:500;margin:0 0 8px}
.usar>p{margin:0 0 18px;font-size:14.5px;color:var(--ink2);max-width:72ch;line-height:1.6}
.usar-g{display:grid;grid-template-columns:1fr 1fr;gap:26px 40px}
.usar-g>div{display:flex;flex-direction:column;gap:10px;min-width:0}
.usar-prev{margin:0;padding:14px 16px;background:var(--sup);border:1px solid var(--borda);font-size:15px;line-height:1.55;color:var(--ink)}
.usar-selo{display:flex;align-items:center;min-height:130px}
.usar-selo img{display:block;max-width:100%;height:auto}
.usar textarea{width:100%;resize:vertical;padding:10px 12px;border:1px solid var(--borda);border-left:2px solid var(--acento);
 background:var(--sup2);color:var(--ink);font:12px/1.6 var(--mono);overflow-wrap:anywhere}
.usar textarea:focus-visible{outline:2px solid var(--tinta);outline-offset:1px}
.copiar{align-self:flex-start;min-height:44px;padding:0 16px;border:1px solid var(--ink);background:transparent;color:var(--ink);
 font:500 12px var(--mono);letter-spacing:.06em;text-transform:uppercase;cursor:pointer}
.copiar:hover{background:var(--ink);color:var(--papel)}
.copiar:focus-visible{outline:2px solid var(--tinta);outline-offset:2px}
.mudo{color:var(--mudo);font-size:13px}
@media(max-width:760px){.usar-g{grid-template-columns:1fr}}
@media print{.copiar{display:none}}
"""

JS = """<script>
(function(){[].forEach.call(document.querySelectorAll(".copiar"),function(b){var t=document.getElementById(b.getAttribute("data-alvo"));if(!t)return;b.hidden=false;var rot=b.textContent;
b.addEventListener("click",function(){t.select();var ok=function(){b.textContent="Copiado";setTimeout(function(){b.textContent=rot},1800)};
if(navigator.clipboard&&window.isSecureContext){navigator.clipboard.writeText(t.value).then(ok,function(){try{document.execCommand("copy");ok()}catch(e){}})}else{try{document.execCommand("copy");ok()}catch(e){}}})})})();
(function(){var r=document.documentElement,b=document.getElementById("tema");
try{var t=localStorage.getItem("obs-tema");if(t)r.setAttribute("data-theme",t)}catch(e){}
if(b)b.addEventListener("click",function(){var dk=r.getAttribute("data-theme")==="dark"||(!r.getAttribute("data-theme")&&matchMedia("(prefers-color-scheme:dark)").matches);var n=dk?"light":"dark";r.setAttribute("data-theme",n);try{localStorage.setItem("obs-tema",n)}catch(e){}});
var links=[].slice.call(document.querySelectorAll(".idx a")),secs=links.map(function(a){return document.querySelector(a.getAttribute("href"))});
if("IntersectionObserver" in window){var io=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){links.forEach(function(a){a.classList.toggle("on",a.getAttribute("href")==="#"+e.target.id)})}})},{rootMargin:"-30% 0px -60% 0px"});secs.forEach(function(s){s&&io.observe(s)})}
})();

(function(){var g=document.getElementById("comp-modelos"),a=document.getElementById("modelo-a"),b=document.getElementById("modelo-b"),out=document.getElementById("comp-resultado");
if(!g||!a||!b||!out)return;g.hidden=false;b.selectedIndex=1;
function mostra(){var x=a.options[a.selectedIndex],y=b.options[b.selectedIndex];var n=new Intl.NumberFormat("pt-BR");
out.textContent=x.dataset.modelo+": "+n.format(Number(x.value))+" registros; "+y.dataset.modelo+": "+n.format(Number(y.value))+" registros."}
a.addEventListener("change",mostra);b.addEventListener("change",mostra);mostra();
})();
(function(){var d=document.querySelector(".dock");if(!d)return;
var sh=document.getElementById("explorar"),mais=d.querySelector(".mais");
function abre(){sh.classList.add("aberto");mais.setAttribute("aria-expanded","true");document.body.style.overflow="hidden";var f=sh.querySelector(".sheet-g a");if(f)f.focus()}
function fecha(){sh.classList.remove("aberto");mais.setAttribute("aria-expanded","false");document.body.style.overflow="";if(location.hash==="#explorar")history.replaceState(null,"",location.pathname+location.search);mais.focus()}
mais.addEventListener("click",function(e){e.preventDefault();sh.classList.contains("aberto")?fecha():abre()});
sh.addEventListener("click",function(e){var a=e.target.closest("a");if(!a)return;if(a.classList.contains("sheet-bg")||a.classList.contains("sheet-x")){e.preventDefault();fecha()}else{sh.classList.remove("aberto");mais.setAttribute("aria-expanded","false");document.body.style.overflow=""}});
document.addEventListener("keydown",function(e){if(e.key==="Escape"&&sh.classList.contains("aberto"))fecha()});
var abas=[].slice.call(d.querySelectorAll("a[data-s]")),ids=abas.map(function(a){return a.getAttribute("data-s")});
var ordem=[].slice.call(document.querySelectorAll("main .sec")).map(function(s){return s.id});ordem.unshift("topo");
function atual(){var y=innerHeight*0.35,cur="topo";ordem.forEach(function(id){var el=document.getElementById(id);if(el&&el.getBoundingClientRect().top<=y)cur=id});return cur}
var tick=false;function marca(){tick=false;var c=atual(),achou=ids.indexOf(c)>-1;abas.forEach(function(a){var on=a.getAttribute("data-s")===c;a.classList.toggle("on",on);if(on)a.setAttribute("aria-current","true");else a.removeAttribute("aria-current")});mais.classList.toggle("on",!achou)}
addEventListener("scroll",function(){if(!tick){tick=true;requestAnimationFrame(marca)}},{passive:true});addEventListener("resize",marca);marca();
})();
</script>"""

html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{titulo}</title>
<meta name="description" content="{esc(descricao)}">
<link rel="canonical" href="{CANONICA}">
<meta property="og:type" content="website">
<meta property="og:title" content="{esc(og_titulo)}">
<meta property="og:description" content="{esc(descricao)}">
<meta property="og:url" content="{CANONICA}">
<meta property="og:locale" content="pt_BR">
<meta name="twitter:card" content="summary_large_image">
{OG_META}<meta name="theme-color" content="#f2f4f2">
<meta name="robots" content="index,follow,max-snippet:-1,max-image-preview:large,max-video-preview:-1">
<meta name="author" content="Irlen Menezes">
<meta property="og:site_name" content="Irlen Menezes">
<meta property="article:modified_time" content="{_hoje}">
<link rel="alternate" type="application/json" href="observatorio-drone-brasil.json" title="Dados consolidados (JSON)">
<link rel="alternate" type="text/plain" href="llms.txt" title="Resumo em texto desta edição">
<link rel="icon" href="{ICONE}-32x32.png" sizes="32x32">
<link rel="icon" href="{ICONE}-192x192.png" sizes="192x192">
<link rel="apple-touch-icon" href="{ICONE}-180x180.png">
<link rel="preload" href="fonts/inter-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="fonts/ibm-plex-mono-500.woff2" as="font" type="font/woff2" crossorigin>
<script type="application/ld+json">{jsonld}</script>
<style>{CSS}</style>
</head>
<body>

<span id="topo"></span>
<header class="hero">
 <div class="wrap">
  <div class="hero-top">
   <span class="marca"><img src="irlen-mark.webp" width="26" height="26" alt="" decoding="async"><span class="marca-t"><span class="marca-n">Observatório do Drone no Brasil</span><span class="marca-p">por Irlen Menezes</span></span></span>
   <span><span class="k">Dados abertos</span><button class="tema" id="tema" type="button" aria-label="Alternar tema claro e escuro">Tema</button></span>
  </div>
  <p class="atualiza">Dados oficiais da ANAC, base de <b>{data_br(META['data_base'])}</b> · apurado em <b>{data_br(META['processado_em'][:10])}</b> · <a href="#metodologia">como apuramos</a> · <a href="#usar">citar este número</a></p>
  <div class="hero-g">
   <div>
    <span class="k">Relatório de cadastro · SISANT</span>
    <h1>Quantos drones tem no Brasil?</h1>
    <div class="resp" id="resposta">
     <p class="resp-t">{RESPOSTA}</p>
    </div>
    <p class="sub">O Observatório do Drone no Brasil analisa, linha a linha, o arquivo público da ANAC{", e cruza a parte agro com o MAPA e o IBGE" if AG else ""}. {POR_EXTENSO.get(N_RECORTES, N_RECORTES)} recortes, cada um com o método
     declarado embaixo do gráfico, e os dados consolidados para baixar e conferir.</p>
    <p class="fonte">Fonte primária:
     <a href="https://www.gov.br/anac/pt-br/assuntos/regulados/aeronaves/drones" rel="noopener">SISANT / ANAC</a>,
     {num(META['registros'])} registros. Localização por estado cruzada com a Receita Federal.{AG["fonte"] if AG else ""}</p>
    <p class="fonte autor">Apuração de <a href="https://irlenmenezes.com.br/sobre/" rel="author">Irlen Menezes</a>,
     cientista de dados formado pela PUC Minas, com experiência em legislação e regulação de drones no Brasil.</p>
   </div>
   <div class="figura">
    <span class="fl k">Registros de drones no SISANT</span>
    <strong class="fv">{num(T)}</strong>
    <p class="fd">{num(RES['pf'])} registros em nome de pessoa física e {num(RES['pj'])} em CNPJ,
     distribuídos entre {num(RES['cnpjs'])} CNPJs.</p>
    {HERO_GRAF}
   </div>
  </div>
 </div>
</header>

<div class="wrap"><div class="tiles">{tiles_html}</div>{ATALHOS_HTML}{RESUMO_RAPIDO}{ROTAS_HTML}</div>

<nav class="idx" aria-label="Seções do relatório">
 <div class="wrap idx-in">{indice}</div>
</nav>

<main class="wrap">
 {"".join(secoes)}

 <section id="perguntas" class="sec">
  <div class="sec-h"><span class="sec-n">{N_RECORTES + 1:02d}</span><div class="sec-t">
   <h2>Perguntas frequentes: quantos drones tem no Brasil</h2>
   <span class="sec-tag">Respostas diretas</span>
   <p class="chapeu">As respostas saem dos mesmos números da página e mudam junto com a base, toda semana.</p>
  </div></div>
  <div class="sec-c"><div class="faq">{FAQ_HTML}</div>{LEIA_HTML}</div>
 </section>

 <section id="metodologia" class="sec">
  <div class="sec-h"><span class="sec-n">{N_RECORTES + 2:02d}</span><div class="sec-t">
   <h2>Como estes números foram apurados</h2>
   <span class="sec-tag">Transparência</span>
   <p class="chapeu">Nada aqui vem de estimativa de mercado ou de release. Tudo sai do arquivo
    público da ANAC, processado por script. O que é medido e o que é derivado está separado.</p>
  </div></div>
  <div class="sec-c">
  <ol>
   <li><strong>Fonte.</strong> Arquivo SISANT da ANAC, base de {data_br(META['data_base'])},
    com {num(META['registros'])} registros. O arquivo traz código da aeronave, validade,
    operador, CPF ou CNPJ, tipo de uso, fabricante, modelo, número de série, peso máximo de
    decolagem e ramo de atividade. É um cadastro de <strong>aeronaves</strong>: cada linha é um
    registro, não necessariamente uma aeronave distinta, uma pessoa, uma venda ou um voo.
    A comparação de movimento deduplica códigos; os demais recortes descrevem as linhas da edição.</li>
   <li><strong>O que cadastro permite e não permite concluir.</strong> Permite: quantos registros
    constam na base, de que modelo, faixa de peso, tipo de uso e ramo declarado, e em nome de
    CPF ou de CNPJ. Não permite: quantas pessoas têm drone (o CPF vem mascarado e uma pessoa pode
    ter vários), quanto cada marca vendeu no mês, quantas horas cada modelo voa, nem onde ou se o drone
    opera. Quando um recorte aqui diz "mais cadastrado", é isso que ele mede.</li>
   <li><strong>O que o arquivo não traz.</strong> Não existe data de cadastro, nem estado, nem
    município. A data de emissão é derivada da validade menos 24 meses, premissa conferida pelo
    script antes de qualquer cálculo. O estado vem do CNPJ consultado na Receita e por isso só
    cobre a parcela empresarial: {pct(RES['pj'] / T)} dos registros.</li>
   <li><strong>Emissão, primeiro cadastro e renovação.</strong> A série mensal conta
    <em>emissões</em>: primeiro cadastro e renovação entram juntos, porque uma base sozinha não
    os separa. A separação só é possível comparando dois arquivos guardados, código a código, e é
    o que a seção de entradas e saídas faz. Um arquivo novo também muda o passado: cadastros
    cancelados somem da série, por isso cada base fica guardada como snapshot.</li>
   <li><strong>Campos livres são limpos antes de contar.</strong> Fabricante, modelo e ramo de
    atividade são digitados à mão e o arquivo tem mais de 2 mil rótulos diferentes de ramo e
    mais de 3 mil de fabricante. Grafias do mesmo item são unificadas, senão qualquer ranking
    sai errado.</li>
   <li><strong>Frota não é mercado.</strong> Shows de drone de luz registram mais de mil
    aeronaves em um único CNPJ. Onde isso distorce a leitura, a métrica principal é o número de
    empresas e a frota aparece à parte, também sem os ramos de espetáculo.</li>
   <li><strong>Recorte da série.</strong> A série mensal representa os registros que ainda constam nesta edição,
    agrupados pela data de emissão inferida. Não é o histórico integral de emissões nem o estoque em cada mês.
    A validade de 24 meses trunca a borda inicial ({rotulo_mes(mes_limite)}); o mês corrente também pode estar
    incompleto. Ambos são identificados e excluídos do destaque de meses completos. Renovação, vencimento ou
    cancelamento podem alterar as coortes de meses anteriores entre edições.</li>
   <li><strong>Atualização e checagem.</strong> A apuração é um script que roda de novo a cada base
    nova publicada pela ANAC, toda semana. Antes de publicar, ele confere {len(META.get('checagens', []))}
    consistências: cada recorte tem de somar o total do arquivo (diferença só por filtro documentado,
    como a janela da série), a premissa dos 24 meses tem de valer e o total não pode variar mais de
    15% contra a edição anterior. Se uma falha, nada sobe. Os números desta página valem para
    {data_br(META['data_base'])}.</li>
   {AG["metodo_li"] if AG else ""}
   <li><strong>Quem apura.</strong> Irlen Menezes, cientista de dados formado pela PUC Minas, com
    experiência em legislação e regulação de drones no Brasil. Autor do blog de drones de
    <a href="https://irlenmenezes.com.br/">irlenmenezes.com.br</a> e das ferramentas gratuitas para pilotos.
    ORCID: <a href="{ORCID_URL}" rel="noopener me">{ORCID}</a>.</li>
  </ol>
  </div>
 </section>

 <section id="dados" class="sec">
  <div class="sec-h"><span class="sec-n">{N_RECORTES + 3:02d}</span><div class="sec-t">
   <h2>Dados, versões e citação</h2>
   <span class="sec-tag">Imprensa e pesquisa</span>
   <p class="chapeu">Os dados consolidados ficam públicos, sem cadastro, e cada edição fica
    guardada. Um número citado hoje continua conferível quando a base seguinte sair.</p>
  </div></div>
  <div class="sec-c">
   <div id="imprensa" class="imprensa-recursos">
    <span class="k">Imprensa e pesquisa</span><h3>Central de imprensa</h3>
    <p>Para usar os números desta edição de {_data}, baixe os dados datados, confira a metodologia
     e cite a edição correspondente. Para uma pauta, recorte adicional ou entrevista, <a href="https://irlenmenezes.com.br/contato/">entre em contato com o autor</a>.</p>
    <p><a href="{JSON_ATUAL}" download>Baixar os dados desta edição (JSON)</a> ·
     <a href="csv/resumo.csv" download>Resumo em CSV</a> · <a href="#metodologia">Limites e método</a> ·
     <a href="#historico">Consultar outras edições</a></p>
    <label for="cod-citacao" class="k">Citação desta edição (link permanente para os dados)</label><br>
    <textarea id="cod-citacao" readonly rows="4" spellcheck="false">MENEZES, Irlen. Observatório do Drone no Brasil, base ANAC de {_data}. Apuração sobre o SISANT. Dados: {CANONICA}{JSON_ATUAL}. DOI: {DOI}</textarea><br>
    <button type="button" class="copiar" data-alvo="cod-citacao" hidden>Copiar citação desta edição</button>
    <details>
     <summary>Citar uma edição anterior (JSON datado)</summary>
     <ul>{"".join(f'<li>Base de {data_br(e)}: <a href="dados/observatorio-drone-brasil-{e}.json">dados</a> · '
          f'MENEZES, Irlen. Observatório do Drone no Brasil, base ANAC de {data_br(e)}. DOI: {DOI}</li>'
          for e in reversed(EDICOES)) or "<li>Não há edição anterior disponível nesta instalação.</li>"}</ul>
    </details>
    <h3>O Observatório citado externamente</h3>
    <p>Exemplos de referências identificadas até 30/12/2026; matérias e seus autores são independentes do Observatório.
     Os dados podem corresponder a edições anteriores.</p>
    <ul>
     <li><a href="https://pickdrones.com/pt/drones-cadastrados-sisant-190-mil-outubro-2026/">PickDrones</a>: levantamento de outubro de 2026.</li>
     <li><a href="https://revistav.com.br/cadastro-de-drones-acelera-e-setor-vai-ganhar-politica-nacional/">Revista V</a>: base consolidada em agosto de 2026.</li>
     <li><a href="https://www.aplica.com.ar/post/brasil-sum%C3%B3-m%C3%A1s-de-4-000-drones-en-apenas-25-d%C3%ADas-y-supera-197-000-aeronaves-registradas">APLICA (Argentina)</a>: edição de 7 de dezembro.</li>
     <li><a href="https://www.aplica.com.ar/post/brasil-apenas-el-31-2-de-los-drones-agr%C3%ADcolas-registrados-en-la-anac-figura-en-los-registros-del-m">APLICA (Argentina)</a>: cruzamento ANAC × MAPA de novembro.</li>
     <li><a href="https://www.diarioagricola.com/noticias/agricultura/drones-fumigadores-regulacion/">Diario Agrícola (Chile)</a>: recorte agrícola de novembro.</li>
    </ul>
   </div>
   <details id="historico">
    <summary>Comparar totais de edições guardadas</summary>
    <p class="mudo">Uma linha por arquivo publicado. Os totais são registros, não vendas.
     Datas irregulares não representam meses equivalentes. A coluna Método permite identificar revisões metodológicas.</p>
    {tabela(["Data da base", "Registros", "Em CPF", "Em CNPJ", "CNPJs", "Método"],
       [[data_br(e), num(r["total"]), num(r["pf"]), num(r["pj"]), num(r["cnpjs"]), esc(m)] for e, (r, m) in HIST],
       "Totais divulgados por edição, conforme os arquivos guardados.")}
    <p><a href="csv/edicoes.csv" download>Baixar totais por edição (CSV)</a></p>
   </details>
   <div class="dados-g">
    <div>
     <h3>Esta edição</h3>
     <dl class="ficha">
      <dt>Base ANAC</dt><dd>{data_br(META['data_base'])} · {num(META['registros'])} registros</dd>
      {AG["ficha"] if AG else ""}
      <dt>Processada em</dt><dd>{data_br(META['processado_em'][:10])}</dd>
      <dt>Método</dt><dd>versão {META.get('versao_metodo', '—')}</dd>
      <dt>Código</dt><dd><a href="{REPO}" rel="noopener">github.com/irlenmenezes/observatorio-drone-brasil</a>: scripts, edições e checksum dos arquivos da ANAC, para reproduzir a apuração</dd>
      <dt>DOI</dt><dd><a href="{DOI_URL}" rel="noopener">{DOI}</a>: cada versão do código e das edições fica arquivada no Zenodo</dd>
      <dt>Licença</dt><dd><a href="https://creativecommons.org/licenses/by/4.0/deed.pt-br" rel="license noopener">CC BY 4.0</a>: use, cite e linke</dd>
      <dt>Baixar</dt><dd><a href="{JSON_ATUAL}">dados consolidados desta edição (JSON)</a> ·
       <a href="observatorio-drone-brasil.json">edição corrente</a> ·
       <a href="llms.txt">resumo em texto</a> ·
       <a href="{META.get('fonte_url', 'https://sistemas.anac.gov.br/dadosabertos/')}" rel="noopener">arquivo bruto na ANAC (CSV)</a></dd>
      <dt>Planilhas</dt><dd>{CSV_LINKS}<br><span class="mudo">CSV com ponto e vírgula, abre direto no Excel. Sempre a edição mais nova.</span></dd>
     </dl>
    </div>
    <div>
     <h3>Edições anteriores</h3>
     <ul class="edicoes">{"".join(f'<li><a href="dados/observatorio-drone-brasil-{e}.json">base de {data_br(e)}</a></li>' for e in reversed(EDICOES)) or "<li>Esta é a primeira edição guardada.</li>"}</ul>
     <h3>Mudanças de método</h3>
     <ul class="edicoes">{"".join(f'<li><span class="k">{h["versao"]}</span> {esc(h["mudanca"])}</li>' for h in reversed(META.get("historico_metodo", [])))}</ul>
    </div>
   </div>
   <div class="citar"><b>Pode usar estes dados</b> em reportagem, trabalho acadêmico ou conteúdo,
    com crédito e link. O JSON traz resultados consolidados e agregados; os registros individuais
    estão no arquivo da ANAC. Sugestão de citação:
    <code>MENEZES, Irlen. Observatório do Drone no Brasil, base ANAC de {data_br(META['data_base'])}.
Apuração sobre o SISANT. Disponível em: {CANONICA}. DOI: {DOI}</code>
    Para entrevista, pauta ou pedido de recorte que não está aqui:
    <a href="https://irlenmenezes.com.br/contato/">fale comigo</a>.</div>
   {USAR_HTML}
  </div>
 </section>
</main>

<footer>
 <div class="wrap">
  <p>Apuração independente sobre dados abertos da ANAC{", do MAPA e do IBGE" if AG else ""} ·
   <a href="https://irlenmenezes.com.br/">irlenmenezes.com.br</a></p>
  <p style="margin:8px 0 0;opacity:.72">Base de {data_br(META['data_base'])} ·
   {num(META['registros'])} registros · método {META.get('versao_metodo', '')} · dados consolidados em
   <a href="observatorio-drone-brasil.json">JSON</a></p>
 </div>
</footer>
{dock_html}
{JS}
</body>
</html>
"""

# embrulha os SVG num container que rola no celular, sem a pagina rolar junto
# 21/11/2026: so os graficos (que comecam com '<svg viewBox') ganham o container; o replace
# global de '</svg>' fechava um <div> a mais em qualquer outro SVG da pagina (ex.: o do saldo).
html = re.sub(r'<svg viewBox.*?</svg>', lambda m: f'<div class="chw">{m.group(0)}</div>', html, flags=re.S)

DESTINO.mkdir(parents=True, exist_ok=True)
(DESTINO / "index.html").write_text(html, encoding="utf-8")
# JSON publico: o consolidado do SISANT + o bloco agro (so agregados) quando a secao entrou
_pub = dict(d)
if AGRO:
    _pub["agro"] = AGRO
(DESTINO / "observatorio-drone-brasil.json").write_text(json.dumps(_pub, ensure_ascii=False, indent=1), encoding="utf-8")

# arquivo de edicoes: uma copia datada por base, mais o diff entre bases, em dados/.
# A edicao corrente tambem fica guardada localmente como obs-drone-<data>.json.
(DESTINO / "dados").mkdir(exist_ok=True)
shutil.copy(DADOS, BASE / f"obs-drone-{META['data_base']}.json")
for e in sorted(set(EDICOES) | {META["data_base"]}):
    _ag = BASE / f"obs-agro-{e}.json"
    _dest = DESTINO / "dados" / f"observatorio-drone-brasil-{e}.json"
    if e == META["data_base"]:
        _ed = dict(d)
        if AGRO:
            _ed["agro"] = AGRO
        _dest.write_text(json.dumps(_ed, ensure_ascii=False, indent=1), encoding="utf-8")
    elif _ag.exists():  # edicao antiga que teve secao agro: o arquivo datado guarda as duas partes
        _ed = obs_peso.normaliza(json.loads((BASE / f"obs-drone-{e}.json").read_text(encoding="utf-8")))
        _ed["agro"] = json.loads(_ag.read_text(encoding="utf-8"))
        _dest.write_text(json.dumps(_ed, ensure_ascii=False, indent=1), encoding="utf-8")
    else:
        _ed = obs_peso.normaliza(json.loads((BASE / f"obs-drone-{e}.json").read_text(encoding="utf-8")))
        _dest.write_text(json.dumps(_ed, ensure_ascii=False, indent=1), encoding="utf-8")
if DIFF:
    shutil.copy(DIFF_ARQ, DESTINO / "dados" / f"movimento-{DIFF['base_anterior']}-a-{DIFF['base_atual']}.json")
for _mv in (DESTINO / "dados").glob("movimento-*.json"):  # edições antigas: só o nome das faixas
    _m = json.loads(_mv.read_text(encoding="utf-8"))
    if set(_m.get("novos_por_peso", {})) & set(obs_peso.NOMES_ANTIGOS):
        _m["novos_por_peso"] = obs_peso.renomeia(_m["novos_por_peso"])
        _mv.write_text(json.dumps(_m, ensure_ascii=False, indent=1), encoding="utf-8")

# fontes locais (20/09/2026)
if (BASE / "obs-irlen-mark.webp").exists():  # marca do autor: fica fora do repositório público
    shutil.copy(BASE / "obs-irlen-mark.webp", DESTINO / "irlen-mark.webp")
(DESTINO / "fonts").mkdir(exist_ok=True)
for f in (BASE / "obs-fonts").glob("*.woff2"):
    shutil.copy(f, DESTINO / "fonts" / f.name)

# vídeo de fundo do hero: arquivos continuam publicados, mas a página não os carrega mais
for v in ("hero-airspace.webm", "hero-airspace.mp4"):
    origem = BASE / "hero-video" / v
    if origem.exists():
        shutil.copy(origem, DESTINO / v)

# O servidor não conhece .webm e entregava como text/plain; com o type declarado
# no <source>, o Chrome descarta a fonte e cai sempre no MP4, que é 47% maior.
# .htaccess local: só vale nesta pasta, não encosta no da raiz (que tem o bloco
# NEXTJS_TO_SUBDOMAIN_REDIRECTS e é sensível).
# ⚠️ AddType sozinho NÃO funciona neste servidor (testado 05/08: continuou
# text/plain). Só o ForceType do FilesMatch pegou.
(DESTINO / ".htaccess").write_text(
    "# MIME que faltava no servidor: sem isto o WebM/AV1 sai como text/plain e o\n"
    "# navegador descarta a fonte, caindo sempre no MP4 (47% maior).\n"
    "<IfModule mod_mime.c>\n"
    "AddType video/webm .webm\n"
    "AddType video/mp4 .mp4\n"
    "</IfModule>\n"
    '<FilesMatch "\\.webm$">\n'
    "ForceType video/webm\n"
    "</FilesMatch>\n"
    # 20/11/2026: o servidor dá 1 ano de cache para imagem. O selo tem URL fixa (outros sites
    # colam ele) e troca de número toda semana, então ganha cache curto. O CSV também.
    '<FilesMatch "^selo\\.png$">\n'
    "<IfModule mod_expires.c>\nExpiresActive On\nExpiresDefault \"access plus 6 hours\"\n</IfModule>\n"
    "<IfModule mod_headers.c>\nHeader set Cache-Control \"public, max-age=21600\"\n</IfModule>\n"
    "</FilesMatch>\n"
    '<FilesMatch "^llms\\.txt$">\n'
    'ForceType "text/plain; charset=utf-8"\n'
    "<IfModule mod_headers.c>\nHeader set Cache-Control \"public, max-age=21600\"\n</IfModule>\n"
    "</FilesMatch>\n"
    '<FilesMatch "\\.csv$">\n'
    "ForceType text/csv\n"
    "<IfModule mod_headers.c>\nHeader set Cache-Control \"public, max-age=21600\"\n</IfModule>\n"
    "</FilesMatch>\n", encoding="utf-8", newline="\n")  # LF: no Windows o padrão vira CRLF

# ------------------------------------------------ planilhas CSV (20/11/2026)
# Mesmos números das tabelas da página. ; como separador, vírgula decimal e BOM: é assim que o
# Excel em português abre sem pedir importação. Última coluna = base da ANAC, para quem copiar
# a planilha não perder de que data é o número.
def _pc(x, casas=2):
    return f"{x * 100:.{casas}f}".replace(".", ",")


def _csv(nome, cab, linhas):
    import csv
    import io
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow(cab + ["base_anac"])
    for ln in linhas:
        w.writerow(list(ln) + [META["data_base"]])
    (DESTINO / "csv" / f"{nome}.csv").write_text("\ufeff" + buf.getvalue(), encoding="utf-8", newline="")


(DESTINO / "csv").mkdir(exist_ok=True)
_csv("resumo", ["indicador", "valor"], [
    ["aeronaves_cadastradas", T], ["aeronaves_em_cpf", RES["pf"]], ["aeronaves_em_cnpj", RES["pj"]],
    ["empresas_com_drone", RES["cnpjs"]], ["aeronaves_dji", dji["qtd"]], ["pct_dji", _pc(dji["qtd"] / T, 1)],
    ["aeronaves_ate_250g", ate250], ["pct_ate_250g", _pc(ate250 / T, 1)], ["aeronaves_250g_exatos", exatos250],
    ["registros_no_arquivo_anac", META["registros"]], ["registros_vencidos", RES["vencidos"]]])
_csv("serie-mensal", ["mes", "emissoes", "acumulado_no_periodo", "mes_parcial", "qualidade_mes"],
     [[s["mes"], s["novos"], s["acumulado"], "sim" if s.get("parcial") else "nao", status_mes(s)] for s in serie])
_csv("vencimentos", ["mes", "cadastros_que_vencem"], [[v["mes"], v["qtd"]] for v in venc])
_csv("empresas-por-uf", ["uf", "empresas", "pct_empresas", "frota", "frota_sem_shows_de_luz"],
     [[uf, n, _pc(n / total_emp), uf_frota.get(uf, 0), uf_limpa.get(uf, 0)] for uf, n in uf_emp])
_csv("modelos", ["modelo", "aeronaves", "pct_da_base"], [[m["modelo"].title(), m["qtd"], _pc(m["qtd"] / T)] for m in modelos])
_csv("fabricantes", ["fabricante", "aeronaves", "pct_da_base"], [[f["marca"], f["qtd"], _pc(f["qtd"] / T)] for f in fabs])
_csv("ramos", ["ramo_declarado", "aeronaves", "pct_da_base"], [[r, n, _pc(n / T)] for r, n in ramos])
_csv("peso", ["faixa_de_peso", "aeronaves", "pct_da_base"], [[r, n, _pc(n / T)] for r, n in FAIXAS_PESO])
_csv("edicoes", ["data_base_da_edicao", "registros_no_arquivo", "registros_em_cpf", "registros_em_cnpj", "cnpjs_com_cadastro", "versao_metodo"],
     [[e, r["total"], r["pf"], r["pj"], r["cnpjs"], m] for e, (r, m) in HIST])
if AG:
    # Exporta apenas os agregados que a seção Agro já publica. Faixas de
    # privacidade são preservadas; não usa os arquivos brutos nem microdados.
    agro_m = AGRO["meta"]
    agro_uf = ["uf", "area_plantada_ha", "drones_agricolas_anac_cnpj", "drones_cnpj_com_numero_no_mapa",
               "pct_cnpj_com_numero_no_mapa", "operadores_mapa", "drones_listados_mapa", "ha_por_drone_mapa"]
    _csv("agro-estados", agro_uf + ["arquivo_mapa_de", "pam_ano"],
         [[str(u[k]).replace(".", ",") if k == "pct_cnpj_com_numero_no_mapa" and u.get(k) is not None else u.get(k)
           for k in agro_uf] + [agro_m.get("mapa_arquivo_de"), agro_m.get("pam_ano")] for u in AGRO["uf"]])
    mun = AGRO["municipios"]
    linhas_mun = [
        ["Sem sede de operador MAPA", x["municipio"], x["uf"], x["area_plantada_ha"],
         x["empresas_drone_agricola_anac_sede"], 0, None]
        for x in mun["maiores_sem_operador_mapa"]]
    linhas_mun += [["Polo de operadores MAPA", x["municipio"], x["uf"], x["area_plantada_ha"],
                    None, x["operadores_mapa"], x["drones_listados_mapa"]] for x in mun["polos_operadores_mapa"]]
    _csv("agro-municipios", ["recorte", "municipio", "uf", "area_plantada_ha", "empresas_anac_sede",
                             "operadores_mapa_sede", "drones_listados_mapa", "arquivo_mapa_de", "pam_ano"],
         [ln + [agro_m.get("mapa_arquivo_de"), agro_m.get("pam_ano")] for ln in linhas_mun])
print(f"csv: {len(CSVS)} planilhas em {DESTINO / 'csv'}")

# ------------------------------------------------ resumo em texto (25/12/2026)
# llms.txt da pasta: os números da edição em Markdown, para assistente de IA e para quem quer só o texto.
# Sai dos mesmos dados da página, então muda junto com a base.
def _tab(cab, linhas):
    return "\n".join(["| " + " | ".join(cab) + " |", "|" + "---|" * len(cab)]
                     + ["| " + " | ".join(str(c) for c in ln) + " |" for ln in linhas])


_llms = f"""# Observatório do Drone no Brasil

> O arquivo SISANT da ANAC tem {num(T)} registros de drones, na base de {_data}: {num(_pf)} em nome de pessoa física e {num(_pj)} em nome de {num(_emp)} CNPJs. {LIMITES_TOTAL} Apuração de Irlen Menezes, por contagem direta do arquivo público.

- Página: {CANONICA}
- Base da ANAC: {_data}. Processada em {data_br(META['processado_em'][:10])}. Método {META.get('versao_metodo', '')}.
- Como citar: MENEZES, Irlen. Observatório do Drone no Brasil, base ANAC de {_data}. {CANONICA}. DOI: {DOI}
- Licença: CC BY 4.0 (use, cite e linke). Não é um órgão do governo.

## Perguntas e respostas

""" + "\n\n".join(f"### {q}\n\n{a}" for q, a in FAQ) + f"""

## Emissões por mês

Emissão estimada soma primeiro cadastro e renovação entre os registros presentes nesta edição. A data é a validade menos 24 meses, pois a ANAC não publica a data do cadastro. A borda inicial da janela e o mês corrente parcial não representam meses completos. Não é histórico integral nem medida de vendas.

{_tab(["Mês", "Emissões estimadas"], [[rotulo_mes(s["mes"]) + (f" ({status_mes(s)})" if s["mes"] in parciais else ""), num(s["novos"])] for s in serie])}

## Modelos mais cadastrados

{_tab(["Modelo", "Aeronaves", "% da base"], [[m["modelo"].title(), num(m["qtd"]), pct(m["qtd"] / T)] for m in modelos[:15]])}

## Empresas com drone, por estado da sede

{_tab(["Estado", "Empresas"], [[UF_NOME.get(u, u), num(n)] for u, n in uf_emp if u != "EX"])}

## Peso máximo de decolagem

{_tab(["Faixa", "Aeronaves", "% da base"], [[r, num(n), pct(n / T)] for r, n in FAIXAS_PESO])}

## O que estes números não dizem

- Não dizem quantas pessoas têm drone: o CPF vem mascarado, então a conta é de registros.
- Não dizem quantas aeronaves únicas existem, quantos drones foram vendidos ou se estão efetivamente voando.
- Não dizem onde o drone opera: o estado é o da sede da empresa.
- Diferença de total entre duas bases é saldo, não quantidade de drones novos.

## Dados e código

- [Dados consolidados, edição corrente (JSON)]({CANONICA}observatorio-drone-brasil.json)
""" + "\n".join(f"- [Planilha: {rot} (CSV)]({CANONICA}csv/{arq}.csv)" for arq, rot in CSVS) + f"""
- [Código, edições anteriores e checksums]({REPO})
- [Versões arquivadas no Zenodo]({DOI_URL})
- [Arquivo bruto do SISANT, na ANAC]({META.get('fonte_url', 'https://sistemas.anac.gov.br/dadosabertos/')})
"""
(DESTINO / "llms.txt").write_text(_llms, encoding="utf-8-sig", newline="\n")  # BOM: o servidor não manda o charset

# changefreq weekly desde 20/11/2026 (a rotina roda toda segunda)
(DESTINO / "sitemap.xml").write_text(
    '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n <url>\n'
    f'  <loc>{CANONICA}</loc>\n  <lastmod>{META["processado_em"][:10]}</lastmod>\n  <changefreq>weekly</changefreq>\n'
    '  <priority>0.9</priority>\n </url>\n</urlset>\n', encoding="utf-8", newline="\n")

kb = len(html.encode("utf-8")) / 1024
print(f"gerado: {DESTINO / 'index.html'}  ({kb:.1f} KB)")
print(f"secoes: {len(secoes) + 1}   tabelas: {html.count('<table')}   graficos: {html.count('<svg')}")
print(f"json publicado junto: observatorio-drone-brasil.json")
