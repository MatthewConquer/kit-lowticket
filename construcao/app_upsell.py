# -*- coding: utf-8 -*-
u"""Monta o app da oferta e roda os casos dela.

    python3 construcao/app_upsell.py montar <pasta da oferta>
    python3 construcao/app_upsell.py provar <pasta da oferta>

São os dois passos `script` do `projetar-upsell` que vêm depois do `motor-json`. Antes deles o
fluxo entregava a planta do app e parava: alguém copiava o esqueleto à mão, escrevia o `motor.json`
à mão e rodava o `node` à mão, uma vez por oferta.

O que cada um faz:

- **montar** lê `Upsell/motor.json` e `Upsell/casos.json`, que o passo anterior escreveu, e deixa
  `Upsell/app/` pronto para abrir: o esqueleto (a conta e a tela), o template (a aparência), o
  motor e os casos;
- **provar** roda `node testes.js` contra essa pasta. O código de saída dele é o que reprova o
  passo: app que não passa nos próprios casos não chega ao dono.

Três decisões que o código carrega, e o motivo de cada uma:

- **o motor errado não chega a virar app.** Quem recusa é o mesmo `motor_json.py` do passo
  anterior, antes de a pasta existir. Um app montado em cima de um motor fora do esquema falharia
  no navegador do comprador, que é o pior lugar para descobrir;
- **o que é da casa se atualiza, o que é da oferta não.** O esqueleto, o template, o `motor.json` e
  os casos são reescritos a cada rodada: cópia velha de código da casa é defeito, e o `motor.json`
  precisa chegar corrigido quando o fluxo reroda o passo. Já o `textos.json` e o `tema.json` ficam
  como estão, porque são onde a mão humana mexe, e sobrescrever faria a correção sumir calada;
- **o `casos-do-esqueleto.json` não é copiado.** O `testes.js` só o lê quando não acha
  `testes/casos.json`, então uma cópia dele na pasta do app esconderia a falta dos casos da oferta
  provando o esqueleto no lugar dela, e saindo verde.
"""
import io
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import config
from construcao import motor_json

ESQUELETO = os.path.join(config.SKILLS_DIR, u"apps", u"esqueleto")
TEMPLATES = os.path.join(config.SKILLS_DIR, u"apps", u"templates")
PADRAO = u"consultor"

# o que o app precisa do esqueleto. O `esquema.json` e o `casos-do-esqueleto.json` ficam de fora:
# o primeiro e para quem escreve o motor, o segundo mascararia a falta dos casos da oferta.
DO_ESQUELETO = (u"motor.js", u"app.js", u"emitir.js", u"testes.js")

# arquivos da oferta: a mao humana mexe neles, entao uma rerodada nao os toca
DA_MAO = (u"textos.json", u"tema.json")


def _caminhos(pasta):
    up = os.path.join(pasta, u"Upsell")
    return up, os.path.join(up, u"app")


def _copiar(origem, destino, sobrescrever=True):
    if not sobrescrever and os.path.exists(destino):
        return False
    shutil.copy2(origem, destino)
    return True


def montar(pasta, template=PADRAO):
    u"""(ok, relato). Deixa `Upsell/app/` pronta para abrir, a partir do que o passo anterior escreveu."""
    up, app = _caminhos(pasta)
    caminho_motor = os.path.join(up, u"motor.json")
    caminho_casos = os.path.join(up, u"casos.json")

    if not os.path.isfile(caminho_motor):
        return False, (u"não achei o Upsell/motor.json: o passo motor-json é quem o escreve, "
                       u"a partir do Upsell/motor.md")
    d, erros = motor_json.ler(caminho_motor)
    if erros:
        return False, u"o Upsell/motor.json não passa no esquema:\n" + u"\n".join(erros)

    pasta_template = os.path.join(TEMPLATES, template)
    if not os.path.isdir(pasta_template):
        return False, u"não achei o template %s em %s" % (template, TEMPLATES)

    if not os.path.isdir(app):
        os.makedirs(app)
    testes = os.path.join(app, u"testes")
    if not os.path.isdir(testes):
        os.makedirs(testes)

    postos, guardados = [], []
    for nome in DO_ESQUELETO:
        origem = os.path.join(ESQUELETO, nome)
        if not os.path.isfile(origem):
            return False, u"o esqueleto não tem o %s" % nome
        _copiar(origem, os.path.join(app, nome))
        postos.append(nome)

    # do template vem a aparencia, arquivo por arquivo; a pasta `referencia/` fica de fora, que e
    # material de consulta de quem fez o template e nao entra no app do comprador.
    #
    # A logo e a excecao: ela nao e aparencia do template, e a cara da oferta. A do template so
    # entra quando a oferta nao tem a sua, porque lateral sem nada em cima parece defeito; se a
    # oferta tem, a dela manda, e rerodar o montador nao a desfaz.
    logo_da_oferta = os.path.join(up, u"logo.webp")
    tem_logo_propria = os.path.isfile(logo_da_oferta)
    for nome in sorted(os.listdir(pasta_template)):
        origem = os.path.join(pasta_template, nome)
        if not os.path.isfile(origem):
            continue
        if nome == u"logo.webp" and tem_logo_propria:
            continue
        if nome == u"logo.webp":
            if _copiar(origem, os.path.join(app, nome), False):
                postos.append(nome)
            continue
        _copiar(origem, os.path.join(app, nome))
        postos.append(nome)
    if tem_logo_propria:
        _copiar(logo_da_oferta, os.path.join(app, u"logo.webp"))
        postos.append(u"logo.webp (da oferta)")

    _copiar(caminho_motor, os.path.join(app, u"motor.json"))
    postos.append(u"motor.json")
    if os.path.isfile(caminho_casos):
        _copiar(caminho_casos, os.path.join(testes, u"casos.json"))
        postos.append(u"testes/casos.json")

    # o padrao em portugues do esqueleto, e o tema com a logo do template: os dois so entram se ainda
    # nao existirem, porque e aqui que a mao humana corrige uma palavra ou troca a paleta
    if _copiar(os.path.join(ESQUELETO, u"textos.json"), os.path.join(app, u"textos.json"), False):
        postos.append(u"textos.json")
    else:
        guardados.append(u"textos.json")

    caminho_tema = os.path.join(app, u"tema.json")
    if os.path.exists(caminho_tema):
        guardados.append(u"tema.json")
    else:
        tema = {}
        if os.path.isfile(os.path.join(pasta_template, u"logo.webp")):
            tema[u"logo"] = u"logo.webp"
        with io.open(caminho_tema, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(tema, ensure_ascii=False, indent=1) + u"\n")
        postos.append(u"tema.json")

    relato = u"app montado em Upsell/app/ (%s, template %s): %d arquivos" % (
        d.get(u"nome") or u"sem nome", template, len(postos))
    if not os.path.isfile(caminho_casos):
        relato += u"\nATENÇÃO: não achei o Upsell/casos.json, então o provar-app não tem o que rodar"
    if guardados:
        relato += u"\nmantidos como estavam: " + u", ".join(guardados)
    return True, relato


def provar(pasta):
    u"""(ok, saída do node). Roda os casos da oferta contra o motor dela."""
    _, app = _caminhos(pasta)
    testes = os.path.join(app, u"testes.js")
    if not os.path.isfile(testes):
        return False, u"não achei o Upsell/app/testes.js: rode o montar-app antes"
    if not os.path.isfile(os.path.join(app, u"testes", u"casos.json")):
        return False, (u"não achei o Upsell/app/testes/casos.json: os casos da oferta saem do "
                       u"passo motor-json, dos Casos 1 a 3 do Upsell/motor.md")
    r = subprocess.run([u"node", testes, app], capture_output=True, text=True)
    saida = (r.stdout or u"") + (r.stderr or u"")
    return r.returncode == 0, saida.strip()


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in (u"montar", u"provar"):
        print(u"uso: app_upsell.py montar|provar <pasta da oferta>")
        sys.exit(2)
    _ok, _relato = (montar if sys.argv[1] == u"montar" else provar)(sys.argv[2])
    print(_relato)
    sys.exit(0 if _ok else 1)
