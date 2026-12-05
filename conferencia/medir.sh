#!/usr/bin/env bash
# Mede as duas suítes no mesmo Linux e classifica os vermelhos que são só do kit.
#   bash conferencia/medir.sh            (os repositórios já copiados por rodar_no_linux.sh)
set -uo pipefail
# O diretorio de trabalho vem do ambiente. Chumbado, duas rodadas simultaneas na mesma
# distro escrevem uma em cima da outra: uma morre e a outra SOBREVIVE imprimindo numeros
# com cara de normal, que e o pior dos dois resultados. O `tudo.sh` deriva um por rodada.
WORK="${PROVA_DIR:-/root/prova}"
OUT="$WORK/saida"
mkdir -p "$OUT"

echo "=============== ferramentas no PATH ==============="
for t in python3 ffmpeg ffprobe rclone yt-dlp node npm pdftotext; do
  printf '%-10s ' "$t"
  command -v "$t" || echo MISSING
done
python3 - <<'PY'
for m in ("PIL", "requests", "yaml"):
    try:
        __import__(m)
        print("py %-10s ok" % m)
    except Exception as e:
        print("py %-10s FALTA (%s)" % (m, e))
PY
echo

echo "=============== (a) kit: conferencia/provar.sh ==============="
cd "$WORK/kit"
bash conferencia/provar.sh > "$OUT/kit-provar.txt" 2>&1
echo "provar.sh saiu com $?"
tail -40 "$OUT/kit-provar.txt"
echo

echo "=============== kit: suíte completa ==============="
python3 rodar_testes.py > "$OUT/kit-suite.txt" 2>&1
grep -E "^(Ran |OK|FAILED)" "$OUT/kit-suite.txt" | tail -3
echo

echo "=============== (b) base: python3 rodar_testes.py ==============="
cd "$WORK/base"
python3 rodar_testes.py > "$OUT/base-suite.txt" 2>&1
grep -E "^(Ran |OK|FAILED)" "$OUT/base-suite.txt" | tail -3
echo

echo "=============== (c) comparação ==============="
grep -E "^(FAIL|ERROR):" "$OUT/kit-suite.txt"  | sed 's/ (.*//' | sort -u > "$OUT/kit-vermelhos.txt"
grep -E "^(FAIL|ERROR):" "$OUT/base-suite.txt" | sed 's/ (.*//' | sort -u > "$OUT/base-vermelhos.txt"
comm -23 "$OUT/kit-vermelhos.txt" "$OUT/base-vermelhos.txt" > "$OUT/so-no-kit.txt"
printf 'vermelhos no kit:  %s\n' "$(wc -l < "$OUT/kit-vermelhos.txt")"
printf 'vermelhos na base: %s\n' "$(wc -l < "$OUT/base-vermelhos.txt")"
printf 'so no kit:         %s\n' "$(wc -l < "$OUT/so-no-kit.txt")"
echo

echo "=============== causa de cada vermelho só do kit ==============="
# Para cada nome só do kit, pega a causa (última linha de erro do bloco dele na saída da suíte).
python3 - "$OUT/kit-suite.txt" "$OUT/so-no-kit.txt" > "$OUT/so-no-kit-causas.txt" <<'PY'
import re, sys, collections
saida, lista = sys.argv[1], sys.argv[2]
texto = open(saida, encoding="utf-8", errors="replace").read()
# Cada bloco começa numa linha "FAIL: nome (caminho)" ou "ERROR: ..." e vai até a régua seguinte.
blocos = {}
for m in re.finditer(r"^(FAIL|ERROR): (\S+)[^\n]*\n(.*?)(?=^======|^-{60,}\s*$\n^Ran )",
                     texto, re.S | re.M):
    tipo, nome, corpo = m.group(1), m.group(2), m.group(3)
    causa = ""
    for linha in corpo.strip().splitlines():
        linha = linha.strip()
        if re.match(r"^[A-Za-z_.]*(Error|Exception|Warning)\b", linha) or linha.startswith("AssertionError"):
            causa = linha
    blocos["%s: %s" % (tipo, nome)] = causa or (corpo.strip().splitlines() or [""])[-1].strip()

nomes = [l.rstrip("\n") for l in open(lista, encoding="utf-8") if l.strip()]
grupos = collections.Counter()
def familia(c):
    c = re.sub(r"0x[0-9a-f]+", "0xHEX", c)
    c = re.sub(r"/tmp/[\w.-]+", "/tmp/X", c)
    return re.sub(r"\d+", "N", c)[:160]

print("--- por família de causa ---")
for nome in nomes:
    grupos[familia(blocos.get(nome, "(causa nao localizada)"))] += 1
for causa, n in grupos.most_common():
    print("%4d  %s" % (n, causa))
print()
print("--- nome -> causa ---")
for nome in nomes:
    print("%s\n      %s" % (nome, blocos.get(nome, "(causa nao localizada)")[:200]))
PY
sed -n '1,60p' "$OUT/so-no-kit-causas.txt"
echo
echo "(lista completa nome -> causa em $OUT/so-no-kit-causas.txt)"
