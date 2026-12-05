# Fontes da persona: garimpo para entender quem ela é e o que dói

Use este guia em dois momentos:
- no **Pilar 2** da skill `decidir-micro-saas`, para achar as dores;
- na **Fase 2B** da skill `projetar-micro-saas`, para entender como a persona trabalha hoje.

**Regra de ouro:** nada de pesquisa rasa. **Tudo** o que for fonte verdadeira e válida sobre a persona entra:
- busca na web, portais, blogs e notícias;
- estudos e pesquisas;
- YouTube, nos vídeos e nos comentários;
- redes sociais, comunidades, cursos;
- o suporte da oferta.

---

## 1. O que garimpar: o dossiê da persona

Antes das dores, monte `dossie-persona.md`. Cada linha vem com fonte e link.

| Bloco | Perguntas a responder |
|---|---|
| Quem é | profissão, especialidade, faixa de idade, gênero predominante, tempo de carreira, onde trabalha (sozinha, em empresa, como volante, em consultório) |
| Quanto ganha e como | renda média, como cobra (por hora, por serviço, salário), quem paga |
| Rotina | um dia típico, o que se repete todo dia ou toda semana, o que toma mais tempo |
| Ferramentas | o que usa para trabalhar, gerir, cobrar e se comunicar; o que improvisa |
| Vocabulário | as palavras que ela usa para o trabalho e para os problemas (vão para a copy e para a tela) |
| Medos e vergonhas | erro profissional, processo, perder cliente, parecer amador |
| Desejos | o que quer ganhar: tempo, dinheiro, status, segurança |
| Em quem confia | influenciadores, professores, conselhos, marcas |
| O que já compra | cursos, mentorias, softwares, serviços, com os preços |
| Momento atual | notícias da profissão no último ano: lei nova, crise, mudança de mercado, tecnologia |

---

## 2. Onde garimpar (vale para qualquer persona)

Faça **todas** as buscas abaixo no idioma do mercado (pt-BR, en, es). Troque `<persona>` pelo nome da profissão como ela mesma se chama, e `<tema>` pelo assunto da oferta.

### 2.1 Busca na web (WebSearch)

```
<persona> maior dificuldade
<persona> "não consigo" <tema>
<persona> "como faço" <tema>
<persona> rotina dia a dia
<persona> erro mais comum <tema>
<persona> pesquisa perfil 2025          ← pesquisas da profissão
<persona> salário quanto ganha
<persona> software OR aplicativo OR planilha <tema>
<persona> reclamação OR desabafo
EN: "<persona>" biggest struggle | "as a <persona>" how do you | <persona> burnout survey
ES: <persona> mayor dificultad | "cómo hago" <tema> | <persona> encuesta perfil
```

### 2.2 Portais e notícias

- Os **portais da profissão**: o site do conselho, os sindicatos, as associações e as revistas do setor.
- **Notícias do último ano.** Na busca, use o filtro de data ou "notícias", e consulte o Google News.
- **O que procurar nas notícias:**
  - lei ou norma nova;
  - mudança de mercado;
  - escândalo ou processo;
  - pesquisa nova sobre a profissão.

  Notícia mostra a **dor do momento**, a que tem prazo.

### 2.3 Blogs

- Os blogs dos influenciadores, das empresas que vendem para a persona e dos cursos.
- **O ouro está nos comentários dos posts:** perguntas que ninguém respondeu, "eu também" e histórias.

### 2.4 YouTube (prioridade alta)

1. **Ache os vídeos certos:**
   - busque `<persona> <tema>` e `<tema> para <persona>`;
   - abra os canais grandes da profissão: influenciadores, professores, profissionais famosos (exemplo: uma médica conhecida que fala do tema da oferta);
   - em cada canal, pegue os ~10 vídeos mais vistos:
     ```bash
     yt-dlp --flat-playlist --print "%(view_count)s|%(id)s|%(title)s" "https://www.youtube.com/@<canal>/videos" | sort -t'|' -k1 -rn | head -10
     ```
   - inclua também os vídeos mais vistos da busca, mesmo de canais pequenos. Um vídeo com muita visualização sobre um problema já é prova de dor.
2. **Baixe a transcrição e os comentários**, sem baixar o vídeo:
   ```bash
   yt-dlp --skip-download --write-auto-subs --sub-langs "pt.*,en.*,es.*" --write-comments \
     --extractor-args "youtube:comment_sort=top;max_comments=600" -o "vozes/%(id)s" "<url>"
   ```
3. **Extraia os comentários que valem ouro.** O script abaixo ordena por curtidas e separa perguntas e queixas. Rode com `python3 -I extrair.py vozes/<id>.info.json`.
   ```python
   import json, re, sys
   d = json.load(open(sys.argv[1]))
   gatilhos = re.compile(r"\?|não consigo|nao consigo|dificuldade|alguém sabe|alguem sabe|como faço|como faco|socorro|odeio|perdi|demoro|medo|sempre erro|"
                         r"i can't|struggle|how do you|anyone know|hate|takes forever|"
                         r"no puedo|cómo hago|alguien sabe|me cuesta", re.I)
   cs = sorted(d.get("comments") or [], key=lambda c: c.get("like_count") or 0, reverse=True)
   print("#", d.get("title"), "|", d.get("view_count"), "views |", d.get("webpage_url"))
   for c in cs:
       t = (c.get("text") or "").replace("\n", " ")
       if gatilhos.search(t):
           print(f'- [{c.get("like_count") or 0} likes] "{t[:400]}"')
   ```
4. **Como ler os comentários:**
   - **Pergunta com muitas curtidas:** muita gente tem a mesma dúvida, e isso é uma dor.
   - **Respostas do tipo "eu também", "mesma coisa aqui":** conte como volume.
   - **Histórias com números** ("perco 2 horas por laudo", "levei um processo"): isso mostra a consequência.
   - **Pedidos explícitos** ("faz um vídeo sobre…", "existe algum app que…"): é a ferramenta que falta (Pilar 3).
   - **Palavras repetidas:** vão para o vocabulário do dossiê.
5. **Use a transcrição** para entender:
   - como o influenciador explica o problema (o enquadramento em que a persona confia);
   - quais soluções ele recomenda (o que ela já tenta).

### 2.5 Redes e comunidades

- **Instagram e TikTok:** os posts com mais comentários dos perfis grandes da profissão. Precisa do Chrome logado (Fase 0).
- **Grupos de Facebook, Telegram e WhatsApp públicos da profissão:** busque pelas palavras do problema dentro do grupo.
- **Reddit:** é forte no mercado EN. Use `site:reddit.com/r/<sub> <tema>` na busca. Os subreddits estão na seção 4.
- **Quora, fóruns da profissão e "As pessoas também perguntam" do Google:** perguntas reais.

### 2.6 Mercado do que ela já compra

- Os cursos e mentorias mais vendidos para a persona (Hotmart, Kiwify, Udemy, sites próprios). A promessa da página é a dor que eles vendem, e o preço é a prova de pagamento.
- Os softwares da área:
  - avaliações em loja de apps, Capterra, G2, Reclame Aqui;
  - as reclamações viram o que o nosso sistema não pode repetir.
- Os serviços terceirizados e os preços deles (quem faz o trabalho por ela).

### 2.7 Estudos e pesquisas sobre a profissão

- As pesquisas de perfil dos conselhos e das associações (demografia, renda, uso de tecnologia, saúde mental).
- Os estudos acadêmicos sobre a rotina da profissão (Google Scholar, SciELO, PubMed): `"<persona>" burnout OR estresse OR "carga de trabalho"`.
- As pesquisas de órgãos e entidades: IBGE, Sebrae e as entidades do setor.

### 2.8 A sua própria base

- As perguntas do suporte da oferta.
- Os comentários dos anúncios.
- As respostas de pesquisa com compradores, se houver.

**É a fonte mais valiosa:** é o comprador real.

---

## 3. Fonte verdadeira e válida: critérios

| Critério | Regra |
|---|---|
| Autor identificado | Sabe-se quem escreveu ou falou. Se for anônimo, só vale como voz, nunca como fato |
| Data | Números de mercado e de perfil: de preferência dos últimos 3 anos. Notícia: do último ano. Norma: a versão em vigor |
| Primária × secundária | Cite a pesquisa original, não a notícia que fala dela. Se só achar a notícia, marque "secundária" |
| Conflito de interesse | Pesquisa feita por quem vende solução: vale, mas marque "fonte interessada" |
| Triangulação | Todo **número** usado na decisão precisa de 2 fontes independentes, ou fica marcado "fonte única" |
| Voz × fato | Comentários e posts mostram dor, linguagem e frequência. **Não** servem como fato técnico nem como número de mercado |
| Nada inventado | Citação é sempre literal e com link. Se não achou, escreva "não encontrado" |

Registre cada fonte em `fontes.md`:

| # | fonte | tipo (voz / estudo / notícia / portal / mercado) | autor | data | como foi lida (original / resumo / não acessado) | link |
|---|---|---|---|---|---|---|

---

## 4. Onde cada família de persona fala

Ponto de partida, não lista fechada. Ache sempre os influenciadores e grupos atuais pela busca da seção 2.

| Família | Exemplos de persona | Comunidades e redes | Pesquisas da profissão | Palavras típicas da dor |
|---|---|---|---|---|
| Saúde humana | médico, dentista, enfermeiro, fisioterapeuta, psicólogo, nutricionista | **BR:** Instagram e YouTube de especialistas, grupos de especialidade no Facebook e no Telegram. **EN:** r/medicine, r/Residency, r/Dentistry, r/nursing, r/physicaltherapy, r/psychotherapists, r/dietetics, Doximity. **LT:** grupos de Facebook por especialidade e país | **BR:** Demografia Médica (CFM/USP), pesquisas do CFO, COFEN, CFP e CFN. **EN:** Medscape (relatórios de renda e de burnout), associações de especialidade | prontuário, laudo, glosa, convênio, agenda vazia, paciente que falta, burocracia, processo ético |
| Cultivo e criação | produtor de pomar, apicultor, viveirista, prestador de serviço de campo | **BR:** Instagram e YouTube de produtores, grupos de especialidade no Facebook e no WhatsApp, feiras do setor. **EN:** r/fruittrees, r/Beekeeping, r/homestead. **LT:** grupos de Facebook por cultura e por país | associações de produtores e cooperativas, Sebrae (pequeno produtor), estudos acadêmicos sobre pequenas propriedades | época do corte, perda de safra, praga, preço, mão de obra, cliente que não paga o serviço |
| Engenharia e arquitetura | engenheiro civil, eletricista, estrutural, arquiteto | **BR:** YouTube de engenharia e obra, grupos de engenheiros recém-formados, LinkedIn. **EN:** r/StructuralEngineering, r/civilengineering, r/architecture, Eng-Tips. **LT:** grupos "ingenieros civiles <país>" | CONFEA e CREA, CAU (perfil do arquiteto), CBIC | ART, laudo técnico, orçamento, memorial, aprovação na prefeitura, cliente que não paga |
| Ofícios da construção | pedreiro, eletricista, encanador, pintor, marceneiro, gesseiro | **BR:** YouTube de obra e de reforma (canais grandes de pedreiro e de eletricista), TikTok, grupos de Facebook de profissionais, fóruns de construção. **EN:** r/Construction, r/electricians, r/Plumbing, r/Carpentry, r/HomeImprovement (o lado do cliente). **LT:** YouTube "maestro de obra", grupos de Facebook | CBIC, Sebrae, IBGE | orçamento, quanto cobrar, medir, calcular material, cliente que some, calote, retrabalho |
| Contábil, fiscal e jurídico | contador, advogado, despachante | **BR:** YouTube e Instagram de contadores e advogados, grupos de escritórios, Jusbrasil. **EN:** r/Accounting, r/taxpros, r/Lawyertalk, r/LawFirm. **LT:** grupos "contadores <país>" | CFC (perfil da profissão), OAB, Sebrae | prazo, obrigação acessória, mudança de lei, cliente que atrasa o documento, honorários baixos |
| Beleza e estética | esteticista, cabeleireira, manicure, maquiadora, lash designer | **BR:** Instagram e TikTok (o principal), YouTube de técnicas, grupos de profissionais. **EN:** r/Esthetics, r/Hairstylist, r/Nails. **LT:** Instagram e TikTok em espanhol | Sebrae (salões), associações do setor | agenda, cliente que falta, precificação, ficha de anamnese, fidelizar |
| Alimentação | marmiteira, salgadeira, dono de restaurante, food truck | **BR:** YouTube e Instagram de cozinha para vender, grupos de "empreendedoras da cozinha". **EN:** r/restaurantowners, r/KitchenConfidential, r/smallbusiness. **LT:** YouTube "cocina para vender", grupos de Facebook | Sebrae, Abrasel | precificação, ficha técnica, custo, encomenda, validade, rotulagem |
| Educação | professor, coordenador, professor particular | **BR:** YouTube e Instagram de professores, grupos por disciplina. **EN:** r/Teachers. **LT:** grupos "docentes <país>" | INEP, pesquisas de sindicatos | planejamento de aula, correção, relatório de aluno, BNCC, falta de tempo |
| Fitness e bem-estar | personal trainer, professor de ginástica funcional, coach | **BR:** Instagram e YouTube. **EN:** r/personaltraining. **LT:** Instagram | CONFEF, ACSM (EN) | montar treino, avaliação física, retenção de aluno, cobrança |
| Imobiliário | corretor, administrador de imóveis | **BR:** YouTube e Instagram de corretores, grupos. **EN:** r/realtors. **LT:** grupos "asesores inmobiliarios" | COFECI e CRECI | captação, contrato, vistoria, documentação, comissão |
| Comércio e negócios | lojista, e-commerce, MEI, vendedor | **BR:** YouTube e Instagram de empreendedorismo, grupos de sellers. **EN:** r/smallbusiness, r/ecommerce. **LT:** grupos "emprendedores <país>" | Sebrae, IBGE | estoque, precificação, nota fiscal, anúncio, fluxo de caixa |
| Agro | produtor rural, agrônomo, técnico agrícola | **BR:** YouTube do agro, grupos de WhatsApp e Facebook por cultura. **EN:** r/farming, r/agriculture. **LT:** grupos "productores <cultivo>" | Embrapa, IBGE (Censo Agro), CNA | custo de produção, receituário agronômico, clima, preço, financiamento |

**Família que não está na tabela:** monte a linha nova seguindo as seções 2.1 a 2.8 e acrescente aqui.
