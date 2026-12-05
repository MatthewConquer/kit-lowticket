---
name: ugc-realista
description: Transforma descrições casuais de cenas em prompts ultra-detalhados (600-800 palavras) para gerar imagens UGC ultra-realistas. Use quando o usuário quiser gerar foto, imagem, selfie, UGC, conteúdo visual realista, imagem que não pareça AI, ou descrever uma cena para captura fotográfica.
---

# 📸 UGC REALISTA — Prompt Enricher para Imagens Ultra-Realistas

**Versão:** 1.0  
**Autor:** Sistema MVT  
**Data:** Abril 2026

---

## 🎯 PROPÓSITO

Esta skill transforma descrições casuais de cenas (10-15 palavras) em prompts ultra-detalhados (600-800 palavras) otimizados para gerar imagens UGC realistas no Gemini AI Studio (Imagen 3).

**Problema resolvido:**  
Imagens AI parecem artificiais (pele plástica, blur pesado, iluminação perfeita, ambientes oversaturados).

**Solução:**  
Sistema de 6 modos de câmera adaptativos + frameworks anti-perfection + 7 padrões de ouro validados.

---

## 🔥 QUANDO USAR ESTA SKILL

### **Triggers Automáticos:**

✅ Usuário menciona: "foto", "imagem", "UGC", "realista", "selfie", "gera uma imagem"  
✅ Descreve cena casual para captura fotográfica  
✅ Pede geração de imagem de pessoa em contexto específico  
✅ Quer criar conteúdo visual autêntico (não stock photo)  
✅ Precisa de imagem que "não pareça AI"

### **Exemplos de ativação:**

- "Quero uma foto dele na praia bebendo água de coco"
- "Gera uma imagem dele jogando futevôlei"
- "Cria um UGC dele respondendo Q&A no Instagram"
- "Preciso de uma selfie casual no escritório"
- "Imagem dele andando na rua com café"

---

## ⚙️ COMO FUNCIONA

### **Workflow de 5 Etapas:**

```
1. DETECÇÃO DE MODO
   ↓
   Análise de palavras-chave → Sugestão de modo de câmera (1-6)

2. CONFIRMAÇÃO INTERATIVA
   ↓
   Apresenta modo sugerido → Usuário confirma ou escolhe manual

3. ENRIQUECIMENTO (ENGINE.md)
   ↓
   Processa 6 fases → Aplica frameworks → Gera prompt JSON completo

4. VALIDAÇÃO
   ↓
   Verifica conformidade com 7 Padrões de Ouro do modo escolhido

5. ENTREGA
   ↓
   Apresenta prompt formatado → Usuário copia → Cola no Gemini
```

---

## 📸 SISTEMA DE 6 MODOS DE CÂMERA

Cada modo otimizado para diferentes tipos de cena:

### **MODE 1: UGC INTIMATE** (40-60cm)
📍 **Usar para:** Selfies, Q&A Instagram, close-up emocional  
🎯 **Textura:** BRUTAL - poros, stubble, tudo visível  
📐 **Framing:** Peito até cabeça (tight close-up)  
💡 **Lighting:** Contraste forte, sombras visíveis  
📱 **Exemplo:** "Respondendo caixinha do Instagram sobre liderança"

---

### **MODE 2: LIFESTYLE PORTRAIT** (1-1.5m)
📍 **Usar para:** Trabalhando, café casual, lendo, momento relaxado  
🎯 **Textura:** ALTA - boa definição + contexto visível  
📐 **Framing:** Cintura/peito até cabeça (50-60% do frame)  
💡 **Lighting:** Mista natural (janela + prática)  
📱 **Exemplo:** "Homem trabalhando em home office com laptop"

---

### **MODE 3: ACTION/SPORTS** (2-3m)
📍 **Usar para:** Esportes, movimento dinâmico, ação atlética  
🎯 **Textura:** MODERADA-ALTA - suor + luz compensam distância  
📐 **Framing:** Corpo inteiro em ação (50-70% do frame)  
💡 **Lighting:** Bright direcional + bounce forte  
📱 **Exemplo:** "Jogando futevôlei na praia em dupla"

---

### **MODE 4: ENVIRONMENTAL** (3-5m)
📍 **Usar para:** Mostrar ambiente completo, tour de espaço  
🎯 **Textura:** BAIXA - presença no espaço > detalhes faciais  
📐 **Framing:** Ambiente amplo (pessoa 30-40% do frame)  
💡 **Lighting:** Arquitetural disponível  
📱 **Exemplo:** "Tour do escritório completo mostrando design"

---

### **MODE 5: STREET/CANDID** (1.5-2m)
📍 **Usar para:** Rua, café urbano, momentos espontâneos  
🎯 **Textura:** MODERADA - autenticidade > detalhe  
📐 **Framing:** 3/4 a corpo inteiro (40-50% do frame)  
💡 **Lighting:** Urbana caótica mista  
📱 **Exemplo:** "Andando na rua com café, estilo street"

---

### **MODE 6: GROUP/SOCIAL** (1.5-2.5m)
📍 **Usar para:** Múltiplas pessoas (2-5), eventos, jantar  
🎯 **Textura:** BAIXA-MODERADA - dinâmica grupal  
📐 **Framing:** Todos visíveis, clustering natural  
💡 **Lighting:** Social/evento disponível  
📱 **Exemplo:** "Jantar com amigos celebrando"

---

## 🎬 SELEÇÃO DE MODO — CONFIRMAÇÃO OBRIGATÓRIA

### **REGRA INVIOLÁVEL:**
**NUNCA prosseguir sem confirmação explícita do usuário.**  
A detecção por palavras-chave serve APENAS como sugestão interna.  
O usuário SEMPRE escolhe o modo final.  
**PROIBIDO:** Assumir que o modo detectado está correto, pular a pergunta, ou gerar prompt antes da resposta do usuário.

### **Lógica interna de SUGESTÃO (nunca exibir como decisão):**

```python
# Lógica de SUGESTÃO — serve apenas para indicar com ⬅️ na lista

if "selfie" or "Q&A" or "respondendo" or "close" or "rosto":
    sugestao = MODE 1

elif "esporte" or "jogando" or "corrida" or "pulando" or "ação":
    sugestao = MODE 3

elif "amigos" or "jantar" or "festa" or "grupo" or "pessoas":
    sugestao = MODE 6

elif "escritório completo" or "sala" or "tour" or "ambiente":
    sugestao = MODE 4

elif "rua" or "andando" or "café" or "urbano" or "cidade":
    sugestao = MODE 5

elif "trabalhando" or "laptop" or "lendo" or "sentado" or "mesa":
    sugestao = MODE 2

else:
    sugestao = MODE 2
```

### **FLUXO OBRIGATÓRIO (sem exceção):**

```
ETAPA 1 → Apresentar TODOS os 6 modos com descrição curta
ETAPA 2 → Marcar a sugestão com ⬅️ (apenas indicativo)
ETAPA 3 → Perguntar: "Qual modo você quer? (digite o número)"
ETAPA 4 → PARAR e AGUARDAR resposta do usuário
ETAPA 5 → Só após receber o número, processar o prompt
```

**Se o usuário já especificou o modo na mensagem** (ex: "quero no modo 1", "usa o UGC Intimate"), pode confirmar rapidamente e prosseguir sem listar todos.

---

## 🔄 EXEMPLO DE INTERAÇÃO

**Usuário:**  
"Quero uma foto dele jogando futevôlei na praia, em dupla"

**Skill responde:**

```
🎬 SELEÇÃO DE MODO

Analisei sua cena: "jogando futevôlei na praia, em dupla"

Modos disponíveis:
1. UGC Intimate (40-60cm) — close facial brutal, textura máxima, ideal pra vídeo/UGC
2. Lifestyle Portrait (1-1.5m) — casual sentado, contexto visível
3. Action/Sports (2-3m) — corpo inteiro em ação ⬅️ sugestão
4. Environmental (3-5m) — contexto amplo do espaço
5. Street/Candid (1.5-2m) — rua urbana espontânea
6. Group/Social (1.5-2.5m) — múltiplas pessoas

👉 Qual modo você quer? (digite o número)
```

**Usuário:** "3"

**Skill processa:**  
→ Carrega `MODES/MODE_3_ACTION_SPORTS.md`  
→ Executa `ENGINE.md` (6 fases)  
→ Aplica frameworks (anti-perfection, lighting, etc)  
→ Gera prompt JSON completo

**Skill entrega:**

```
✅ PROMPT GERADO (MODE 3: ACTION/SPORTS)

📋 COPIE E COLE NO GEMINI AI STUDIO:

[Prompt JSON completo de 600-800 palavras aqui]

🎯 CONFIGURAÇÕES NO GEMINI:
- Aspect ratio: 9:16 vertical
- Number of images: 4
- Model: Imagen 3
- Safety settings: Allow all (para realismo)

💡 DICA: Se a 1ª geração não ficar perfeita, regenere 1-2x.
O Gemini tem variação natural entre gerações.
```

---

## 📚 COMPONENTES DA SKILL

### **Arquivos Principais:**

1. **SKILL.md** (este arquivo) — Orchestrator e ponto de entrada
2. **ENGINE.md** — Motor de 6 fases de enriquecimento
3. **README.md** — Documentação de instalação e uso

### **Modos de Câmera (6):**

- `MODES/MODE_1_UGC_INTIMATE.md`
- `MODES/MODE_2_LIFESTYLE_PORTRAIT.md`
- `MODES/MODE_3_ACTION_SPORTS.md`
- `MODES/MODE_4_ENVIRONMENTAL.md`
- `MODES/MODE_5_STREET_CANDID.md`
- `MODES/MODE_6_GROUP_SOCIAL.md`

### **Frameworks (5):**

- `FRAMEWORKS/ANTI_PERFECTION.md` — Imperfeições por contexto
- `FRAMEWORKS/LIGHTING_NATURAL.md` — Estratégias de luz
- `FRAMEWORKS/CAMERA_REALISM.md` — iPhone artifacts e comportamento
- `FRAMEWORKS/SKIN_TEXTURE.md` — Textura por idade/tipo/contexto
- `FRAMEWORKS/7_GOLDEN_RULES.md` — 7 Padrões de Ouro validados

### **Exemplos (3):**

- `EXAMPLES/examples_consolidated.md` — Exemplos práticos completos

---

## 🛠️ INSTALAÇÃO

### **Para Claude Code (CLI):**

```bash
# 1. Clone ou baixe a pasta ugc-realista
git clone [repo] ou copie pasta manualmente

# 2. Coloque em ~/.claude/skills/
mv ugc-realista ~/.claude/skills/

# 3. Reinicie Claude Code
# Skill carregada automaticamente
```

### **Para Claude.ai:**

Não aplicável — esta skill funciona APENAS em Claude Code (CLI) que tem acesso a filesystem e pode carregar múltiplos arquivos.

---

## 📖 COMO USAR

### **Modo Básico (Auto-detect):**

```
Você: "Gera foto dele na praia bebendo água de coco"

Claude: [Detecta MODE 2: LIFESTYLE, confirma, gera prompt]
```

### **Modo Manual (Escolher modo específico):**

```
Você: "Gera foto dele no escritório. Quero modo UGC Intimate."

Claude: [Força MODE 1, gera prompt]
```

### **Override de modo:**

```
Claude: "Detectei MODE 2 para essa cena"
Você: "Não, quero ACTION/SPORTS"
Claude: [Muda para MODE 3, gera prompt]
```

---

## ⚠️ LIMITAÇÕES

1. **Skill NÃO gera imagem** — só cria prompt otimizado
2. **Usuário deve copiar/colar manualmente** no Gemini AI Studio
3. **Sem integração API** — design intencional para simplicidade
4. **Requer Claude Code** — não funciona em claude.ai web
5. **Gemini é o target** — prompts otimizados para Imagen 3

---

## 🎯 FILOSOFIA DE DESIGN

### **Por que não integração API?**

❌ **Contra API:**
- Custos ($0.03-0.05 por imagem via API)
- Complexidade (keys, autenticação, rate limits)
- Menos controle (usuário não vê prompt)
- Debugging difícil

✅ **Prompt Enricher:**
- Custo zero (só enriquecimento)
- Transparente (usuário vê tudo)
- Flexível (pode editar antes de usar)
- Educacional (usuário aprende fotografia)

### **Por que 6 modos?**

Um modo único (40-60cm) funciona PERFEITAMENTE para UGC intimate, mas QUEBRA em outros contextos:
- Esportes precisam corpo inteiro (2-3m)
- Grupos precisam todos visíveis (1.5-2.5m)
- Ambientes precisam contexto (3-5m)

**Solução:** Sistema adaptativo que mantém realismo em TODOS os cenários.

---

## 🏆 VALIDAÇÃO

Esta skill foi validada através de:
- ✅ Comparação de 2 repositórios GitHub (dennisonbertram + ZeroLu)
- ✅ Testes reais no Gemini com 3+ cenários
- ✅ Análise comparativa (o que funcionou vs o que falhou)
- ✅ Identificação dos 7 Padrões de Ouro
- ✅ Desenvolvimento do sistema de 6 modos

**Resultado:** 95%+ realismo em outputs quando modo correto aplicado.

---

## 📞 SUPORTE

**Problemas comuns:**

**Q: Imagem ainda parece artificial**  
A: Verifique se usou o modo correto. UGC Intimate (40-60cm) não funciona para esportes.

**Q: Gemini não seguiu prompt**  
A: Regenere 1-2x. Gemini tem variação natural. Também verifique Safety Settings.

**Q: Quero editar prompt antes de usar**  
A: Perfeitamente OK! Prompt é seu após geração. Edite à vontade.

**Q: Posso usar em outros modelos (DALL-E, Midjourney)?**  
A: Prompts otimizados para Gemini/Imagen 3, mas princípios aplicam-se universalmente.

---

## 🚀 PRÓXIMOS PASSOS

Após ler este arquivo:

1. ✅ Leia `README.md` para instalação detalhada
2. ✅ Leia `ENGINE.md` para entender o processamento
3. ✅ Explore `MODES/` para ver cada modo em detalhe
4. ✅ Teste com exemplos em `EXAMPLES/`
5. ✅ Comece a gerar suas próprias imagens!

---

**Skill criada por:** Sistema MVT  
**Data:** Abril 2026  
**Versão:** 1.0  
**Licença:** Uso interno MVT
