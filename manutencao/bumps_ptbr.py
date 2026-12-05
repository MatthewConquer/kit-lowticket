# -*- coding: utf-8 -*-
"""A versão em pt-BR dos order bumps das ofertas prontas que não são em português (pedido do operador, 29/09/2026): o
nome e a copy do checkout de cada bump, traduzidos para ele analisar no painel sem traduzir de cabeça. Um ticket
tbump-* por pasta, fluxo traduzir-bumps-ptbr (um passo claude curto que grava só docs/05-bumps-ptbr.json), prioridade 5,
a mais baixa; o despachante sobe um por vez (MAX_TRADUZIR_BUMPS). As ofertas novas já saem com o arquivo: o passo bumps
dos fluxos o grava junto com o 05-bumps.md.

    python3 manutencao/bumps_ptbr.py                       só a lista (padrão): não grava nada
    python3 manutencao/bumps_ptbr.py poda apicultura       só as pastas cujo nome contém um dos trechos
    python3 manutencao/bumps_ptbr.py --pular 03-tv 11-x     fora as pastas cujo nome contém um destes trechos
    python3 manutencao/bumps_ptbr.py --enfileirar          grava um ticket tbump-* por pasta da lista (rode como agentes)

Entram as pastas de OFERTAS_DIR/CONSTRUCAO com docs/05-bumps.md que tem bump. Ficam de fora: a oferta em português
("português"), a que já tem a versão em pt-BR de todos os bumps ("completa"), a que já tem um tbump na fila em qualquer
estado ("já na fila": NUNCA sobrescreve) e a que tem outro ticket que ainda vai reescrever o 05-bumps.md (a construção
antes do passo bumps, um rbump na fila ou rodando): "ocupada", a tradução sairia de um documento que vai mudar.

O ticket: tbump-<slug> quando a oferta é uma construção, tbump-<sufixo>-<slug> quando é tradução (painel/dados.py,
id_derivado), com a entrada da oferta (o idioma dela) e "origem" apontando para ela. Pasta sem ticket de oferta ganha
tbump-<pasta>, com o idioma do sufixo da pasta.
"""
import io, json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import config
from construcao import bumps as B, idiomas as I
from manutencao import refazer_bumps as RB
from painel import dados as D

FLUXO = "traduzir-bumps-ptbr"
PRIORIDADE = 5                          # a mais baixa da fila, como o rbump
PREFIXO = D.TRADUZIR_BUMPS              # tbump-
OCUPADO = RB.OCUPADO                    # estados em que o ticket ainda vai mexer na pasta
_FORA_DA_ENTRADA = ("instrucoes", "instrucoes_rodada", "rodada")


class Erro(Exception):
    pass


def _reescreve_bumps(t):
    """O ticket ainda vai (re)escrever o docs/05-bumps.md: está na fila ou rodando e o fluxo dele tem o passo bumps
    ainda por fazer."""
    if t.get("estado", "pendente") not in OCUPADO: return False
    nomes = [p.get("nome") for p in D.fluxo(t.get("fluxo") or "").get("passos", [])]
    return "bumps" in nomes and not D.passou_do_passo(t, "bumps")


def candidatas(filtro=(), pular=()):
    """Uma entrada por pasta de OFERTAS_DIR/CONSTRUCAO com docs/05-bumps.md, na ordem do nome. Cada uma: pasta, nome,
    oferta, raiz (o ticket da oferta ou None), id (do tbump), ticket (o tbump a gravar), idioma, bumps (quantos),
    situacao (enfileirar | português | sem bump | completa | já na fila | ocupada), motivo, falta (o que falta hoje)."""
    raiz_dir = os.path.join(config.OFERTAS_DIR, "CONSTRUCAO")
    if not os.path.isdir(raiz_dir): return []
    por_oferta = {}
    for t in RB._tickets(): por_oferta.setdefault(os.path.normpath(t["oferta"]), []).append(t)
    regs = []
    for nome in sorted(os.listdir(raiz_dir)):
        pasta = os.path.join(raiz_dir, nome)
        if not os.path.isfile(B.caminho(pasta)): continue
        if filtro and not any(f in nome for f in filtro): continue
        if pular and any(f in nome for f in pular): continue
        oferta = os.path.join("CONSTRUCAO", nome)
        daqui = por_oferta.get(os.path.normpath(oferta), [])
        raiz = next((t for t in daqui if D.eh_raiz(t["id"])), None)
        id_ = D.id_derivado(PREFIXO, raiz["id"]) if raiz else PREFIXO + nome
        entrada = dict((k, v) for k, v in (raiz.get("entrada") or {}).items() if k not in _FORA_DA_ENTRADA) if raiz \
            else RB._entrada_sem_ticket(nome)
        cod = I.de_entrada(entrada) if raiz else RB._idioma_da_pasta(nome)
        novo = {"id": id_, "oferta": oferta, "fluxo": FLUXO, "prioridade": PRIORIDADE, "estado": "pendente", "passo": 0,
                "entrada": entrada, "criado_por": "manutencao/bumps_ptbr.py"}
        if raiz: novo["origem"] = raiz["id"]
        bs = B.ler(pasta)
        ja = D.ticket(id_)
        mexem = [t for t in daqui if t["id"] != id_ and _reescreve_bumps(t)]
        falta = B.divergencias_ptbr(pasta, cod)
        if not B.precisa_ptbr(cod):
            situacao, motivo = u"português", u"oferta em português: nada a traduzir"
        elif not bs:
            situacao, motivo = u"sem bump", u"o docs/05-bumps.md não tem bump que o painel leia"
        elif ja:
            situacao, motivo = u"já na fila", u"%s já existe (%s, passo %s): não é sobrescrito" % (id_, ja.get("estado"), ja.get("passo", 0))
        elif B.completo_ptbr(pasta):
            situacao, motivo = u"completa", u"o docs/05-bumps-ptbr.json já traz todos os %d bumps" % len(bs)
        elif mexem:
            situacao, motivo = u"ocupada", u"o 05-bumps.md ainda vai mudar: %s" % u"; ".join(
                u"%s %s" % (t["id"], t.get("estado", "pendente")) for t in mexem)
        else:
            situacao, motivo = u"enfileirar", u""
        regs.append({"pasta": pasta, "nome": nome, "oferta": oferta, "raiz": raiz, "id": id_, "ticket": novo, "idioma": cod,
                     "bumps": len(bs), "situacao": situacao, "motivo": motivo, "falta": falta})
    return regs


def gravar(r):
    """Cria o ticket do tbump sem sobrescrever nada (O_EXCL: existindo, devolve False)."""
    p = os.path.join(config.FILA_DIR, r["id"] + ".json")
    t = dict(r["ticket"], criado_em=time.strftime("%Y-%m-%d %H:%M:%S"))
    try: fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o664)
    except FileExistsError: return False
    with io.open(fd, "w", encoding="utf-8") as f: f.write(json.dumps(t, ensure_ascii=False, indent=1))
    return True


def ler_args(args):
    """{"enfileirar", "filtro", "pular"} da linha de comando; Erro com o motivo."""
    op = {"enfileirar": False, "filtro": [], "pular": []}
    i = 0
    while i < len(args):
        a = args[i]; i += 1
        if a == "--enfileirar": op["enfileirar"] = True
        elif a == "--pular":
            ts = []
            while i < len(args) and not args[i].startswith("--"): ts.append(args[i]); i += 1
            if not ts: raise Erro(u"--pular pede os trechos das pastas a deixar de fora")
            op["pular"] += ts
        elif a.startswith("--"):
            raise Erro(u"opção desconhecida: %s (use --enfileirar, --pular <trechos>, trechos das pastas, ou nada para só listar)" % a)
        else: op["filtro"].append(a)
    return op


def main(args):
    try:
        op = ler_args(args)
    except Erro as ex:
        print(u"%s" % ex); return 2
    if op["enfileirar"] and not RB._dono_ok():
        print(u"rode como o dono da fila (sudo -u agentes ...): o ticket gravado por outro usuário o agente não regrava")
        return 2
    regs = candidatas(op["filtro"], op["pular"])
    print(u"order bumps em pt-BR para o operador: %d pasta(s) com docs/05-bumps.md em %s%s" % (
        len(regs), os.path.join(config.OFERTAS_DIR, "CONSTRUCAO"),
        u"" if op["enfileirar"] else u" (só a lista: nada é gravado; --enfileirar grava os tickets)"))
    if op["pular"]: print(u"fora desta vez (--pular): %s" % u", ".join(op["pular"]))
    gravados = 0
    for r in regs:
        if r["situacao"] == u"português": continue
        print(u"[%s] %s | %s | %s, %d bump(s)%s" % (r["situacao"], r["id"], r["oferta"], I.dados(r["idioma"])["idioma_nome"],
                                                    r["bumps"], (u" | %s" % r["motivo"]) if r["motivo"] else u""))
        if r["situacao"] == u"enfileirar":
            for f in r["falta"][:2]: print(u"    hoje: %s" % f[:200])
            if op["enfileirar"]:
                if gravar(r): gravados += 1; print(u"    gravado: fila/%s.json" % r["id"])
                else: print(u"    não gravado: fila/%s.json apareceu no meio do caminho" % r["id"])
    conta = lambda v: sum(1 for r in regs if r["situacao"] == v)
    print(u"resumo: %d pasta(s): %d a enfileirar, %d já na fila, %d completa(s), %d ocupada(s), %d sem bump, %d em português%s" % (
        len(regs), conta(u"enfileirar"), conta(u"já na fila"), conta(u"completa"), conta(u"ocupada"), conta(u"sem bump"),
        conta(u"português"), (u" | gravados: %d" % gravados) if op["enfileirar"] else u""))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
