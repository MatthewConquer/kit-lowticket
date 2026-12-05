# -*- coding: utf-8 -*-
"""construir-idioma: um fluxo de construção só, parametrizado pela tabela de idiomas.

A trava é tests/dados/construir-latam-ref.json (o construir-latam.json congelado): preenchido com as
variáveis do espanhol, o fluxo novo tem que dar o fluxo de hoje letra por letra, preâmbulo e todos os
prompts. Os dois lados passam pelo `preencher` porque o preâmbulo já trazia {preco_basico},
{preco_completo} e {moeda} do ticket, e essas três chaves também vivem na tabela de idiomas: sem
preencher o lado de referência, a comparação seria texto pronto contra molde, nunca texto contra
texto. Fora essas três, o lado de referência não tem nenhuma outra chave da tabela, então a igualdade
continua provando que nada mudou para o espanhol.
"""
import io, json, os, tempfile, unittest
os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import agente
from construcao import idiomas as I


def ler(*partes):
    with io.open(os.path.join(RAIZ, *partes), encoding="utf-8") as f: return json.load(f)


def bruto(*partes):
    with io.open(os.path.join(RAIZ, *partes), encoding="utf-8") as f: return f.read()


def contexto(codigo):
    return {"entrada": dict(I.variaveis(codigo), codigo=codigo)}


# As únicas frases em que o espanhol mudou de redação desde o fluxo congelado. Cada par é (como era,
# como ficou), uma linha por frase. A maioria não muda o que o passo manda fazer: são listas de
# proibição reordenadas e um adjetivo que não tem forma neutra. As de `criativos` e `bumps` mudam, e
# de propósito: o briefing passou a ser modelado do anúncio dele de verdade (texto inteiro e imagem do
# criativo, em 00-origem/anuncios.json e 00-origem/anuncios/) e os order bumps passaram a ser mapeados
# do checkout dele em vez de inventados pela skill, mais os 3 nossos com força de oferta principal
# nova (regra do operador, 28/09/2026). Tudo o mais continua preso letra por letra. Para
# aceitar uma divergência nova, ela entra aqui e é revisada como código.
# Passos que o fluxo ganhou depois do congelado. Os demais continuam idênticos, casados por nome.
PASSOS_NOVOS = ("vocabulario", "bumps-checkout")

# O que SAIU de propósito. A trava perdoa o passo novo (PASSOS_NOVOS, acima) e precisava do
# oposto: sem isto, uma remoção deliberada fica indistinguível da remoção por acidente, que é o
# que a trava existe para pegar. `criativos` escrevia docs/09-criativos.md modelando a copy no
# vídeo do concorrente; a copy de criativo passou para a aba Criativos do painel, depois dos
# takes e do modo escolhido (decisão do operador, 07/10/2026). `criativos-fala`, que baixava e
# transcrevia os vídeos dele para alimentar esse passo, saiu junto e nem aparece aqui: ele
# nasceu depois do congelado, então estava em PASSOS_NOVOS e bastou sair de lá.
PASSOS_REMOVIDOS = ("criativos",)

# Campos fora do prompt que mudaram de propósito, um por passo. O aviso é o que o operador lê na linha
# do tempo do painel: o passo deixou de criar bumps e passou a mapear os do concorrente, então a frase
# antiga virou mentira. Tudo o que não estiver declarado aqui continua preso ao congelado.
CAMPOS_MUDADOS = {
    # 35 chamadas morreram em exatamente 41 turnos, todas em passo com teto 40, e estes três são os que
    # mais repetem. O mesmo `entrega` que estourou em 41 terminou em 27 na repetição: é variação normal
    # do trabalho, não tarefa impossível, e o teto estava colado na média. 80 é o número do
    # pacote-mockups, que faz trabalho da mesma ordem e quase nunca estoura.
    "montar-pagina": {"max_turnos": (40, 80)},
    "pacote-depoimentos": {"max_turnos": (40, 80)},
    "entrega": {"max_turnos": (40, 80)},
    # saida_nova: um 05-bumps.md antigo (ou herdado) não passa como feito; conferir: o bumps.py compara o documento
    # com o _bumps.json (o fato extraído por código do checkout dele) e reprova a contagem que não bate
    # e o aviso diz que o passo também cria os 3 nossos (regra do operador, 28/09/2026); o básico e a moeda do ticket
    # entram na conferência para ela cobrar o teto de cada bump (abaixo da metade do plano básico)
    "bumps": {"aviso": (u"criando os 3 order bumps", u"modelando os order bumps do concorrente e criando os 3 nossos"),
              "saida_nova": (None, ["docs/05-bumps.md"]),
              "conferir": (None, ["python3", "{raiz}/construcao/bumps.py", "--conferir", "{oferta_dir}",
                                  "--basico", "{preco_basico}", "--moeda", "{moeda}",
                                  "--idioma", "{lang}"])},
    "criativos": {"aviso": (u"escrevendo os briefings de criativos (modelados dos anúncios do concorrente)",
                            u"modelando a copy dos criativos em vídeo do concorrente")},
}

DIVERGENCIAS = {
    "__preambulo__": [(u"sem vosotros, sem termo de Espanha", u"sem vosotros, termo de Espanha"),
                      (u"não use internet, WebFetch nem WebSearch (o que precisa está na pasta e nas skills)",
                       u"não use internet, WebFetch nem WebSearch, FORA no passo de vocabulário, que manda usar e diz como "
                       u"(termo que a pesquisa não fechar vira dúvida para o operador, nunca chute)")],
    "copy-pagina": [(u"cidades brasileiras, 'vosotros', termo de Espanha, travessão",
                     u"cidades brasileiras, travessão, vosotros, termo de Espanha")],
    "pagina-html": [(u"travessão, vosotros, palavra em português, termo de Espanha, lei brasileira",
                     u"travessão, palavra em português, lei brasileira, vosotros, termo de Espanha")],
    "entrega": [(u"criativos por conta dele quando o concorrente não tinha anúncio",
                 u"os criativos, que são escritos e produzidos na aba Criativos do painel")],
    "bumps": [(u"Use a skill gerador-orderbumps-mvt com docs/01-concepcao.md, docs/02-oferta.md e docs/04-bonus.md.",
               u"ORDER BUMPS DESTA OFERTA: os do concorrente, modelados um a um, MAIS exatamente 3 nossos. O "
               u"docs/05-bumps.md é a lista de candidatos; quem escolhe quais vão para o checkout é o operador, no "
               u"painel, e o material sai só dos escolhidos."
               u" Não use a skill gerador-orderbumps-mvt, nem para tirar ideia: a regra dela (bump como ferramenta de apoio, checklist, planilha ou roteiro, de 5 a 8 ideias numa faixa fixa de preço) não vale aqui; a regra é a deste passo."),
              (u"Gere as ideias, valide contra os 9 fundamentos e o não-conflito com principal e bônus, entregue a "
               u"Matriz de Recomendação e escolha os 3 bumps do checkout (faixa US$ 4.90 a US$ 9.90, em espanhol, copy "
               u"do checkout em espanhol), cada um com nome, preço, copy do checkout e especificação do entregável "
               u"(páginas ou planilha).",
               u"(1) OS DO CONCORRENTE SÃO O FATO, NÃO INVENTE NENHUM."
               u" O que docs/02-oferta.md e docs/03-validacao.md dizem sobre order bump (que ele não tem bump, ou uma lista de bumps sugeridos) foi escrito antes de o checkout dele ser lido e não vale: sobre os bumps dele, o fato é só o _bumps.json."
               u" Quantos bumps ele tem, os nomes originais, os "
               u"preços, a capa e de qual checkout cada um saiu estão em 00-origem/checkout/_bumps.json, que o passo "
               u"anterior extraiu por código dos checkouts dele (ou do que o operador informou deles): a contagem e os "
               u"nomes de lá são a verdade, e bump dele "
               u"que não esteja em \"bumps\" desse arquivo não entra. Os HTML da mesma pasta 00-origem/checkout/ servem só "
               u"para ler a copy dele com mais contexto (o _lista.txt diz qual arquivo saiu de qual link, e qual link não "
               u"veio, com o motivo). Escreva um bump por item de \"bumps\", na mesma ordem, nem mais nem menos: o bump que "
               u"aparece no básico e no completo já vem numa entrada só, e o que está em \"inativos\" e em \"fora\" (combo "
               u"leve todos, upsell, produto sugerido) não é bump. Os itens com \"confianca\": \"extrator\" valem como estão; "
               u"a única exceção é o item com \"confianca\": \"heuristica\", que saiu de uma busca genérica numa plataforma "
               u"que o código ainda não conhece: confira no HTML e deixe de fora o que estiver desligado lá."
               # 29/09/2026: a Kirvano bloqueia a leitura por código, e o operador informa os bumps dele do checkout
               u" Os itens com \"confianca\": \"operador\" também valem como estão: foram informados pelo operador, que "
               u"viu o checkout dele no navegador porque a plataforma bloqueia a leitura por código (a copy da caixa dele "
               u"está em \"descricao\" e a chamada da caixa de seleção em \"chamada\"), e o estado \"sem_bump\" com o "
               u"motivo 'conferido pelo operador no checkout' é fato do mesmo jeito. Cada bump "
               u"dele é o MESMO bump, traduzido para espanhol: nome, copy do checkout e especificação do entregável "
               u"(páginas ou planilha) em espanhol, preço em USD com decimal por ponto, e o valor é o equivalente de "
               u"POSICIONAMENTO do que ele cobra no _bumps.json, não a conversão pelo câmbio, o que fica escrito no "
               u"arquivo; se esse equivalente não ficar abaixo da metade do plano básico, baixe para um valor ABAIXO da metade do plano básico (a metade exata já reprova) "
               u"e escreva no bump que o preço saiu do teto. Estado \"sem_bump\": ele não tem order bump, e a parte dele no "
               u"arquivo é uma frase dizendo isso, com o \"motivo\". Estado \"inacessivel\", \"sem_checkout\", \"sem_pagina\", "
               u"\"sem_extrator\" ou \"erro_extrator\", ou sem o _bumps.json: o checkout dele NÃO FOI CONFERIDO, e a parte "
               u"dele no arquivo é a frase 'Concorrente: não conferido' com o \"motivo\", sem bump nenhum dele; não tire "
               u"bump dele do HTML nem da página de vendas."
               u" O estado \"parcial\" com a lista \"bumps\" vazia é o mesmo caso, 'Concorrente: não conferido': a leitura por código não achou bump dele, e isso não prova que ele não tem."
               u" (2) OS 3 NOSSOS ENTRAM SEMPRE, tenha ele bump ou não: "
               u"exatamente 3, e cada um com força de OFERTA PRINCIPAL NOVA, um produto irmão do nosso entregável "
               u"principal, com o MESMO mecanismo e o MESMO formato dele, levado para um aparelho, um público ou um "
               u"sub-nicho vizinho, bom o bastante para ser vendido sozinho (exemplo do operador: o principal é a "
               u"cartilha de poda de macieira, e o bump nosso é a cartilha de poda de videira). Não serve complemento "
               u"genérico: checklist, planilha acessória, brinde, bônus de conveniência ou resumo do principal. Os 3 são "
               u"diferentes entre si, dos bumps dele e dos 6 bônus de docs/04-bonus.md; nome, copy do checkout e "
               u"especificação em espanhol, e o preço de cada um, em USD com decimal por ponto, fica abaixo da metade do "
               u"plano básico (o teto do preâmbulo). FORMATO, que é o que o painel lê e o que a conferência confere: a "
               u"seção '## Bumps do concorrente' (os dele, ou a frase de sem bump ou de não conferido) e depois a seção "
               u"'## Bumps nossos' (os 3). Cada bump das duas seções, numerado de 1 em diante sem repetir número: o "
               u"cabeçalho '### ORDER BUMP N: \"Nome do bump\"'; na linha seguinte '**Preço: <valor>**'; na outra a origem, "
               u"'**Origem do bump: concorrente (<chave>)**' com a \"chave\" do item no _bumps.json, ou '**Origem do bump: "
               u"nosso**'; e então a descrição, a objeção que ele resolve e a especificação do entregável; no dele, "
               u"também o nome e o preço originais e a capa dele quando houver; no nosso, para qual aparelho, público ou "
               u"sub-nicho ele leva o nosso mecanismo e por que venderia sozinho. Nenhum outro cabeçalho do arquivo pode "
               u"ter BUMP seguido de número: nada de lista de ideias, ficha final ou especificação 'Bump N' à parte. Se "
               u"docs/05-bumps-conferencia.txt existir e disser REPROVADO, é a conferência da tentativa anterior: corrija "
               u"cada item listado nele. Nenhum número inventado: a quantidade e o preço dos bumps dele saem do checkout "
               u"dele, e todo dado do entregável dos nossos segue a regra do preâmbulo.")],
    # o passo que monta a Tabela da Oferta inventava "Order bumps sugeridos" (a skill estruturador-oferta-mvt
    # pede 1 ou 2) antes de o checkout dele ser lido; os bumps agora são só os do passo bumps
    "tabela-oferta": [(u"Termine com a Visão Consolidada e os Alertas Operacionais.",
                       u"Termine com a Visão Consolidada e os Alertas Operacionais. Não sugira order bump nem diga se o "
                       u"concorrente tem bump: onde a skill pede Sugestão ou Oportunidade de Order Bump, escreva apenas "
                       u"'modelados do checkout dele no passo bumps (docs/05-bumps.md)'.")],
    "pacote-mockups": [(u"Objetos de cena (relógio, régua, embalagem) não podem ter números legíveis.",
                         u"Objetos de cena (relógio, régua, embalagem) não podem ter números legíveis."
                         u" A FOLHA DEMONSTRATIVA MOSTRA O CONTEÚDO: todo bloco, campo, linha de tabela, item de lista e "
                         u"legenda de qualquer folha, ficha, card, página ou tela que apareça dentro da peça sai com o TEXTO "
                         u"REAL escrito e legível. Nunca desenhe no lugar do texto barra cinza, tarja, linha ondulada, "
                         u"risquinho, retângulo chapado, lorem ipsum, bloco vazio ou campo em branco, e nunca escreva no "
                         u"prompt que um elemento 'sai sem texto' quando não couber: se não cabe legível, aumente a folha na "
                         u"composição, mostre menos folhas ou mostre menos itens por bloco, com os que ficam escritos por "
                         u"extenso. Um rótulo de ícone pode ficar sem texto; conteúdo de folha, nunca."
                         u" CAMPO DE PREENCHIMENTO PODE FICAR VAZIO, RÓTULO NÃO: numa ficha ou formulário, a célula que o "
                         u"comprador preenche à mão sai vazia, mas o rótulo dela, o cabeçalho da coluna, o título do bloco e "
                         u"todo texto impresso saem escritos e legíveis. Nunca descreva rótulo nem corpo de folha como 'traços "
                         u"de texto sem palavra formada', 'texto ilegível', 'escrita sugerida', 'apenas insinuado' ou 'sem "
                         u"palavra formada': isso é a forma natural de descrever papel em cena e apaga justamente a folha que é "
                         u"a mercadoria. Saem sem texto só o objeto 3D de cena (frasco, régua, embalagem, tela apagada), o "
                         u"ornamento vazio (retângulo de lombada, balão de fala, ícone de PDF, aba) e a anotação manuscrita."
                         u" No completo, a caixa principal e a HEROÍNA: entra com a PROPORÇÃO ORIGINAL da imagem anexada, sem "
                         u"esticar nem alargar, ocupando de 45% a 55% da altura do quadro, e nenhum bonus passa de 60% da altura "
                         u"dela nem fica à frente dela; se nao couber, encolhe o bonus, nunca a principal."),
                        (u"em MODO LATAM o valor 'concorrente' é PROIBIDO: se aparecer, use a primeira "
                         u"família do arsenal que não venha deste concorrente e registre no LEIA-ME; nunca faça a ingestão",
                         u"em MODO LATAM o valor 'concorrente' só chega aqui quando o operador confirmou no painel, "
                         u"peça por peça, e aí vale igual ao português: FASE A da skill (ingestão). Registre no LEIA-ME "
                         u"quais peças vieram dele, porque a oferta LATAM é a dele em outro idioma e a embalagem é o "
                         u"que o comprador vê primeiro. Quem não veio com 'concorrente' segue a família escolhida do "
                         u"arsenal. A ingestão é"),
                        # D5: a construção não faz capa de order bump (sai no produzir-bumps, só dos escolhidos)
                        (u"), e as 3 CAPAS 1:1 dos order bumps de docs/05-bumps.md (imagem mesmo, sem mockup book, cada uma "
                         u"com uma cor de fundo diferente, molde MATERIAL COMPLEMENTAR).",
                         u"). NENHUMA CAPA DE ORDER BUMP NESTE PACOTE: docs/05-bumps.md é a lista de candidatos (os do "
                         u"concorrente mais os 3 nossos), e a capa de cada bump sai no fluxo produzir-bumps, só dos que o "
                         u"operador marcar no painel."),
                        (u"Ordem no PROMPT-CODEX: principal, bônus 1 a 6, completo, capas dos bumps.",
                         u"Ordem no PROMPT-CODEX: principal, bônus 1 a 6, completo.")],
    "montar-pagina": [(u"(3) Capas dos bumps: otimize para menos de 1 MB em Mockups/otimizadas/ (jpg ou webp). (4) Confira:",
                       u"(3) Confira:")],
    "pacote-depoimentos": [(u"testimonio correspondentes", u"depoimento correspondentes"),
                           (u"3 fotos de TESTIMONIO em 4:5", u"3 fotos de depoimento em 4:5"),
                           (u"(bloco de testimonios logo depois dos planos)", u"(bloco de depoimentos logo depois dos planos)"),
                           (u"título do bloco na voz da copy (ex.: 'LO QUE DICEN LOS TÉCNICOS QUE YA LO USAN', adaptado à persona)",
                            u"título do bloco na voz da copy, em espanhol, adaptado à persona (o que diz quem já usa o material)"),
                           (u'"nome": "Nombre Apellido", "relacao": "ocupación, ciudad, país", "fala": "2 a 3 frases, sin comillas"',
                            u'"nome": "nome e sobrenome do país", "relacao": "ocupação, cidade, país", "fala": "2 a 3 frases, sem aspas"')],
}


# 29/09/2026 (regra do operador de 28/09): todo bump sai com a COPY DO CHECKOUT, no molde da caixa do checkout
# dele (chamada, nome, preço, abertura, dois parágrafos, fechamento), no idioma da oferta
COPY_DO_CHECKOUT_ANTES = (u"e então a descrição, a objeção que ele resolve e a especificação do entregável;")
COPY_DO_CHECKOUT = (u"então a COPY DO CHECKOUT, que é o que o comprador lê na caixa do bump e espelha a caixa do checkout "
                    u"dele: a linha '**Copy do checkout:**' e, embaixo, uma linha por campo, nesta ordem e com estes "
                    u"rótulos: '- Chamada: ' (o texto da caixa de seleção, curto e em maiúsculas, no estilo 'QUERO +40 DE "
                    u"ENXERTIA'), '- Nome: ' (o nome do bump, igual ao do cabeçalho), '- Preço: ' (o mesmo da linha de preço),"
                    u" '- Abertura: ' (a linha que puxa a oferta, no estilo 'Aproveite e leve também:'), '- Parágrafo 1: '"
                    u" (curto: o que ele é e o que cobre), '- Parágrafo 2: ' (curto: a dor que ele tira) e '- Fechamento: "
                    u"' (no estilo 'Adicione por apenas <preço>.', com o preço do bump); o rótulo fica em português e o "
                    u"texto de cada campo sai em {idioma_nome}, sem travessão (os exemplos entre aspas são o molde em "
                    u"português: em outro idioma, escreva o equivalente natural, nunca a frase em português); no bump "
                    u"dele, a chamada e os parágrafos espelham a caixa dele (a \"chamada\" e a \"descricao\" do item no "
                    u"_bumps.json quando houver, senão o HTML do checkout dele), escritos para o nosso produto; e então a "
                    u"descrição, a objeção que ele resolve e a especificação do entregável (os campos internos, que "
                    u"continuam);")
DIVERGENCIAS["bumps"] = [(a, b.replace(COPY_DO_CHECKOUT_ANTES, COPY_DO_CHECKOUT.replace(u"{idioma_nome}", u"espanhol")))
                          for a, b in DIVERGENCIAS["bumps"]]
assert sum(COPY_DO_CHECKOUT_ANTES in b for _, b in DIVERGENCIAS["bumps"]) == 0
# a versão em pt-BR dos bumps para o operador (29/09/2026): o passo bumps de uma oferta que não é em português grava também
# docs/05-bumps-ptbr.json; o texto vem de construcao/bumps.instrucao_ptbr pelo contexto do agente ({bumps_ptbr})
DIVERGENCIAS["bumps"].append((u"Grave docs/05-bumps.md.", u"Grave docs/05-bumps.md. {bumps_ptbr}"))
# As duas regras de página de 01/10/2026: a seção do que o comprador recebe termina nos bullets e no
# CTA (sem fecho e sem preço depois), e a seção de bônus não fecha com a soma do valor deles. O
# conformar_pagina.py apaga as duas se escaparem; o prompt existe para não escrever.
REGRA_DA_PAGINA = (
    u" DUAS COISAS QUE NÃO ENTRAM NA COPY E UMA QUE TEM QUE ENTRAR (regra do operador, 01/10/2026; o"
    u" conformar_pagina.py apaga as duas primeiras se escaparem, mas o certo é não escrever). PRIMEIRA: a seção do"
    u" que o comprador recebe não fala de dinheiro em lugar nenhum, e termina nos bullets e no CTA. Nada de"
    u" parágrafo de fecho depois deles, e nenhum preço DENTRO do card: nem em bullet ('Cada mapa visual vale"
    u" <valor>', 'Valor isolado deste material: <valor>'), nem em rótulo ('Valor do produto principal', 'Valor do"
    u" pacote: <valor>'), nem em comparação antes do botão ('uma peça repintada custa de <valor> a <valor>; o mapa"
    u" completo custa <preço>'). Preço só nos cards dos planos. SEGUNDA: a seção de bônus não fecha com a conta do"
    u" valor deles. Nada de 'os seis bônus somam <valor> e entram de graça no Plano Completo', nem de 'VALOR TOTAL"
    u" DOS BÔNUS', nem da mesma soma escrita em outro idioma. O valor de cada bônus no card dele continua, e a"
    u" etiqueta que diz quantos bônus são continua: o que sai é a conta de todos. TERCEIRA, e esta acrescenta: a"
    u" caixa do ✓ embaixo dos dois planos (o bullet de economia) SEMPRE existe e SEMPRE abre com uma comparação de"
    u" custo escrita no mundo da persona, o que um erro, um retrabalho ou o caminho caro cobra dela, contra o preço"
    u" do plano completo. É a frase mais criativa da página, e nasce do que dá errado no trabalho dela, não de"
    u" conta. Veja o que as nossas páginas já fazem: 'UMA PEÇA ERRADA SAI MUITO MAIS CARO QUE O PLANO COMPLETO',"
    u" 'Uma única manhã sem ter o que falar custa mais que a pasta inteira', 'Una sola hora de cuidadora contratada"
    u" cuesta más que el Plan Completo', 'Un investissement modeste à côté d'une seule série refaite parce que le"
    u" paramètre n'était pas le bon'. NÃO repita nenhuma dessas quatro: escreva a do erro que a SUA persona comete,"
    u" com o objeto do trabalho dela na frase. Pode vir uma segunda frase curta depois (que o material não se"
    u" gasta, que fica para sempre, o custo por unidade), mas a comparação é a primeira. O que essa caixa NUNCA é:"
    u" a soma dos bônus, a conta da diferença entre os planos ('são <valor> em bônus por <valor> de diferença'),"
    u" nem só o preço por unidade. E ela se sustenta sozinha: nada de 'eles', 'elas' ou 'isso' apontando para uma"
    u" frase que não está ali.")
# Regra do operador: as folhas do leque do mockup principal são A MERCADORIA, não as de tutorial.
# Um kit de moldes saiu com as páginas COMO MONTAR no leque porque o passo mandava preferir as do
# carrossel, e o carrossel daquela oferta tinha acabado de virar o item pronto. E o depoimento
# passou a mostrar o PAR de folhas: a que ensina a fazer e a que é a mercadoria.
LEQUE_ANTES = (u"com páginas reais de Entregavel/saida/ como anexo: as 3 melhores entre as páginas já "
               u"geradas, de preferência as do carrossel listadas em docs/08-entregavel.md")
LEQUE = (u"com páginas reais de Entregavel/saida/ como anexo: as folhas do leque atrás da capa são A "
         u"MERCADORIA, o tipo de página que o comprador está pagando para receber e que a referência do "
         u"concorrente mostra no leque dela. Num kit de moldes são as folhas de molde, num banco de fichas "
         u"são as fichas, num atlas são as pranchas. Quando o produto tem páginas em par (a folha de molde "
         u"e a de como montar, a ficha e o gabarito), o leque leva as do PRIMEIRO tipo, nunca as de tutorial "
         u"nem as de resultado pronto: o carrossel é que mostra o item montado, o mockup mostra o que vem "
         u"dentro do PDF. Escolha 3 dessas, variadas entre si, entre as já geradas em Entregavel/saida/; a "
         u"lista do carrossel de docs/08-entregavel.md NÃO decide esta escolha, porque ela é feita por outro "
         u"critério (um kit de moldes já saiu com as folhas de COMO MONTAR no leque exatamente por "
         u"seguir a lista do carrossel)")
PAR_ANTES = (u"segurando ou usando uma página real do entregável (anexos copiados de Entregavel/saida/, uma "
             u"página diferente por cena, casando com o tema da cena) no ambiente onde essa persona usa o material")
PAR = (u"segurando ou usando DUAS páginas reais do entregável na mesma cena (anexos copiados de "
       u"Entregavel/saida/, um par diferente por cena, casando com o tema da cena): a folha que ENSINA A "
       u"FAZER e a folha que É A MERCADORIA, as duas da MESMA peça (molde 11 com como montar 11, nunca "
       u"duas de assuntos diferentes). Uma fica nas mãos, a outra aparece inteira na cena, apoiada na mesa, "
       u"no colo, presa na parede ou encostada, e as duas saem legíveis. Se o produto não tiver páginas em "
       u"par, duas páginas que se completem. Tudo no ambiente onde essa persona usa o material")
DIVERGENCIAS["pacote-mockups"].append((LEQUE_ANTES, LEQUE))
DIVERGENCIAS["pacote-depoimentos"].append((PAR_ANTES, PAR))


DIVERGENCIAS["copy-pagina"].append((u"(o conformar_pagina.py impõe isso depois).",
                                    u"(o conformar_pagina.py impõe isso depois)." + REGRA_DA_PAGINA))


def referencia(nome, texto):
    """O prompt congelado com as divergências declaradas já aplicadas."""
    for a, b in DIVERGENCIAS.get(nome, ()):
        assert texto.count(a) == 1, (nome, a)
        texto = texto.replace(a, b)
    return texto


class TestConstruirIdioma(unittest.TestCase):
    def setUp(self):
        self.novo = ler("fluxos", "construir-idioma.json")
        self.velho = ler("tests", "dados", "construir-latam-ref.json")

    def test_es_reproduz_o_fluxo_antigo_letra_por_letra(self):
        c = contexto("es")
        self.assertEqual([p["nome"] for p in self.novo["passos"] if p["nome"] not in PASSOS_NOVOS],
                         [p["nome"] for p in self.velho["passos"] if p["nome"] not in PASSOS_REMOVIDOS])
        velhos = dict((p["nome"], p) for p in self.velho["passos"])
        for a in self.novo["passos"]:
            if a["nome"] in PASSOS_NOVOS: continue
            b = velhos[a["nome"]]
            self.assertEqual(agente.preencher(a.get("prompt", ""), c),
                             referencia(a["nome"], agente.preencher(b.get("prompt", ""), c)), a["nome"])
        self.assertEqual(agente.preencher(self.novo.get("preambulo", ""), c),
                         referencia("__preambulo__", agente.preencher(self.velho.get("preambulo", ""), c)))

    def test_es_mantem_tudo_que_nao_e_prompt(self):
        """tipo, cmd, saída esperada, condição, avisos, max_turnos: nada disso podia mudar."""
        velhos = dict((p["nome"], p) for p in self.velho["passos"])
        for a in self.novo["passos"]:
            if a["nome"] in PASSOS_NOVOS: continue
            esperado = dict((k, v) for k, v in velhos[a["nome"]].items() if k != "prompt")
            for campo, (era, virou) in CAMPOS_MUDADOS.get(a["nome"], {}).items():
                self.assertEqual(esperado.get(campo), era, (a["nome"], campo))
                esperado[campo] = virou
            self.assertEqual(dict((k, v) for k, v in a.items() if k != "prompt"), esperado, a["nome"])
        self.assertEqual(self.novo["avisar_passos"], self.velho["avisar_passos"])

    def test_nenhum_termo_de_idioma_sobrou_hard_coded(self):
        b = bruto("fluxos", "construir-idioma.json")
        for termo in (u"espanhol", u"ESPANHOL", u"español", u"es-MX", u"hispan", u"LATAM", u"México",
                      u"vosotros", u"termo de Espanha", u"tratamento tú", u"América Latina",
                      u"ACCESO INMEDIATO", u"QUIERO SOLO", u"TESTIMONIO", u"US$"):
            self.assertNotIn(termo, b, termo)

    def test_o_vocabulario_vem_antes_de_qualquer_texto_e_pesquisa_de_verdade(self):
        ordem = [p["nome"] for p in self.novo["passos"]]
        self.assertLess(ordem.index("validar"), ordem.index("vocabulario"))
        for depois in ("bonus", "bumps", "copy-pagina", "pagina-html", "entregavel-amostras"):
            self.assertLess(ordem.index("vocabulario"), ordem.index(depois), depois)
        p = next(x for x in self.novo["passos"] if x["nome"] == "vocabulario")
        self.assertEqual(p["saida_esperada"], ["docs/00-vocabulario.md"])
        for chave in (u"{pesquisa}", u"{glossario}", u"WebSearch", u"DUAS FONTES CONCORDANDO", u"publicar_skill.py"):
            self.assertIn(chave, p["prompt"], chave)

    def test_o_nome_do_arquivo_do_garimpo_nao_virou_variavel(self):
        self.assertIn(u"estilos_recomendados-latam.json", bruto("fluxos", "construir-idioma.json"))

    def test_fr_troca_tudo_e_nao_deixa_chave_solta(self):
        c = contexto("fr")
        junto = u" ".join(agente.preencher(p.get("prompt", ""), c) for p in self.novo["passos"])
        junto += u" " + agente.preencher(self.novo.get("preambulo", ""), c)
        self.assertIn(u"francês", junto)
        self.assertIn(u"EUR", junto)
        self.assertIn(u"França", junto)
        self.assertIn(u"levar-oferta-frances", junto)
        for chave in (u"{idioma_nome}", u"{idioma_nativo}", u"{moeda}", u"{pais}", u"{mercado}", u"{tag}",
                      u"{skill_pagina}", u"{skill_entregavel}", u"{rotulos}", u"{lang}"):
            self.assertNotIn(chave, junto, chave)

    def test_en_tambem_troca_tudo(self):
        c = contexto("en")
        junto = agente.preencher(self.novo.get("preambulo", ""), c)
        self.assertIn(u"inglês", junto)
        self.assertIn(u"Estados Unidos", junto)
        self.assertIn(u"INGLÊS", junto)
        self.assertNotIn(u"{idioma_nome}", junto)

    def test_json_de_exemplo_dentro_do_prompt_continua_inteiro(self):
        """`preencher` só mexe em {chave_minuscula}: o exemplo de depoimentos.json não pode ser tocado."""
        p = dict((x["nome"], x.get("prompt", "")) for x in self.novo["passos"])["pacote-depoimentos"]
        self.assertIn(u'{"foto"', agente.preencher(p, contexto("fr")))


class TestNomeDoFluxo(unittest.TestCase):
    def test_o_painel_tambem_resolve_o_nome_antigo(self):
        """Sem isto, a construcao LATAM antiga aparece com a barra zerada: a tela nao acha os passos."""
        from painel import dados as D
        n = len(ler("fluxos", "construir-idioma.json")["passos"])
        self.assertEqual(len(D.fluxo("construir-latam").get("passos", [])), n)
        t = {"id": "constr-x", "fluxo": "construir-latam", "passo": n, "estado": "concluido", "historico": []}
        tl = D.linha_do_tempo(t)
        self.assertEqual(len(tl), n)
        self.assertTrue(all(p["estado"] in ("ok", "skip") for p in tl))

    def test_nome_antigo_continua_carregando(self):
        self.assertEqual(agente.carregar_fluxo("construir-latam")["passos"][0]["nome"], "preparar")
        self.assertEqual(agente.carregar_fluxo("construir-latam")["nome"], "construir-idioma")

    def test_o_fluxo_antigo_sumiu_do_disco(self):
        self.assertFalse(os.path.exists(os.path.join(RAIZ, "fluxos", "construir-latam.json")))

    def test_fluxo_sem_alias_carrega_pelo_proprio_nome(self):
        self.assertEqual(agente.carregar_fluxo("construir-idioma")["nome"], "construir-idioma")


class TestContextoDoIdioma(unittest.TestCase):
    def ticket(self, **entrada):
        return {"id": "t1", "oferta": os.path.join("CONSTRUCAO", "x"), "entrada": dict(entrada)}

    def test_modo_latam_antigo_vira_espanhol_no_contexto(self):
        c = agente.contexto(self.ticket(modo="latam"))
        self.assertEqual(c["entrada"]["idioma_nome"], u"espanhol")
        self.assertEqual(c["entrada"]["codigo"], "es")
        self.assertEqual(c["entrada"]["skill_pagina"], "traduzir-oferta-latam")

    def test_ticket_em_frances_recebe_as_variaveis_do_frances(self):
        c = agente.contexto(self.ticket(idioma="fr", modo="idioma"))
        self.assertEqual(c["entrada"]["idioma_nome"], u"francês")
        self.assertEqual(c["entrada"]["pais"], u"França")
        self.assertEqual(c["entrada"]["codigo"], "fr")

    def test_sem_idioma_nenhum_o_contexto_e_portugues(self):
        self.assertEqual(agente.contexto(self.ticket())["entrada"]["codigo"], "pt")

    def test_o_que_o_ticket_ja_tem_nao_e_sobrescrito(self):
        c = agente.contexto(self.ticket(modo="latam", moeda="BRL", preco_basico=u"R$ 27,90", pais=u"Colômbia"))
        self.assertEqual(c["entrada"]["moeda"], "BRL")
        self.assertEqual(c["entrada"]["preco_basico"], u"R$ 27,90")
        self.assertEqual(c["entrada"]["pais"], u"Colômbia")

    def test_precos_dos_tickets_antigos_continuam_como_eram(self):
        c = agente.contexto(self.ticket(modo="latam"))
        self.assertEqual(c["entrada"]["preco_basico"], "US$ 9.90")
        self.assertEqual(c["entrada"]["moeda"], "USD")
        c = agente.contexto(self.ticket(modo="persona"))
        self.assertEqual(c["entrada"]["preco_basico"], u"R$ 27,90")
        self.assertEqual(c["entrada"]["moeda"], "BRL")

    def test_o_contexto_nao_grava_o_idioma_no_ticket(self):
        # gravado, viajava para a tradução na entrada que o painel copia (levar_idioma)
        t = self.ticket(idioma="fr", modo="idioma", moeda="EUR", preco_basico=u"9,90 €", preco_completo=u"14,90 €")
        agente.contexto(t)
        self.assertEqual(set(t["entrada"]) & (set(I.dados("fr")) | {"codigo"}), {"moeda", "preco_basico", "preco_completo"})

    def test_ticket_com_o_espanhol_gravado_por_motor_antigo_segue_o_proprio_idioma(self):
        # os trad-fr/en-NN-fichas... de verdade: entrada copiada de origem espanhola, 12 falhas esperando pt-es.json
        for cod, moeda, basico in (("fr", "EUR", u"9,90 €"), ("en", "USD", u"$ 9.90")):
            t = self.ticket(**dict(I.variaveis("es"), codigo="es", idioma=cod, modo="traducao", origem_idioma="es",
                                   moeda=moeda, preco_basico=basico))
            c = agente.contexto(t); en = c["entrada"]; d = I.dados(cod)
            for k in ("lang", "locale", "idioma_nome", "idioma_nativo", "tag", "pais", "skill", "skill_pagina", "rotulos", "simbolo", "decimal"):
                self.assertEqual(en[k], d[k], (cod, k))
            self.assertEqual((en["codigo"], en["moeda"], en["preco_basico"]), (cod, moeda, basico))
            self.assertEqual(agente.preencher(u"pagina/pt-{lang}.json", c), u"pagina/pt-%s.json" % cod)

    def test_escolha_do_operador_sobrevive_a_limpeza_do_rastro(self):
        c = agente.contexto(self.ticket(**dict(I.variaveis("es"), codigo="es", idioma="fr", pais=u"Bélgica")))
        self.assertEqual((c["entrada"]["pais"], c["entrada"]["lang"]), (u"Bélgica", "fr"))


class TestFaseDaOfertaTraduzida(unittest.TestCase):
    """Entregável completo e material dos bônus também saem da oferta traduzida, pelo fluxo que traduz.

    O botão estava preso a `startswith("constr-")`, e o ticket da tradução é `trad-fr-...`. Soltar o
    botão sozinho não bastava: os dois fluxos de origem mandam ESCREVER as páginas que faltam, e numa
    tradução elas já existem no idioma antigo, então o fluxo de origem entregaria o produto em dois
    idiomas sem acusar erro. Por isso o ticket `trad-` vai para a variante `-idioma`.
    """

    def test_o_painel_trata_traducao_como_ticket_raiz(self):
        from painel import dados as D
        self.assertTrue(D.eh_raiz("constr-05-x"))
        self.assertTrue(D.eh_raiz("trad-fr-05-x"))
        self.assertFalse(D.eh_raiz("compl-05-x"))
        self.assertFalse(D.eh_raiz("bonus-fr-05-x"))
        self.assertFalse(D.eh_raiz("criat-05-x-01"))

    def test_os_dois_botoes_nao_dependem_mais_do_prefixo_constr(self):
        linhas = bruto("painel", "telas.py").split(u"\n")
        for rotulo in (u"Entregável completo", u"Material dos bônus"):
            achadas = [l for l in linhas if rotulo in l]
            self.assertEqual(len(achadas), 1, rotulo)
            self.assertIn(u'D.eh_raiz(t["id"])', achadas[0])
            self.assertNotIn(u'startswith("constr-")', achadas[0])

    def test_a_acao_manda_a_traducao_para_o_fluxo_de_idioma(self):
        self.assertIn(u'if id_.startswith("trad-"): fluxo += "-idioma"', bruto("painel", "servidor.py"))

    def test_os_dois_fluxos_de_idioma_sao_o_original_com_um_passo_trocado(self):
        for base in ("completar-entregavel", "produzir-bonus"):
            a, b = ler("fluxos", base + ".json"), ler("fluxos", base + "-idioma.json")
            self.assertEqual(b["nome"], base + "-idioma")
            self.assertEqual(a["preambulo"], b["preambulo"])
            self.assertEqual(a["avisar_passos"], b["avisar_passos"])
            self.assertEqual([p["tipo"] for p in a["passos"]], [p["tipo"] for p in b["passos"]])
            # só o primeiro passo muda: imagens, conferência, PDFs e entrega ficam letra por letra
            self.assertEqual(a["passos"][1:], b["passos"][1:], base)

    def test_o_primeiro_passo_manda_traduzir_o_motor_que_ja_existe(self):
        for base, motor in (("completar-entregavel", "src/entregavel/conteudo.py"),
                            ("produzir-bonus", "src/bonus/conteudo.py")):
            p = ler("fluxos", base + "-idioma.json")["passos"][0]["prompt"]
            self.assertIn(u"TRADUZIR", p, base)
            self.assertIn(motor, p, base)
            self.assertIn(u"{idioma_nome}", p, base)
            self.assertIn(u"{origem_dir}", p, base)     # a igualdade de números é contra a origem
            self.assertIn(u"{decimal}", p, base)
            self.assertIn(u"NUNCA edite um .txt de prompt na mão", p, base)
        # e o que o fluxo de origem mandava fazer não sobrou em nenhum dos dois
        self.assertNotIn(u"Construa os 6 ENTREGÁVEIS", ler("fluxos", "produzir-bonus-idioma.json")["passos"][0]["prompt"])
        self.assertNotIn(u"acrescente ao conteudo.py", ler("fluxos", "completar-entregavel-idioma.json")["passos"][0]["prompt"])

    def test_um_ticket_traduzido_resolve_todas_as_chaves_dos_dois_fluxos(self):
        t = {"id": "compl-fr-x", "oferta": "CONSTRUCAO/x-fr",
             "entrada": dict(I.variaveis("fr"), codigo="fr", origem_dir="/ofertas/CONSTRUCAO/x")}
        c = agente.contexto(t)
        for base in ("completar-entregavel-idioma", "produzir-bonus-idioma"):
            p = agente.preencher(ler("fluxos", base + ".json")["passos"][0]["prompt"], c)
            sobrou = [x for x in (u"{idioma_nome}", u"{idioma_nativo}", u"{rotulos}", u"{decimal}", u"{origem_dir}") if x in p]
            self.assertEqual(sobrou, [], base)


if __name__ == "__main__":
    unittest.main()
