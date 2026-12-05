# -*- coding: utf-8 -*-
"""Registra o estilo de entregável escolhido pelo operador em docs/07-estilo.md, quando NÃO é 'concorrente'.

    python3 estilo.py <oferta_dir> <cofre/nome | concorrente>

Com 'concorrente' não faz nada (o passo de ingestão já gravou docs/07-estilo.md). Com um estilo do vault, aponta
para a pasta dele e copia o resumo do ESTILO.md, para o passo do entregável usar a receita e as refs de lá.
"""
import io, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import config


def main(oferta_dir, escolha):
    alvo = os.path.join(oferta_dir, "docs", "07-estilo.md")
    if escolha in ("", "concorrente"):
        print(u"estilo do concorrente: nada a fazer aqui" if os.path.exists(alvo) else u"AVISO: docs/07-estilo.md ainda não existe")
        return 0
    cofre, _, nome = escolha.partition("/")
    raiz = os.path.join(config.VAULT_DIR, "estilos")
    # A pasta de estilos NAO vem no pacote: ela nasce quando o operador ingere o primeiro estilo.
    # Sem esta guarda o os.listdir abaixo estoura FileNotFoundError num kit recem-instalado --
    # o irmao `garimpo/recomendar_estilos.py` guarda o mesmo caminho do mesmo jeito.
    if not os.path.isdir(raiz):
        print(u"cofre de estilos ausente:", raiz)
        print(u"  nao ha estilo destilado nesta maquina ainda. Ou baixe o cofre do site do arsenal")
        print(u"  (INSTALAR.md, secao 6), ou rode o passo com 'concorrente': o cofre enche com o")
        print(u"  estilo que cada oferta construida ingere, e da terceira em diante ja da para reaproveitar.")
        return 1
    pasta = os.path.join(raiz, cofre, nome) if nome else next((os.path.join(raiz, c, cofre) for c in os.listdir(raiz) if os.path.isdir(os.path.join(raiz, c, cofre))), "")
    if not pasta or not os.path.isdir(pasta):
        print(u"estilo não encontrado no vault:", escolha); return 1
    estilo_md = io.open(os.path.join(pasta, "ESTILO.md"), encoding="utf-8", errors="replace").read() if os.path.exists(os.path.join(pasta, "ESTILO.md")) else u""
    refs = os.path.join(pasta, "refs", "paginas")
    n = len([f for f in os.listdir(refs)]) if os.path.isdir(refs) else 0
    os.makedirs(os.path.dirname(alvo), exist_ok=True)
    io.open(alvo, "w", encoding="utf-8").write(
        u"# Estilo do entregável (escolhido pelo operador)\n\n**Estilo:** %s\n**Pasta:** %s\n**Receita:** ESTILO.md e PROMPT-BASE.md dessa pasta\n**Referências:** refs/paginas (%d imagens) são os _REF do pacote\n\n"
        u"Não ingerir nada do concorrente: o operador escolheu um estilo já destilado.\n\n---\n\n%s\n" % (escolha, pasta, n, estilo_md[:6000]))
    print(u"estilo registrado:", escolha, u"(%d refs)" % n)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ""))
