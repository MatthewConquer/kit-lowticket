# -*- coding: utf-8 -*-
"""Os order bumps do concorrente informados pelo operador, quando a plataforma bloqueia a leitura por código.

    python3 manutencao/bumps_do_operador.py <pasta ou trecho>...                    mostra o fato de hoje de cada pasta
    python3 manutencao/bumps_do_operador.py <pasta ou trecho>... --sem-bump [--gravar]
    python3 manutencao/bumps_do_operador.py <pasta ou trecho>... --bump "<nome>" --preco "R$ 12,90"
            [--chamada "QUERO +40 DE ENXERTIA"] [--descricao "<a copy da caixa dele>"] [--preco-de "R$ 29,90"] [--moeda BRL]
            [--bump "<outro>" --preco ...] [--obs "<de onde veio: print do básico e do completo, 29/09>"] [--gravar]
    python3 manutencao/bumps_do_operador.py <pasta ou trecho>... --json <arquivo> [--gravar]

Por que existe: a Kirvano responde 403 com o desafio do Cloudflare (cf-mitigated: challenge), e o código não passa por
proteção contra robô. O operador abre o checkout dele no navegador e digita o que viu. Sem --gravar, só mostra o que
seria gravado; com --gravar, escreve 00-origem/checkout/_bumps_operador.json (a entrada dele, que vale sobre o que o
código ler, também quando o bumps-checkout rodar de novo) e regrava o _bumps.json pelo construcao/checkout_bumps.py:
cada bump com "confianca": "operador" (nome, preço, moeda, a copy do checkout dele em "descricao" e a chamada da caixa
de seleção em "chamada"), ou o estado "sem_bump" com o motivo "conferido pelo operador no checkout". O passo bumps, a
conferência e o painel tratam isso como o que o extrator lê; o painel escreve "informados por você".

A pasta: o caminho de uma pasta, ou um trecho do nome das pastas de OFERTAS_DIR/CONSTRUCAO. Um trecho pega a oferta e
as traduções dela (o trecho 'poda-de-fruteiras' pega a -latam, a -en e a -fr dela): o concorrente é o mesmo,
e o passo bumps de cada tradução modela os bumps dele no idioma e na moeda dela (o preço aqui é o dele, na moeda dele).
Tradução sem o arquivo também herda o da origem no bumps-checkout (checkout_concorrente.herdar_operador).

O --json aceita a lista de bumps, {"bumps": [...], "obs": "..."} ou {"sem_bump": true}; cada bump com as chaves nome,
preco ("R$ 12,90" ou 12.9 com moeda), moeda, preco_de, chamada e descricao. Nunca apaga: o arquivo de antes, quando
diferente, fica ao lado como _bumps_operador-<data>.json. Rode como o dono da pasta (sudo -u agentes ...).
"""
import io, json, os, shutil, sys, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import config
from construcao import bumps as B, checkout_bumps as CB

VERSAO = 1
_CAMPOS = {"--preco": "preco", "--preco-de": "preco_de", "--moeda": "moeda", "--chamada": "chamada", "--descricao": "descricao"}
_SIMBOLO = {u"BRL": u"R$", u"USD": u"US$", u"EUR": u"€", u"GBP": u"£"}


class Erro(Exception):
    pass


def _dinheiro(texto, moeda=None, campo=u"preço"):
    """('R$ 12,90', None) -> (12.9, 'BRL'); ('12,90', 'BRL') -> (12.9, 'BRL'); 12.9 com moeda também serve. Sem número,
    ou sem moeda escrita nem informada, é Erro: o preço dele é o fato que o passo bumps modela."""
    if isinstance(texto, (int, float)) and not isinstance(texto, bool):
        valor, escrita = round(float(texto), 2), None
    else:
        valor, escrita = B._numero(texto), B._moeda_escrita(texto)
    m = (moeda or u"").strip().upper() or None
    if valor is None:
        raise Erro(u"%s sem valor em número: %r" % (campo, texto))
    if escrita and m and escrita != m:
        raise Erro(u"%s %r está em %s e a moeda informada é %s" % (campo, texto, escrita, m))
    m = m or escrita
    if not m:
        raise Erro(u"%s %r não diz a moeda: escreva 'R$ 12,90' ou passe --moeda BRL" % (campo, texto))
    return valor, m


def _bump(d):
    """Um bump do operador, validado: {"nome", "preco", "moeda", "preco_de", "chamada", "descricao"}."""
    nome = u" ".join((d.get("nome") or u"").split())
    if not nome:
        raise Erro(u"bump sem nome")
    if d.get("preco") in (None, u""):
        raise Erro(u"bump “%s” sem preço" % nome)
    preco, moeda = _dinheiro(d.get("preco"), d.get("moeda"))
    de = None
    if d.get("preco_de") not in (None, u""):
        de, m_de = _dinheiro(d.get("preco_de"), d.get("moeda") or moeda, u"preço de")
        if m_de != moeda: raise Erro(u"bump “%s”: o preço de está em %s e o preço em %s" % (nome, m_de, moeda))
        if de <= preco: de = None                            # 'de R$ 12,90 por R$ 12,90' não é desconto
    return {"nome": nome, "preco": preco, "moeda": moeda, "preco_de": de,
            "chamada": u" ".join((d.get("chamada") or u"").split()), "descricao": (d.get("descricao") or u"").strip()}


def entrada_do_json(caminho):
    with io.open(caminho, encoding="utf-8") as f: d = json.load(f)
    if isinstance(d, list): d = {"bumps": d}
    if not isinstance(d, dict): raise Erro(u"o JSON precisa ser a lista de bumps ou {\"bumps\": [...]}")
    if d.get("sem_bump"):
        if d.get("bumps"): raise Erro(u"o JSON diz sem_bump e traz bumps: escolha um")
        return {"sem_bump": True, "bumps": [], "obs": d.get("obs") or u""}
    if not isinstance(d.get("bumps"), list) or not d["bumps"]:
        raise Erro(u"o JSON não traz bump nenhum (para dizer que ele não tem bump, use {\"sem_bump\": true} ou --sem-bump)")
    return {"sem_bump": False, "bumps": [_bump(x if isinstance(x, dict) else {}) for x in d["bumps"]], "obs": d.get("obs") or u""}


def ler_args(args):
    """(alvos, entrada ou None, gravar). A entrada é o que o operador informou: --sem-bump, os grupos --bump ou --json."""
    alvos, bumps, atual, sem, arq, obs, gravar = [], [], None, False, None, u"", False
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--gravar": gravar = True; i += 1; continue
        if a == "--sem-bump": sem = True; i += 1; continue
        if a in ("--bump", "--json", "--obs") or a in _CAMPOS:
            if i + 1 >= len(args): raise Erro(u"%s pede um valor" % a)
            v = args[i + 1]; i += 2
            if a == "--bump": atual = {"nome": v}; bumps.append(atual)
            elif a == "--json": arq = v
            elif a == "--obs": obs = v
            else:
                if atual is None: raise Erro(u"%s antes de --bump: cada bump começa com --bump \"<nome>\"" % a)
                atual[_CAMPOS[a]] = v
            continue
        if a.startswith("--"): raise Erro(u"opção desconhecida: %s" % a)
        alvos.append(a); i += 1
    if sum(1 for x in (sem, bool(bumps), bool(arq)) if x) > 1:
        raise Erro(u"use só um: --sem-bump, os --bump ou --json")
    if arq: entrada = entrada_do_json(arq)
    elif sem: entrada = {"sem_bump": True, "bumps": []}
    elif bumps: entrada = {"sem_bump": False, "bumps": [_bump(b) for b in bumps]}
    else: entrada = None
    if entrada is not None and obs: entrada["obs"] = obs
    if gravar and entrada is None:
        raise Erro(u"--gravar sem o que gravar: informe --sem-bump, os --bump ou --json")
    if not alvos: raise Erro(u"informe a pasta da oferta (ou um trecho do nome)")
    return alvos, entrada, gravar


def pastas(alvos):
    """As pastas de cada alvo: o caminho de uma pasta, ou as de OFERTAS_DIR/CONSTRUCAO cujo nome contém o trecho."""
    raiz = os.path.join(config.OFERTAS_DIR, "CONSTRUCAO")
    nomes = sorted(d for d in os.listdir(raiz) if os.path.isdir(os.path.join(raiz, d))) if os.path.isdir(raiz) else []
    out = []
    for a in alvos:
        if os.path.isdir(a) and (os.sep in a or a.startswith(u".")):
            achadas = [os.path.abspath(a)]
        else:
            achadas = [os.path.join(raiz, n) for n in nomes if a in n]
        if not achadas: raise Erro(u"nenhuma pasta para %r em %s" % (a, raiz))
        for p in achadas:
            if p not in out: out.append(p)
    return out


def conteudo(entrada):
    """O _bumps_operador.json que a entrada vira."""
    d = {"versao": VERSAO, "informado_em": time.strftime("%Y-%m-%d %H:%M:%S"), "sem_bump": bool(entrada.get("sem_bump")),
         "bumps": [dict((k, v) for k, v in b.items() if v not in (None, u"")) for b in entrada.get("bumps") or []]}
    if entrada.get("obs"): d["obs"] = entrada["obs"]
    return d


def _dono_ok(pasta):
    """Quem grava tem de ser o dono da pasta: arquivo de root o agente (usuário agentes) não regrava."""
    try: return not hasattr(os, "geteuid") or os.geteuid() == os.stat(pasta).st_uid
    except OSError: return True


def gravar(pasta, entrada):
    """Grava o _bumps_operador.json (o de antes, diferente, fica ao lado com a data) e regrava o _bumps.json."""
    destino = os.path.join(pasta, CB.PASTA)
    os.makedirs(destino, exist_ok=True)
    alvo = os.path.join(destino, CB.OPERADOR)
    novo = conteudo(entrada)
    antes = CB.ler_operador(pasta)
    if antes is not None:
        igual = dict(antes, informado_em=None) == dict(novo, informado_em=None)
        if not igual:
            guardado = os.path.join(destino, u"_bumps_operador-%s.json" % time.strftime("%Y%m%d-%H%M%S"))
            shutil.copy2(alvo, guardado)
            print(u"    o de antes ficou em %s" % os.path.relpath(guardado, pasta))
        else:
            novo["informado_em"] = antes.get("informado_em") or novo["informado_em"]
    tmp = alvo + u".tmp"
    with io.open(tmp, "w", encoding="utf-8") as f: f.write(json.dumps(novo, ensure_ascii=False, indent=1))
    os.replace(tmp, alvo)
    return CB.gravar(pasta)


def _linhas_do_fato(fato):
    if not fato: return [u"    fato de hoje: checkout nunca visitado (nenhum _bumps.json)"]
    out = [u"    fato de hoje: %s" % CB.resumo(fato)]
    for b in fato.get("bumps") or []:
        out.append(u"      %d. “%s” %s%s [%s]" % (b.get("n", 0), b.get("nome"), B._dinheiro(b.get("moeda"), b.get("preco")),
                                                 (u" · “%s”" % b["chamada"]) if b.get("chamada") else u"", b.get("confianca") or u"?"))
    return out


def main(args):
    try:
        alvos, entrada, gravar_ = ler_args(args)
        ps = pastas(alvos)
    except (Erro, IOError, OSError, ValueError) as ex:
        print(u"erro: %s" % ex)
        print(u"uso: python3 manutencao/bumps_do_operador.py <pasta ou trecho>... (--sem-bump | --bump \"<nome>\" --preco \"R$ 12,90\" "
              u"[--chamada ...] [--descricao ...] | --json <arquivo>) [--obs ...] [--gravar]")
        return 2
    if gravar_:
        donos = [p for p in ps if not _dono_ok(p)]
        if donos:
            print(u"rode como o dono das pastas (sudo -u agentes ...): %s" % u", ".join(os.path.basename(p) for p in donos))
            return 2
    if entrada is not None:
        if entrada["sem_bump"]:
            print(u"informado: o concorrente NÃO tem order bump no checkout (%s)" % CB.MOTIVO_OPERADOR_SEM_BUMP)
        else:
            print(u"informado: %d bump(s) no checkout dele" % len(entrada["bumps"]))
            for n, b in enumerate(entrada["bumps"], 1):
                print(u"  %d. “%s” %s%s%s" % (n, b["nome"], B._dinheiro(b["moeda"], b["preco"]),
                                             (u" (de %s)" % B._dinheiro(b["moeda"], b["preco_de"])) if b.get("preco_de") else u"",
                                             (u" · chamada “%s”" % b["chamada"]) if b.get("chamada") else u""))
                if not b.get("descricao"): print(u"     sem a copy do checkout dele (--descricao): o passo bumps modela só pelo nome")
        if entrada.get("obs"): print(u"  obs: %s" % entrada["obs"])
    for p in ps:
        print(u"%s%s" % (os.path.basename(p), u" (já tem o que você informou antes)" if CB.ler_operador(p) is not None else u""))
        if entrada is not None and gravar_:
            fato = gravar(p, entrada)
            print(u"    gravado: %s e %s" % (os.path.join(CB.PASTA, CB.OPERADOR), os.path.join(CB.PASTA, CB.ARQUIVO)))
            print(u"    %s" % CB.resumo(fato))
        else:
            fato = CB.ler(p)
            out = _linhas_do_fato(fato)
            if entrada is not None:
                cod = os.path.join(p, CB.PASTA)
                depois = CB.com_operador(conteudo(entrada), CB._pelo_codigo(cod) if os.path.isdir(cod) else None)
                out.append(u"    com o que você informou: %s" % CB.resumo(depois))
            print(u"\n".join(out))
    if entrada is not None and not gravar_:
        print(u"nada foi gravado: confira e rode de novo com --gravar")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
