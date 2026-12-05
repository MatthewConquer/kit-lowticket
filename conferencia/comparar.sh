#!/usr/bin/env bash
# Compara os vermelhos das duas suítes pelo identificador COMPLETO do teste (modulo.Classe.teste),
# e separa o que é comparável do que não é.
#
# Por que o identificador completo: `sed 's/ (.*//'` deixa só "FAIL: test_x", e o kit e a base têm
# arquivos de teste diferentes — o saneamento tirou os testes dos subsistemas que saíram, pôs os
# testes do garimpo novo e renomeou os do painel. Um teste que só existe de um lado não pode estar
# vermelho no outro, então contá-lo como "vermelho novo" infla a conta. Quais são esses módulos o
# script não chuta: ele lista os dois diretórios `tests/` em tempo de execução (mod_kit, mod_base)
# e imprime a diferença, então isto continua certo quando os arquivos mudarem de nome outra vez.
#
#   bash conferencia/comparar.sh /root/prova/saida
set -uo pipefail
OUT="${1:-${PROVA_DIR:-/root/prova}/saida}"

python3 - "$OUT" <<'PY'
import os, re, sys, collections
out = sys.argv[1]

def vermelhos(arq):
    u"""{identificador completo: (tipo, causa)} de cada FAIL/ERROR da saída da suíte."""
    txt = open(arq, encoding="utf-8", errors="replace").read()
    d = {}
    # O bloco do unittest é: "====" / "FAIL: nome (ident)" / "----" / traceback / linha em branco.
    # O corpo começa DEPOIS da linha de tracinhos, senão a busca pelo fim casa nela e o corpo sai
    # vazio (foi o que produziu "(sem linha de erro)" na primeira versão desta função).
    for m in re.finditer(
            r"^(FAIL|ERROR): (\S+) \(([^)\s]+)[^)]*\)[^\n]*\n-{20,}\n(.*?)(?=\n={20,}|\n-{20,}\n(?:Ran |OK|FAILED)|\Z)",
            txt, re.S | re.M):
        tipo, nome, ident, corpo = m.groups()
        causa = ""
        for linha in corpo.strip().splitlines():
            linha = linha.strip()
            if re.match(r"^[\w.]*(Error|Exception)\b", linha):
                causa = linha
        if not ident.endswith(nome):          # "ERROR: test_x (mod.Classe)" sem o teste no fim
            ident = ident + "." + nome
        d[ident] = (tipo, causa or "(sem linha de erro)")
    return d

def modulos(suite_txt, raiz):
    return set(os.path.splitext(f)[0] for f in os.listdir(raiz) if f.startswith("test_") and f.endswith(".py"))

kit  = vermelhos(os.path.join(out, "kit-suite.txt"))
base = vermelhos(os.path.join(out, "base-suite.txt"))
mod_kit  = modulos(None, os.environ.get("PROVA_DIR", "/root/prova") + "/kit/tests")
mod_base = modulos(None, os.environ.get("PROVA_DIR", "/root/prova") + "/base/tests")

so_kit = sorted(k for k in kit if k not in base)
# Um vermelho do kit é COMPARÁVEL só se o módulo dele existe na base E a base CONSEGUIU CARREGÁ-LO.
# As duas condições são diferentes, e a segunda é a que mais pesa: na base, os módulos que importam
# a skill de vídeo viram UM vermelho cada (`unittest.loader._FailedTest`), porque o import morre
# antes de qualquer teste rodar. No kit as skills vêm dentro do pacote, esses módulos carregam, e
# as centenas de testes de dentro deles passam a contar um a um. Comparar identificador que só
# existe de um lado não mede regressão, mede COBERTURA NOVA — e um portão que nunca pode passar
# ninguém lê.
def mod(ident):
    return ident.split(".")[0]

nao_carrega = set()
for ident in base:
    if "_FailedTest" in ident:
        nao_carrega.add(ident.rsplit(".", 1)[-1])

comparavel   = [k for k in so_kit if mod(k) in mod_base and mod(k) not in nao_carrega]
incomparavel = [k for k in so_kit if mod(k) not in mod_base or mod(k) in nao_carrega]

print("=== contagem por identificador completo ===")
print("vermelhos no kit:            %d" % len(kit))
print("vermelhos na base:           %d" % len(base))
print("vermelhos so no kit:         %d" % len(so_kit))
print("  dos quais em modulo que a base nao tem ou nao carrega (nao comparavel): %d" % len(incomparavel))
print("  dos quais COMPARAVEIS (modulo existe na base e la nao esta vermelho): %d" % len(comparavel))
print()
print("=== modulos de teste so do kit (nao existem na base) ===")
for m in sorted(mod_kit - mod_base):
    print("  " + m)
print("=== modulos de teste so da base ===")
for m in sorted(mod_base - mod_kit):
    print("  " + m)
print()

def familia(c):
    c = re.sub(r"0x[0-9a-f]+", "0xHEX", c)
    c = re.sub(r"/tmp/[\w.-]+", "/tmp/X", c)
    return re.sub(r"\d+", "N", c)[:150]

for titulo, lista in (("COMPARAVEIS (vermelho novo do kit)", comparavel),
                      ("NAO COMPARAVEIS (teste so existe no kit)", incomparavel)):
    print("=== %s: %d ===" % (titulo, len(lista)))
    cont = collections.Counter(familia(kit[k][1]) for k in lista)
    print("-- por familia de causa --")
    for causa, n in cont.most_common():
        print("%5d  %s" % (n, causa))
    print("-- por modulo --")
    for m, n in collections.Counter(mod(k) for k in lista).most_common():
        print("%5d  %s" % (n, m))
    print()

with open(os.path.join(out, "comparaveis.txt"), "w", encoding="utf-8") as fh:
    for k in comparavel:
        fh.write("%s: %s\n      %s\n" % (kit[k][0], k, kit[k][1][:200]))
with open(os.path.join(out, "nao-comparaveis.txt"), "w", encoding="utf-8") as fh:
    for k in incomparavel:
        fh.write("%s: %s\n      %s\n" % (kit[k][0], k, kit[k][1][:200]))
print("listas em %s/comparaveis.txt e %s/nao-comparaveis.txt" % (out, out))
PY
