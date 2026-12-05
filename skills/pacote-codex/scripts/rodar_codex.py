# -*- coding: utf-8 -*-
"""Roda um pacote pronto direto no Codex, sem sair do Claude Code.

Usa a CLI do Codex (codex.exe do app no Windows, `codex` do npm no servidor; login ChatGPT) em modo não
interativo (`codex exec`): a pasta do pacote vira o workspace, o PROMPT-CODEX.txt vira o prompt, e o próprio
Codex usa a ferramenta image_gen para gerar cada peça em saida/. Log de eventos em saida/_codex.log, última
mensagem do agente em saida/_ultima_mensagem.txt. Como o PROMPT-CODEX é retomável, rodar de novo gera só o que falta.

Uso:
    python rodar_codex.py "<pasta do pacote>"                    gera o que falta, SEM conferir peça a peça (rápido)
    python rodar_codex.py "<pasta>" --so B4-02 B5-01             só as peças cujo .txt começa com esses prefixos
    python rodar_codex.py "<pasta>" --conferir                   conferência em lote das peças já geradas + regera as reprovadas
    python rodar_codex.py "<pasta>" --com-conferencia            modo antigo: confere cada peça logo depois de gerar
    python rodar_codex.py "<pasta>" --modelo gpt-5.5 --raciocinio xhigh

Padrões (variáveis de ambiente): CODEX_MODELO=gpt-5.5, CODEX_RACIOCINIO=xhigh.
O padrão NÃO é o `gpt-5.6-sol` do `config.toml` do app: a CLI alpha 0.130 não aceita esse modelo
nem o `service_tier="priority"`, e está escrito no SKILL.md desta skill. Rodar sem bandeira tem
de dar o modelo que a CLI aceita -- quem quiser outro passa `--modelo` ou `CODEX_MODELO`.
Medido em 17/09/2026: ~1 min 20 s por imagem em qualquer modelo/raciocínio; conferir peça a peça dobrava o tempo.
"""
import io, os, shutil, subprocess, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CODEX = os.path.join(os.environ.get("LOCALAPPDATA", ""), "OpenAI", "Codex", "bin", "codex.exe")
if not os.path.exists(CODEX):
    CODEX = shutil.which("codex") or CODEX   # Linux/servidor: a CLI do Codex (npm i -g @openai/codex) no PATH
MODELO = os.environ.get("CODEX_MODELO", "gpt-5.5")
RACIOCINIO = os.environ.get("CODEX_RACIOCINIO", "xhigh")

MODO_TOOL = (u"\n\nMODO DE EXECUÇÃO NESTA SESSÃO (prevalece sobre qualquer menção a API acima): NÃO existe OPENAI_API_KEY nesta "
             u"máquina e não é para procurar nem pedir uma. Gere cada peça com a ferramenta de geração de imagem desta "
             u"sessão (image_gen), uma chamada por peça, passando o prompt INTEGRAL do arquivo (tudo depois da linha de "
             u"sinais de igual), copiado LITERALMENTE: leia o .txt inteiro (Get-Content -Raw) e cole esse texto completo no campo "
             u"prompt do image_gen, sem resumir, sem reescrever, sem encurtar, sem traduzir, sem tirar nenhum bloco. O prompt tem "
             u"de 4 a 9 mil caracteres e é assim mesmo. Gerar a partir do nome do arquivo, do título ou de um resumo seu é FALHA "
             u"GRAVE: a página sai com conteúdo inventado e é descartada na conferência. COMO ANEXAR AS IMAGENS DO CABEÇALHO: a ferramenta image_gen usa as imagens que já estão "
             u"no contexto da conversa; então, antes de chamar image_gen para uma peça, abra cada imagem listada em ANEXE "
             u"(anexos/... ou saida/...) com a ferramenta view_image, na ordem do cabeçalho, e só depois chame image_gen "
             u"pedindo o tamanho do cabeçalho no próprio prompt. O PNG gerado fica em $CODEX_HOME/generated_images/<id da SUA thread>/ (uma subpasta por sessão). ATENÇÃO: OUTRAS SESSÕES do Codex geram imagens AO MESMO TEMPO nesta máquina, em outras subpastas: o 'PNG mais recente' de generated_images NÃO é necessariamente o seu. Antes da PRIMEIRA chamada de image_gen, liste as subpastas de generated_images; depois dela, a subpasta NOVA (que não existia) é a sua: anote o nome e use SÓ ELA em todas as peças desta sessão (se a ferramenta devolver o caminho do arquivo, use esse caminho). Copie "
             u"o arquivo mais recente DA SUA SUBPASTA para o caminho exato da linha SALVE COMO (redimensione ao tamanho do cabeçalho se "
             u"a ferramenta devolver outro) e confira que a imagem copiada é a peça que você acabou de pedir (tema e título batem com o prompt); se não bater, você copiou de outra sessão: apague e procure na sua subpasta. Isso é o fluxo normal da skill imagegen desta instalação e já funcionou "
             u"centenas de vezes: não conclua que a ferramenta 'não aceita anexos'. Não escreva scripts que chamem a API de imagens; use a ferramenta diretamente, peça por peça, e "
             u"siga a ordem das etapas até o fim antes de escrever o relatório. PROIBIDO produzir qualquer imagem por outro "
             u"meio: nenhum script que desenhe, renderize ou monte páginas (PIL/Pillow, ImageDraw, HTML, SVG, matplotlib, "
             u"reportlab, canvas ou similar). Um PNG que não tenha saído da ferramenta de geração de imagem é FALHA: apague-o "
             u"e gere pela ferramenta. Se a ferramenta não estiver disponível, pare e diga isso no relatório final em vez de "
             u"fabricar as imagens. Ignore qualquer menção a 'API', '429', 'concorrência' ou 'chamadas simultâneas' acima: "
             u"aqui é uma peça de cada vez, pela ferramenta. A ferramenta image_gen aceita o texto no campo prompt: colar o prompt INTEIRO do arquivo (5 a 7 mil caracteres) nesse campo, uma vez por peça, é exatamente o fluxo esperado e não é atalho nem violação de regra; não pare por causa disso. NÃO PARE antes de gerar TODAS as peças que faltam: um relatório com peças faltando sem erro da ferramenta é falha da sessão.\n")
MODO_SEM_CONFERENCIA = (u"\nNESTA SESSÃO NÃO HÁ CONFERÊNCIA COM VISÃO (prevalece sobre o pedido acima): não abra nem analise a imagem "
                        u"gerada, não compare com o prompt, não regenere. Para cada peça: se o arquivo de SALVE COMO já existe, pule; "
                        u"senão gere UMA vez, salve, confira só que o arquivo existe e tem o tamanho do cabeçalho, e vá para a "
                        u"próxima. A conferência será feita depois, em outra sessão. Não precisa ler skills nem documentação antes de "
                        u"começar (o fluxo view_image -> image_gen -> copiar de generated_images já está descrito acima): vá direto para a primeira peça. No fim, escreva saida/_relatorio.txt só com a lista do que gerou e "
                        u"do que pulou.\n")


def _cmd(base, saida, modelo, raciocinio):
    return [CODEX, "exec", "-m", modelo, "-c", 'model_reasoning_effort="%s"' % raciocinio, "-c", 'service_tier="fast"',
            "--dangerously-bypass-approvals-and-sandbox", "--skip-git-repo-check", "--json", "-C", base,
            "-o", os.path.join(saida, "_ultima_mensagem.txt"), "-"]


def _exec(base, prompt, rotulo, modelo, raciocinio):
    saida = os.path.join(base, "saida"); os.makedirs(saida, exist_ok=True)
    log = io.open(os.path.join(saida, "_codex.log"), "a", encoding="utf-8")
    log.write(u"\n===== %s  %s  modelo=%s  raciocinio=%s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), rotulo, modelo, raciocinio)); log.flush()
    t0 = time.time()
    p = subprocess.run(_cmd(base, saida, modelo, raciocinio), input=prompt.encode("utf-8"), stdout=log, stderr=subprocess.STDOUT, cwd=base)
    log.close()
    print(u"codex exec (%s) terminou com código %d em %.0f min" % (rotulo, p.returncode, (time.time() - t0) / 60))
    um = os.path.join(saida, "_ultima_mensagem.txt")
    if os.path.exists(um): print(io.open(um, encoding="utf-8", errors="replace").read()[:3000])
    return p.returncode


def _prompts(base, so=None):
    pr = os.path.join(base, "prompts")
    if not os.path.isdir(pr): return []
    return [f for f in sorted(os.listdir(pr)) if f.endswith(".txt") and (not so or any(f.startswith(p) for p in so))]


def _alvo(base, f):
    for l in io.open(os.path.join(base, "prompts", f), encoding="utf-8", errors="replace"):
        if l.strip().upper().startswith("SALVE COMO"): return l.split(":", 1)[1].strip()
        if l.startswith("===="): break
    return None


def gerar(base, so=None, modelo=MODELO, raciocinio=RACIOCINIO, com_conferencia=False):
    base = os.path.abspath(base)
    prompt = io.open(os.path.join(base, "PROMPT-CODEX.txt"), encoding="utf-8").read()
    if so:
        arqs = _prompts(base, so)
        prompt += (u"\n\nNESTA EXECUÇÃO gere APENAS estas peças, nesta ordem, e ignore todas as outras etapas: "
                   + u", ".join(u"prompts/" + a for a in arqs) + u". O relatório final cobre só essas peças.\n")
    prompt += MODO_TOOL
    if not com_conferencia: prompt += MODO_SEM_CONFERENCIA
    return _exec(base, prompt, "geracao so=%s conf=%s" % (so, com_conferencia), modelo, raciocinio)


def conferir(base, modelo=MODELO, raciocinio=RACIOCINIO):
    """Conferência em lote: o Codex vê as imagens geradas em grupos, lista as reprovadas, e só essas são regeradas uma vez."""
    base = os.path.abspath(base); saida = os.path.join(base, "saida")
    pares = [(f, _alvo(base, f)) for f in _prompts(base)]
    pares = [(f, a) for f, a in pares if a and os.path.exists(os.path.join(base, a))]
    if not pares: print(u"nada gerado para conferir"); return 0
    rep = os.path.join(saida, "_reprovadas.txt")
    if os.path.exists(rep): os.remove(rep)
    lista = u"\n".join(u"prompts/%s -> %s" % (f, a) for f, a in pares)
    prompt = (u"CONFERÊNCIA EM LOTE das peças já geradas deste pacote. Não gere nada nesta sessão. Para cada par abaixo, abra a "
              u"imagem gerada e leia o .txt do prompt INTEIRO antes de julgar. SÓ REPROVE POR ERRO CONCRETO, de um destes tipos: "
              u"(1) palavra escrita errada, trocada ou em outro idioma no texto desenhado (título, rótulos, itens, fecho, rodapé): "
              u"cite a palavra errada e a certa; (2) número diferente do que o prompt escreve; (3) texto ilegível, cortado ou "
              u"sobreposto; (4) fundo diferente do pedido no cabeçalho; (5) peça anexada que deveria aparecer e não aparece, ou "
              u"aparece redesenhada; (6) bloco inteiro que o prompt pede e não existe na imagem. NÃO É MOTIVO DE REPROVAÇÃO: "
              u"qualquer elemento que o prompt pede ou não proíbe expressamente (numeração de itens, ícones, círculos, cores, "
              u"ordem dos cartões), diferença de arranjo, de tamanho ou de estilo, ilustração diferente da que você imaginou. "
              u"Antes de escrever 'ausente do prompt' ou 'proibido pelo prompt', procure o termo no .txt: se ele estiver lá, a peça "
              u"está aprovada. Na dúvida, aprove. Veja as imagens em grupos de 4 por vez para ir mais rápido. Escreva "
              u"saida/_reprovadas.txt com UMA linha por peça reprovada no formato 'caminho da imagem | motivo curto e concreto' (só as "
              u"reprovadas; se todas passaram, crie o arquivo vazio) e saida/_conferencia.txt com o resumo (quantas vistas, quantas "
              u"aprovadas, quantas reprovadas). Não me pergunte nada.\n\nPARES:\n" + lista + u"\n")
    rc = _exec(base, prompt, "conferencia", modelo, raciocinio)
    reprovadas = []
    if os.path.exists(rep):
        for l in io.open(rep, encoding="utf-8", errors="replace"):
            c = l.split("|")[0].strip()
            if c and os.path.exists(os.path.join(base, c)): reprovadas.append(c)
    print(u"conferência: %d vistas, %d reprovadas" % (len(pares), len(reprovadas)))
    if not reprovadas: return rc
    limite = float(os.environ.get("CODEX_LIMITE_REPROVA", "0.4"))
    if len(pares) >= 5 and len(reprovadas) > limite * len(pares):
        # reprovação em massa é quase sempre a conferência aplicando uma regra que o prompt não tem (ex.: 61 de 82 por
        # "numeração ausente do prompt" quando o prompt pedia lista numerada). Não gasta Codex regerando: deixa registrado
        # e o operador decide no painel (as peças ficam onde estão, nada é movido para _reprovadas).
        aviso = (u"CONFERÊNCIA SUSPEITA: %d de %d reprovadas (acima de %d%%). Nada foi regerado; as peças ficaram como estavam. "
                 u"Veja saida/_reprovadas.txt e regere à mão só as que tiverem erro real." % (len(reprovadas), len(pares), int(limite * 100)))
        print(aviso)
        with io.open(os.path.join(saida, "_conferencia.txt"), "a", encoding="utf-8") as f: f.write(u"\n" + aviso + u"\n")
        return rc
    guarda = os.path.join(saida, "_reprovadas"); os.makedirs(guarda, exist_ok=True)
    for c in reprovadas:
        shutil.move(os.path.join(base, c), os.path.join(guarda, os.path.basename(c)))
    prefixos = [f[:-4] for f, a in pares if a in reprovadas]   # nome inteiro do .txt como prefixo
    return gerar(base, so=prefixos, modelo=modelo, raciocinio=raciocinio)


if __name__ == "__main__":
    args = sys.argv[1:]
    modelo, raciocinio, so = MODELO, RACIOCINIO, None
    if "--modelo" in args: i = args.index("--modelo"); modelo = args[i + 1]; del args[i:i + 2]
    if "--raciocinio" in args: i = args.index("--raciocinio"); raciocinio = args[i + 1]; del args[i:i + 2]
    modo_conf = "--conferir" in args; com_conf = "--com-conferencia" in args
    args = [a for a in args if a not in ("--conferir", "--com-conferencia")]
    if "--so" in args: i = args.index("--so"); so = args[i + 1:]; args = args[:i]
    if modo_conf: sys.exit(conferir(args[0], modelo, raciocinio))
    sys.exit(gerar(args[0], so, modelo, raciocinio, com_conf))
