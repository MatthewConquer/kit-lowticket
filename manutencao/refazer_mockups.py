# -*- coding: utf-8 -*-
u"""Refaz os mockups de uma oferta já construída, quando o estilo escolhido foi o errado.

    python3 manutencao/refazer_mockups.py --guardar <oferta_dir>    (primeiro passo do fluxo refazer-mockups)
    python3 manutencao/refazer_mockups.py --enfileirar <id do ticket da construção>

O caso que pediu isto: a oferta do inverter em francês saiu com a família de mockup de bônus de uma
oferta de musculação, escolhida por engano na tela de estilos (05/10/2026). Trocar a escolha na tela
não bastava: as imagens já estavam geradas, e o passo do Codex é retomável, então ele pula o que já
existe em Mockups/saida/ e nada seria refeito.

A ordem importa: o pacote velho sai de cena ANTES de o novo nascer, e a página só troca de imagem no
último passo. Assim a oferta nunca fica no ar sem mockup, nem com meia embalagem nova.
"""
import io, json, os, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import config

PASTA = "Mockups"
GUARDADOS = "_antes-rodada-%d"
MOVER = ("prompts", "anexos", "saida")
ARQUIVOS = ("PROMPT-CODEX.txt", "LEIA-ME.txt")


def _proxima_rodada(mock_dir):
    n = 1
    while os.path.exists(os.path.join(mock_dir, GUARDADOS % n)): n += 1
    return n


def guardar(oferta_dir, rodada=None):
    u"""Tira o pacote de mockups da frente, inteiro, sem apagar nada. Devolve a pasta onde ele ficou.

    Vai tudo junto: os prompts, os anexos de referência (que são do estilo velho), as imagens de
    saida/ e o PROMPT-CODEX.txt. O passo seguinte escreve o pacote novo do zero, e o Codex, que pula
    o que já existe em saida/, encontra a pasta vazia e gera tudo de novo.

    A pagina/img/ não é tocada: os mockups antigos continuam no ar até o último passo trocá-los."""
    mock = os.path.join(oferta_dir, PASTA)
    if not os.path.isdir(mock): return None
    tem = [d for d in MOVER if os.path.isdir(os.path.join(mock, d)) and os.listdir(os.path.join(mock, d))]
    tem += [a for a in ARQUIVOS if os.path.exists(os.path.join(mock, a))]
    if not tem:
        print(u"Mockups/ já está vazia: nada a guardar")
        return None
    destino = os.path.join(mock, GUARDADOS % (int(rodada) if rodada else _proxima_rodada(mock)))
    os.makedirs(destino)
    for d in MOVER:
        origem = os.path.join(mock, d)
        if not os.path.isdir(origem): continue
        shutil.move(origem, os.path.join(destino, d))
        os.makedirs(origem)              # a pasta de trabalho volta vazia, pronta para o pacote novo
    for a in ARQUIVOS:
        p = os.path.join(mock, a)
        if os.path.exists(p): shutil.move(p, os.path.join(destino, a))
    print(u"pacote anterior guardado em %s" % os.path.relpath(destino, oferta_dir))
    return destino


def ticket(ticket_constr):
    u"""Cria o rmock-<oferta> a partir do ticket da construção, com a entrada dela.

    A entrada viaja inteira porque é dela que o prompt do pacote lê os três estilos escolhidos
    ({mockup_principal}, {mockup_bonus}, {mockup_completo}), que o operador acabou de trocar na tela
    de estilos. Um rmock pendente ou em andamento não é duplicado; um que já terminou é refeito."""
    x = ticket_constr["id"]
    for prefixo in ("constr-", "trad-"):
        if x.startswith(prefixo): x = x[len(prefixo):]; break
    tid = "rmock-" + x
    p = os.path.join(config.FILA_DIR, tid + ".json")
    if os.path.exists(p):
        try:
            with io.open(p, encoding="utf-8") as f: d = json.load(f)
        except Exception:
            d = {}
        if d.get("estado") in ("pendente", "em_andamento"): return tid, u"já existe um ticket: " + tid
        os.remove(p)
    t = {"id": tid, "oferta": ticket_constr["oferta"], "fluxo": "refazer-mockups", "prioridade": 3,
         "entrada": dict(ticket_constr.get("entrada") or {}), "estado": "pendente", "passo": 0,
         "origem": ticket_constr["id"]}
    tmp = p + ".tmp"
    with io.open(tmp, "w", encoding="utf-8") as f: f.write(json.dumps(t, ensure_ascii=False, indent=1))
    os.replace(tmp, p)
    return tid, None


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--guardar" in args:
        i = args.index("--guardar")
        oferta_dir = args[i + 1]
        rodada = args[args.index("--rodada") + 1] if "--rodada" in args else None
        guardar(oferta_dir, rodada)
        sys.exit(0)
    if "--enfileirar" in args:
        from painel import dados as D
        cid = args[args.index("--enfileirar") + 1]
        t = D.ticket(cid)
        if not t:
            print(u"ticket não encontrado: %s" % cid); sys.exit(1)
        tid, erro = ticket(t)
        print(erro or (u"na fila: " + tid)); sys.exit(1 if erro else 0)
    print(__doc__)
