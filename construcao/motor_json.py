# -*- coding: utf-8 -*-
u"""Valida o `motor.json` de uma oferta contra o esquema, e diz o que falta.

    python3 construcao/motor_json.py <caminho do motor.json>

O `motor.json` é o que faz o app ser **interpretado** em vez de gerado: o esqueleto é fixo e lê este
arquivo. Então um `motor.json` errado é um app errado, e a conferência tem que acontecer antes de o
app existir, não depois.

O esquema não mora aqui: mora em `skills/apps/esqueleto/esquema.json`, que é o mesmo arquivo
que o passo do fluxo manda o agente ler antes de escrever. Uma fonte da verdade só, e acrescentar
uma chave ao esquema não pede código novo.

Três coisas do esquema vieram de medir o `motor.md` de verdade (740 linhas), e não do rascunho:

- **três classes, não duas.** O `motor.md` usa S (o sistema já sabe), C (o sistema calcula, por regra
  com fonte) e P (só a pessoa sabe). Linha C **não é entrada**: é cálculo, com fórmula e fonte, e vai
  na lista `calculos`. Entrada com `classe: "C"` é recusada com essa frase;
- **bloqueio tem escopo.** O BLOQUEIO 8 trava só o total do custo, e a ficha sai mesmo assim. Sem o
  campo `trava`, esse bloqueio trancaria a costureira fora do próprio documento;
- **avisos existem e não bloqueiam.** São dez no `motor.md`, cada um com a condição e a fonte.

Nenhum número do app sai sem fonte: por isso `fonte` é obrigatória em entrada, cálculo, modelo do
catálogo, ajuste e aviso.
"""
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import config

CAMINHO_ESQUEMA = os.path.join(config.SKILLS_DIR, u"apps", u"esqueleto", u"esquema.json")


_ESQUEMA = None


def _esquema():
    u"""O esquema, lido na primeira vez que alguém precisa dele, não no import.

    Por que preguiçoso: o arquivo mora numa SKILL de conteúdo (`skills/apps/esqueleto/`), que não
    vem no pacote e pode não estar instalada. Lido no topo do módulo, a falta dela derrubava o
    import de quem só passa por aqui (o painel importa `construcao.app_upsell`), e o erro aparecia
    na subida do serviço, longe da causa. Agora quem não usa o motor de JSON não paga nada, e quem
    usa recebe o caminho que falta na mensagem."""
    global _ESQUEMA
    if _ESQUEMA is None:
        try:
            with io.open(CAMINHO_ESQUEMA, encoding="utf-8") as f:
                _ESQUEMA = json.load(f)
        except IOError:
            raise IOError(u"falta o esquema do esqueleto do app em %s: instale a skill `apps` "
                          u"(ver docs/SKILLS-NECESSARIAS.md)" % CAMINHO_ESQUEMA)
    return _ESQUEMA

_TIPOS = {u"str": (str,), u"int": (int,), u"num": (int, float), u"bool": (bool,),
          u"lista": (list,), u"objeto": (dict,)}


def _lista_por_extenso(valores):
    u"""['a', 'b', 'c'] -> 'a, b nem c', que é como a frase do erro lê melhor."""
    v = list(valores)
    if len(v) == 1:
        return v[0]
    return u", ".join(v[:-1]) + u" nem " + v[-1]


def _campo(caminho, valor, regra, erros, presente):
    u"""Confere um campo contra a sua regra. `presente` diz se a chave existia."""
    if not presente:
        if not regra.get(u"opcional"):
            erros.append(u"%s: faltando" % caminho)
        return
    tipos = _TIPOS.get(regra[u"tipo"])
    if tipos and not isinstance(valor, tipos) or (regra[u"tipo"] != u"bool" and isinstance(valor, bool)):
        erros.append(u"%s: era para ser %s" % (caminho, regra[u"tipo"]))
        return
    vazio = valor in (u"", [], {}, None)
    if vazio and not regra.get(u"vazio_vale") and not regra.get(u"opcional"):
        erros.append(u"%s: faltando" % caminho)
        return
    if u"igual" in regra and valor != regra[u"igual"]:
        erros.append(u"%s: %s" % (caminho, regra.get(u"recusa_outro") or
                                  (u"só %s" % regra[u"igual"])))
        return
    recusa = regra.get(u"recusa") or {}
    if isinstance(valor, (str, int, float)) and valor in recusa:
        erros.append(u"%s: %s" % (caminho, recusa[valor]))
        return
    if u"um_de" in regra and valor not in regra[u"um_de"]:
        erros.append(u"%s: %s" % (caminho, regra.get(u"recusa_outro") or
                                  (u'"%s" não é %s' % (valor, _lista_por_extenso(regra[u"um_de"])))))
    # lista cujos itens sao de um conjunto fechado: o BLOQUEIO 4 do motor.md trava a metragem E a
    # emissao, entao `trava` e lista, e cada item dela tem o proprio caminho no erro
    for i, item in enumerate(valor if u"cada_um_de" in regra and isinstance(valor, list) else []):
        if item not in regra[u"cada_um_de"]:
            erros.append(u'%s[%d]: "%s" não é %s'
                         % (caminho, i, item, _lista_por_extenso(regra[u"cada_um_de"])))


def validar(d, esquema=None):
    u"""Os erros do `motor.json`, um por linha; lista vazia quer dizer válido.

    Devolve **todos** de uma vez, e não o primeiro: quem escreve o arquivo precisa ver tudo o que
    falta numa passada só, senão a correção vira pingue-pongue.
    """
    esquema = esquema or _esquema()
    erros = []
    if not isinstance(d, dict):
        return [u"o motor.json era para ser um objeto"]
    for chave, regra in sorted(esquema[u"topo"].items()):
        antes = len(erros)
        _campo(chave, d.get(chave), regra, erros, chave in d)
        if chave not in d or len(erros) > antes:
            # o campo de topo ja errou: descer nele so acrescentaria ruido ao mesmo problema
            continue
        valor = d[chave]
        if regra[u"tipo"] == u"objeto" and u"campos" in regra:
            for sub, subregra in sorted(regra[u"campos"].items()):
                _campo(u"%s.%s" % (chave, sub), valor.get(sub), subregra, erros, sub in valor)
        if regra[u"tipo"] == u"lista" and u"item" in regra:
            molde = esquema[u"itens"][regra[u"item"]]
            for i, item in enumerate(valor):
                if not isinstance(item, dict):
                    erros.append(u"%s[%d]: era para ser objeto" % (chave, i))
                    continue
                for campo, subregra in sorted(molde.items()):
                    _campo(u"%s[%d].%s" % (chave, i, campo), item.get(campo), subregra,
                           erros, campo in item)
    _formulas(d, erros)
    _secoes(d, erros)
    _mostrar_quando(d, erros)
    _frases_da_tela(d, erros)
    return erros


RX_FORMULA = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$|^[0-9.]+$")
_SIMBOLOS = set(u"+-*/() 	")


def _fatiar(s):
    u"""As peças da fórmula, do mesmo jeito que o `fatiar` do `motor.js` faz, para os dois
    concordarem sobre o que é uma peça."""
    pecas, atual = [], u""
    for c in s:
        if c in u"+-*/()":
            if atual.strip():
                pecas.append(atual.strip())
            pecas.append(c)
            atual = u""
        else:
            atual += c
    if atual.strip():
        pecas.append(atual.strip())
    return pecas


def formula_valida(f):
    u"""Uma fórmula é número, nome de entrada, os quatro operadores e parênteses. Nada mais.

    O app avalia essa fórmula no navegador da costureira. Se ela pudesse ser qualquer expressão,
    um `motor.json` errado (ou mexido) viraria execução de código na máquina dela. Por isso a
    conferência é aqui, antes de o app existir, e o avaliador do `motor.js` não usa `eval`.

    Não basta olhar os caracteres: `a ** 2` só tem caracteres permitidos e é potência em JavaScript.
    Então a conferência é da forma da conta, operando e operador se alternando, com menos unário e
    parênteses equilibrados.
    """
    s = u"%s" % (f or u"")
    if not s.strip():
        return False
    espera_operando, profundidade = True, 0
    for p in _fatiar(s):
        if p in u"+-*/":
            if espera_operando:
                if p != u"-":
                    return False
                continue
            espera_operando = True
        elif p == u"(":
            if not espera_operando:
                return False
            profundidade += 1
        elif p == u")":
            if espera_operando or not profundidade:
                return False
            profundidade -= 1
        else:
            if not espera_operando or not RX_FORMULA.match(p):
                return False
            espera_operando = False
    return not espera_operando and profundidade == 0


def _formulas(d, erros):
    u"""Toda fórmula do arquivo, onde ela estiver, passa pelo `formula_valida`."""
    for i, c in enumerate(d.get(u"calculos") or []):
        if isinstance(c, dict) and u"formula" in c and not formula_valida(c[u"formula"]):
            erros.append(u"calculos[%d].formula: %r não é fórmula (número, nome de entrada, "
                         u"+ - * / e parênteses)" % (i, c[u"formula"]))
    for i, m in enumerate(d.get(u"catalogo") or []):
        if not isinstance(m, dict) or not isinstance(m.get(u"metragem"), dict):
            continue
        for largura, f in sorted(m[u"metragem"].items()):
            if not formula_valida(f):
                erros.append(u"catalogo[%d].metragem[%s]: %r não é fórmula (número, nome de "
                             u"entrada, + - * / e parênteses)" % (i, largura, f))


def _secoes(d, erros):
    u"""A seção decide quantas telas o app tem: uma seção, um passo. Duas regras.

    Ou **todas** as entradas declaram seção, ou nenhuma, que é a tela única. Metade declarando
    deixaria as outras sem tela nenhuma. E as entradas de uma seção ficam **juntas** na lista:
    seção que volta depois de outra viraria duas telas com o mesmo nome.

    Antes disto o corte era feito no `app.js`, a cada 6 entradas, por contagem, e o nome de cada
    passo era escrito à mão num `textos.json` paralelo. Batia por sorte: uma entrada a mais no meio
    da lista e o rótulo passava a mentir, sem nada reclamar.
    """
    cru = d.get(u"entradas") or []
    pares = [(i, (e.get(u"secao") or u"")) for i, e in enumerate(cru) if isinstance(e, dict)]
    if not any(nome for _, nome in pares):
        return
    vistas, atual = set(), None
    for i, nome in pares:
        if not nome:
            erros.append(u"entradas[%d].secao: faltando, porque outra entrada declara seção" % i)
            continue
        if nome != atual and nome in vistas:
            erros.append(u'entradas[%d].secao: "%s" já fechou: as entradas de uma seção ficam '
                         u"juntas" % (i, nome))
        vistas.add(nome)
        atual = nome


# As condicoes que o esqueleto calcula a partir do estado inteiro. Nenhuma delas serve de
# `mostrar_quando`: `a_definir` pergunta quais entradas estao visiveis, entao uma entrada que se
# esconde por `a_definir` perguntaria por si mesma, e o app travava em volta.
DERIVADAS = (u"a_definir", u"medida_faltando", u"sem_preco")


def _mostrar_quando(d, erros):
    for i, e in enumerate(d.get(u"entradas") or []):
        if not isinstance(e, dict):
            continue
        q = e.get(u"mostrar_quando")
        # dentro de um "e:" a derivada continua sendo derivada, e o "e" nao pode servir de esconderijo
        dentro = [p.strip() for p in q[2:].split(u";")] if isinstance(q, str) and q.startswith(u"e:") else []
        if q in DERIVADAS or any(p in DERIVADAS for p in dentro):
            erros.append(u'entradas[%d].mostrar_quando: "%s" olha o estado inteiro e nao serve '
                         u"para esconder pergunta" % (i, q))


# O app nao fala de si mesmo para quem o comprou. Os apps da casa nao tem manutencao: a v1 e a
# unica versao que vai existir, entao uma frase que confessa a versao diz ao comprador que ele
# comprou um produto pela metade, e uma que manda falar com alguem o tira do app que ele acabou de
# pagar. Se a unica saida de um bloqueio e mentir na resposta ou sair do app, a pergunta nao
# deveria existir: o desenho e que esta errado, e nenhuma frase o conserta.
CONFISSOES = (u"nesta versão", u"nesta versao", u"por enquanto", u"em breve", u"futuramente",
              u"não suportado", u"nao suportado", u"não suporta", u"nao suporta",
              u"ainda não atende", u"ainda nao atende")
PORTA_PARA_FORA = (u"fale com", u"falar com", u"entre em contato", u"o dono", u"suporte",
                   u"fora do app", u"fora deste app", u"nosso time")
RX_VERSAO = re.compile(r"\bv[0-9]+\b")


def _frases_da_tela(d, erros):
    u"""Cada frase de bloqueio e de aviso, que e o que a pessoa le quando alguma coisa trava."""
    alvos = []
    for i, b in enumerate(d.get(u"bloqueios") or []):
        if isinstance(b, dict):
            alvos.append((u"bloqueios[%d].mensagem" % i, b.get(u"mensagem")))
            alvos.append((u"bloqueios[%d].resolve_com" % i, b.get(u"resolve_com")))
    for i, a in enumerate(d.get(u"avisos") or []):
        if isinstance(a, dict):
            alvos.append((u"avisos[%d].texto" % i, a.get(u"texto")))
    for caminho, texto in alvos:
        if not isinstance(texto, str):
            continue
        baixo = texto.lower()
        achada = RX_VERSAO.search(baixo)
        if achada:
            erros.append(u'%s: "%s" conta ao comprador que o app tem versão; a que ele tem é a '
                         u"única que vai existir" % (caminho, achada.group(0)))
        for p in CONFISSOES:
            if p in baixo:
                erros.append(u'%s: "%s" diz que o app está pela metade' % (caminho, p))
        for p in PORTA_PARA_FORA:
            if p in baixo:
                erros.append(u'%s: "%s" tira a pessoa do app; diga o que ela resolve aqui dentro'
                             % (caminho, p))


def ler(caminho):
    u"""(dicionário, erros). Arquivo que falta ou JSON quebrado vira erro, não exceção."""
    if not os.path.isfile(caminho):
        return {}, [u"não achei o arquivo: %s" % caminho]
    try:
        with io.open(caminho, encoding="utf-8") as f:
            d = json.load(f)
    except ValueError as ex:
        return {}, [u"o arquivo não é JSON válido: %s" % ex]
    return d, validar(d)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(u"uso: motor_json.py <caminho do motor.json>")
        sys.exit(2)
    _d, _erros = ler(sys.argv[1])
    for e in _erros:
        print(e)
    print(u"%d erro(s)" % len(_erros))
    sys.exit(1 if _erros else 0)
