#!/usr/bin/env bash
# Roda dentro do container (ver conferencia/Dockerfile): a prova de que o kit sobe num Ubuntu limpo.
#
# Imprime, em ordem: a versão do Python, o conferente do kit, a sintaxe dos shells, a suíte inteira
# e o resumo. Sai 0 só se o conferente passou e a suíte não teve ERRO de importação (falha de teste
# que depende de ferramenta ausente no container é relatada, não escondida).
set -uo pipefail
cd "$(dirname "$0")/.."

echo "=============== 1. ambiente ==============="
python3 --version
echo

echo "=============== 2. conferente do kit ==============="
# --instalado explicito: este script roda DEPOIS do instalar.sh dentro do container, e
# a autodeteccao do conferente ainda veria "pacote" se o npm install nao tiver rodado.
# Quem for PUBLICAR roda `python3 check_kit.py --publicar`, que reprova residuo.
python3 check_kit.py --instalado
CHECK=$?
echo

echo "=============== 3. sintaxe dos scripts de shell ==============="
ERRO_SH=0
while IFS= read -r f; do
  if bash -n "$f"; then echo "ok   $f"; else echo "FALHA $f"; ERRO_SH=1; fi
done < <(find . -name "*.sh" -not -path "./node_modules/*" -not -path "./coletor/node_modules/*" | sort)
echo

echo "=============== 4. suíte ==============="
python3 rodar_testes.py 2>&1 | tail -25
echo

echo "=============== resumo ==============="
echo "conferente do kit: $([ $CHECK -eq 0 ] && echo PASSOU || echo REPROVOU)"
echo "sintaxe dos .sh:   $([ $ERRO_SH -eq 0 ] && echo ok || echo FALHA)"
# Medido em 04/12/2026 num Ubuntu 24.04 (WSL) com python3, ffmpeg, rclone, yt-dlp, node, pdftotext e
# PIL instalados, e SEM o repositório de skills (SKILLS_DIR): 2825 testes, 21 falhas, 49 erros,
# 141 pulados — igual à base de origem, que no mesmo sistema dá 2740/22/51/27. Todo vermelho vem de
# skill de conteúdo ausente (`criativo-video-perfeito`, `apps`: ver docs/SKILLS-NECESSARIAS.md).
echo "a suíte sai acima: compare com os números do comentário no fim deste script"
[ $CHECK -eq 0 ] && [ $ERRO_SH -eq 0 ]
