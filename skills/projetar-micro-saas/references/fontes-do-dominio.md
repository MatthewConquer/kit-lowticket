# Fontes do domínio: o que dá base ao conteúdo e às regras do sistema

Use este guia na **Fase 2** da skill `projetar-micro-saas`. Ele responde: **de onde vem cada frase, número, regra e campo obrigatório que o sistema usa.**

**Exemplo fictício (o Pomarim, da `SKILL.md`):** as frases do plano de poda vieram de manuais e artigos de referência de fruticultura, uma fonte por frase. Os campos obrigatórios do documento de serviço vieram da norma da atividade, lida no texto original. O mesmo raciocínio vale para qualquer persona. Muda **onde** buscar:
- para um médico: diretrizes de sociedades médicas e artigos científicos;
- para um engenheiro: normas técnicas e resoluções do conselho;
- para um pedreiro: normas de execução, manuais de fabricante e tabelas de consumo de material.

Para entender **a persona e como ela trabalha hoje** (Fase 2B), use também `decidir-micro-saas/references/fontes-da-dor.md`. Se o dossiê da persona já existe (`dossie-persona.md`, feito na decisão), leia antes.

---

## 1. Passo a passo da pesquisa do domínio

1. **Classifique a persona** numa família da seção 4. Se nenhuma servir, monte uma linha nova com as mesmas colunas.
2. **Liste o que o resultado precisa ter**, item por item. Para cada item, defina o tipo de fonte que o sustenta:
   - **regra** (quem pode, o que é obrigatório, o que é proibido): fonte **normativa**;
   - **conteúdo técnico** (frases, interpretações descritivas, fórmulas, valores de referência): fonte **técnico-científica**;
   - **número que muda** (preço, alíquota, índice, tabela de custo): fonte **oficial de dados**, e o valor fica em **configuração editável**;
   - **forma de fazer** (a sequência que o profissional segue): fonte **prática** (aulas, manuais, cursos técnicos).
3. **Busque em todas as camadas**, nesta ordem:
   - **camada 1, oficial:** conselho, lei, órgão regulador, norma técnica;
   - **camada 2, científica:** diretrizes e consensos de sociedades, revisões, livros-texto de referência, artigos;
   - **camada 3, dados oficiais:** tabelas, índices e bases públicas;
   - **camada 4, prática:** manuais de fabricante, apostilas técnicas (Senai e similares), aulas e vídeos de profissionais reconhecidos no YouTube;
   - **camada 5, contexto:** portais e notícias da área no último ano (mudança de lei, norma revisada, tecnologia nova) e blogs técnicos.
4. **Garimpe as dúvidas técnicas no YouTube.** Use os vídeos-aula mais vistos sobre o procedimento ou o documento que o sistema gera:
   - **na transcrição:** a sequência que o profissional segue (vira a ordem da árvore de decisão);
   - **nos comentários:** onde as pessoas erram ou travam (vira bloqueio, aviso ou valor padrão no sistema).

   Os comandos de `yt-dlp` e o script de comentários estão em `fontes-da-dor.md`, seção 2.4.
5. **Para cada item do resultado**, registre a fonte na tabela da seção 3. **Item sem fonte não entra no sistema.** Quando a fonte segura não existe, o sistema não escreve sozinho: pede a escolha ou o texto do usuário e bloqueia a emissão até isso.
6. **Para cada mercado** (BR, EN, LT), repita a camada 1. **A norma de um país não vale em outro.** Sem pesquisa do país, escreva "a pesquisar" e não invente.

### Buscas-modelo (WebSearch)

```
"resolução" <conselho> <documento/procedimento>              ex.: "resolução" <conselho da área> laudo
site:<site-do-conselho> <tema>                               ex.: site:portal.cfm.org.br prontuário
site:in.gov.br <tema>   |   site:planalto.gov.br <lei>       ← Diário Oficial e leis federais
NBR <número ou tema> requisitos                              ← norma técnica ABNT (texto pago: ver seção 2)
diretriz OR consenso <sociedade> <tema> <ano>                ← saúde
site:pubmed.ncbi.nlm.nih.gov <tema> review                    ← revisão científica
site:scielo.br <tema>                                        ← artigos em pt e es
<procedimento> passo a passo <persona>                       ← prática; depois procurar no YouTube
<tema> norma nova OR mudança OR atualização 2025             ← contexto e notícias
EN: <board> regulation <document> | <society> guideline <topic>
ES: NOM <tema> | norma oficial <país> <tema> | reglamento <tema> <país>
```

---

## 2. Regras de validade das fontes do domínio

| Regra | Como aplicar |
|---|---|
| **Hierarquia** | Quando duas fontes divergem, vale a de camada menor: a oficial vence a científica, a científica vence a prática, e a prática vence o contexto. Registre a divergência |
| **Versão em vigor** | Norma e lei: confira se não foram revogadas ou atualizadas. Busque `<norma> revogada OR alterada` |
| **Texto original** | Camada 1: leia o texto original, salve em `fontes/` e marque "lido no original". Se só leu um resumo, marque "lido por resumo" e coloque em "a confirmar" |
| **Norma paga** (ABNT, ASTM, ISO, livros) | Use o que é público (sumário, trechos oficiais, resumos de entidades) e marque "conferir no texto pago". **Não reproduza** trechos longos de texto protegido: escreva as frases do sistema com palavras próprias, apoiadas na fonte |
| **Atualidade científica** | Prefira diretrizes e revisões dos últimos 10 anos. Livro-texto clássico vale para conteúdo descritivo estável |
| **Conflito de interesse** | Manual de fabricante vale para usar **aquele** produto; para regra geral, procure a norma |
| **Não é parecer** | Não achar a norma não prova que ela não existe. Toda conclusão jurídica ou regulatória vai para a lista "confirmar com profissional ou advogado" |
| **Número que muda** | Fica em configuração editável, com a data e a fonte, e aparece como estimativa quando for estimativa |

---

## 3. Registro (vai para `pesquisa-dominio.md`)

| item do resultado | tipo (regra / conteúdo / número / forma) | fonte | camada | como foi lida | data ou versão | efeito no sistema | link | arquivo em `fontes/` |
|---|---|---|---|---|---|---|---|---|

O **efeito no sistema** é um destes:
- campo obrigatório;
- bloqueio;
- proibição;
- frase do catálogo;
- fórmula;
- valor editável;
- ordem da árvore.

---

## 4. Fontes por família de persona (ponto de partida)

Confira sempre se a fonte está atual. A tabela indica **onde procurar**: não substitui a leitura.

| Família | Camada 1: quem regula e normas | Camada 2: ciência e referência técnica | Camada 3: dados e tabelas oficiais | Camada 4: prática | Vira no sistema |
|---|---|---|---|---|---|
| **Medicina** | **BR:** CFM e CRMs (resoluções, Código de Ética, prontuário, publicidade), Ministério da Saúde, ANVISA, ANS. **EUA:** state medical boards, FDA, CMS, HIPAA (privacidade). **MX:** NOM da Secretaría de Salud (ex.: expediente clínico), COFEPRIS | diretrizes das sociedades de especialidade (SBC, SBD e outras; ACC/AHA nos EUA; NICE no Reino Unido); PubMed, Cochrane, SciELO, LILACS/BVS; livros-texto da especialidade | CID-10/CID-11, TUSS, SIGTAP, PCDT/Conitec, bulário da ANVISA | aulas de especialistas no YouTube, cursos de residência | campos do documento médico, frases descritivas, escores e calculadoras clínicas, o que só o médico conclui |
| **Odontologia, enfermagem, fisioterapia, fonoaudiologia** | CFO, COFEN, COFFITO, CFFa e os regionais; ANVISA | sociedades da área; PubMed, SciELO | tabelas de procedimentos dos conselhos e dos convênios | aulas e cursos técnicos | odontograma, evolução, escalas, plano de tratamento |
| **Psicologia** | CFP (resoluções sobre documentos psicológicos e atendimento on-line), Código de Ética | DSM-5-TR, CID-11, testes aprovados pelo SATEPSI (só os favoráveis) | — | supervisões e aulas | estrutura de relatório e laudo; o que não pode ser automatizado |
| **Nutrição** | CFN (resoluções, Código de Ética) | diretrizes de sociedades (ex.: BRASPEN), DRIs, guias alimentares do Ministério da Saúde | TACO (Unicamp), TBCA (USP), USDA FoodData Central (EN) | aulas no YouTube, cursos | cálculo de dieta, tabela nutricional, plano alimentar |
| **Educação física** | CONFEF e CREFs | ACSM (diretrizes de exercício), revisões no PubMed | — | aulas de treinamento | avaliação física, prescrição de treino por regra |
| **Fruticultura e apicultura** | **BR:** MAPA (registro do produtor, produtos de origem animal), vigilância sanitária, receituário agronômico pelo CREA, legislação de defensivos. **EUA:** USDA, state departments of agriculture | manuais e livros de referência de poda e de condução de fruteiras e de manejo de colmeias, artigos de agronomia (SciELO, Scholar), publicações de institutos de pesquisa agrícola | calendário e zoneamento agrícola (ZARC), cotações (CEPEA), tabelas de custo de produção | manuais de fabricantes de ferramenta e de insumo, canais de produtores no YouTube, cursos técnicos | campos do plano e do relatório de serviço, frases por espécie, ficha da planta e da colmeia, guarda do documento de serviço |
| **Engenharia e arquitetura** | **BR:** CONFEA/CREA (ART, atribuições), CAU (RRT), ABNT NBR (ex.: NBR 6118 concreto, NBR 15575 desempenho, NBR 5410 instalações elétricas, NBR 9050 acessibilidade), NRs do Ministério do Trabalho (NR-10, NR-18, NR-35), códigos de obra municipais. **EUA:** IBC/IRC (ICC), NEC (NFPA 70), OSHA, ASTM, ACI. **MX:** NOM e Reglamentos de Construcción locais com as Normas Técnicas Complementarias | livros de referência, artigos técnicos, publicações do IBRACON e da ABECE | SINAPI (Caixa/IBGE), TCPO, tabelas de cargas e de materiais | manuais de fabricantes, aulas técnicas no YouTube | memorial, laudo técnico, cálculo dimensionado por norma, orçamento por composição, ART/RRT obrigatória |
| **Ofícios da construção** (pedreiro, eletricista, encanador, pintor, gesseiro) | ABNT NBR de execução (ex.: NBR 5410 elétrica, NBR 5626 água fria, NBR 8160 esgoto, NBR 13749 revestimento de argamassa), NR-18 e NR-35, INMETRO (produtos certificados) | apostilas e cartilhas do Senai, publicações da CBIC e de associações de fabricantes | SINAPI: composições de serviço, consumo de material por m² e preços por estado | **manuais técnicos e calculadoras dos fabricantes** (cimento, argamassa, tinta, tubos, fios), canais grandes de obra e reforma no YouTube | calculadora de material, orçamento por m², checklist de execução, quando exigir profissional habilitado |
| **Contabilidade e fiscal** | **BR:** Receita Federal (INs, Simples Nacional/CGSN), legislação no Planalto, CFC (NBC), as secretarias de Fazenda e as mudanças de legislação em vigor no ano. **EUA:** IRS. **MX:** SAT | manuais do SPED, publicações do CFC e dos conselhos regionais | tabelas de alíquotas, Anexos do Simples, índices | aulas de contadores no YouTube, cursos | cálculo com alíquota **editável e marcada como estimativa**, relatório com aviso de "não é parecer" |
| **Jurídico** | OAB (Código de Ética, provimento de publicidade), leis no Planalto, CNJ | doutrina, jurisprudência (STF, STJ, tribunais), JusBrasil | tabelas de honorários da OAB, prazos processuais | aulas de advogados, cursos | modelos de peças com campos obrigatórios; o sistema não dá parecer |
| **Beleza e estética** | ANVISA (cosméticos e saneantes), vigilância sanitária municipal, lei que regula a profissão de esteticista (Lei 13.643/2018) | artigos de dermatologia e cosmetologia (PubMed, SciELO) | fichas técnicas e de segurança dos produtos | cursos e aulas de técnicas no YouTube | ficha de anamnese, contraindicações por regra, termo de consentimento, agenda |
| **Alimentação** | ANVISA (boas práticas: RDC 216/2004; rotulagem nutricional: RDC 429/2020 e IN 75/2020), vigilância sanitária, MAPA (produtos de origem animal) | publicações técnicas de segurança de alimentos | TACO/TBCA (nutrientes), preços de insumos | canais de cozinha para vender, cursos | ficha técnica, custo e preço de venda, rótulo nutricional, validade |
| **Educação** | MEC, BNCC, LDB, normas das secretarias de Educação | literatura de educação, publicações do INEP | Censo Escolar, SAEB | aulas de professores, canais de didática | plano de aula alinhado à BNCC, relatório de aluno, correção por rubrica |
| **Imobiliário** | COFECI e CRECI, Lei do Inquilinato (8.245/1991), Código Civil, cartórios | publicações jurídicas da área | índices de reajuste (IGP-M, IPCA) | cursos de corretor, aulas | contrato com cláusulas obrigatórias, laudo de vistoria, cálculo de reajuste |
| **Agro** | MAPA, receituário agronômico (CONFEA/CREA), legislação de agrotóxicos | Embrapa, artigos agronômicos | zoneamento agrícola (ZARC), cotações (CEPEA) | manuais de fabricantes de insumos, canais do agro | recomendação por regra com a responsabilidade do agrônomo; cálculo de dose e de custo |
| **Comércio, MEI e e-commerce** | Código de Defesa do Consumidor, Receita (MEI, nota fiscal), regras de marketplaces | Sebrae (guias) | tabelas de impostos, de fretes e de tarifas | canais de empreendedorismo | precificação, cálculo de margem, nota, política de troca |

**Família nova:** acrescente uma linha com as 5 camadas antes de começar a Fase 2.
