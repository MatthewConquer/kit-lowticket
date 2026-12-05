# ⚙️ ENGINE — Motor de 6 Fases de Enriquecimento

**Motor que transforma input casual (10-15 palavras) em prompt ultra-detalhado (600-800 palavras)**

---

## 🎯 VISÃO GERAL

### **Input:**
```
"Homem jogando futevôlei na praia, em dupla"
```

### **Output:**
```json
{
  "CRITICAL_REALISM_INSTRUCTION": "...",
  "MODE": "ACTION/SPORTS",
  "scenario": "...",
  "camera_setup": {...},
  "composition": {...},
  "depth_of_field": {...},
  "lighting": {...},
  "skin_texture": {...},
  "technical_imperfection": {...},
  "style_override": "..."
}
```

**Processo:** 6 fases sequenciais + aplicação de frameworks

---

## 📊 PIPELINE DE PROCESSAMENTO

```
INPUT CASUAL
    ↓
FASE 1: Context Extraction
    ↓
FASE 2: Anti-Perfection Application
    ↓
FASE 3: Natural Lighting Strategy
    ↓
FASE 4: Camera Realism & Artifacts
    ↓
FASE 5: Background Legibility
    ↓
FASE 6: Reality Artifacts Injection
    ↓
VALIDAÇÃO vs 7 Golden Rules
    ↓
OUTPUT JSON COMPLETO
```

---

## 🔍 FASE 1: CONTEXT EXTRACTION

**Objetivo:** Extrair informações estruturadas da descrição casual

### **Elementos Extraídos:**

```json
{
  "subject": {
    "person": "Homem",
    "age_estimate": "35-45 (inferido de 'homem maduro' ou contexto)",
    "activity": "jogando futevôlei",
    "posture": "mid-air jump, athletic stance"
  },
  
  "location": {
    "primary": "praia",
    "specific": "quadra de futevôlei na areia",
    "context": "oceano ao fundo, rede visível"
  },
  
  "time": {
    "day_period": "tarde (inferido de atividade esportiva)",
    "hour_estimate": "16h-17h (luz adequada pra esporte)",
    "season": "verão (praia + esporte)"
  },
  
  "weather": {
    "condition": "céu claro (ideal pra esporte)",
    "wind": "brisa leve do mar",
    "temperature": "quente (praia + tarde)"
  },
  
  "device": {
    "camera": "iPhone 14 Pro (assumido - padrão UGC)",
    "distance": "2-3m (MODE 3: ACTION/SPORTS)",
    "held_by": "amigo na beira da quadra"
  },
  
  "companions": {
    "present": true,
    "count": 1,
    "role": "parceiro de dupla",
    "visibility": "visível no frame, posição estratégica"
  }
}
```

### **Lógica de Inferência:**

- **Se não especificado período do dia:** Infere baseado em atividade
  - Esporte outdoor → tarde (melhor luz)
  - Escritório → manhã/tarde (horário comercial)
  - Bar/restaurante → noite
  
- **Se não especificado idade:** Infere de contexto
  - "Homem" → 35-45 (padrão)
  - "Jovem" → 20-30
  - "Executivo" → 40-55

- **Se não especificado dispositivo:** Sempre iPhone (padrão UGC)

---

## 🎨 FASE 2: ANTI-PERFECTION APPLICATION

**Objetivo:** Aplicar imperfeições autênticas baseadas no contexto

### **Consulta Framework:**
```
Carrega: FRAMEWORKS/ANTI_PERFECTION.md
Seção: [contexto específico]
```

### **Por Contexto de Cena:**

#### **BEACH/OUTDOOR SPORTS:**
```json
{
  "skin_imperfections": [
    "heavy perspiration/sweat on forehead, chest, shoulders",
    "flushed red skin from athletic effort",
    "sand particles stuck to sweaty skin on legs, feet, arms",
    "natural athletic sunburn/tan visible",
    "salt residue from ocean spray"
  ],
  
  "environmental_texture": [
    "windswept hair slightly messy",
    "sand divots and footprints in court",
    "sand spray particles in air from movement"
  ],
  
  "clothing_wear": [
    "athletic shorts sitting naturally, fabric movement visible",
    "possible wet patches from sweat"
  ]
}
```

#### **OFFICE/INDOOR:**
```json
{
  "skin_imperfections": [
    "visible pores across face",
    "stubble texture (1-2 day growth)",
    "slight oil sheen on T-zone",
    "fine lines at eye corners",
    "natural complexion variation"
  ],
  
  "environmental_texture": [
    "coffee stains on desk",
    "slightly wrinkled shirt from sitting",
    "papers/books casually stacked (not perfect)"
  ],
  
  "office_reality": [
    "slight bags under eyes (realistic work)",
    "desk items naturally arranged (not staged)"
  ]
}
```

### **Regras de Aplicação:**

1. **Quantidade por modo:**
   - MODE 1 (40-60cm): 5-8 elementos (brutal proximidade)
   - MODE 2 (1-1.5m): 4-6 elementos (alta visibilidade)
   - MODE 3 (2-3m): 4-5 elementos (compensado por contexto)
   - MODE 4-6 (3-5m): 2-3 elementos (foco não é texture)

2. **Contexto é rei:**
   - Beach → sand, salt, sun
   - Office → coffee, papers, natural wear
   - Street → urban grime, movement blur

3. **NUNCA perfeição:**
   - Pele sempre tem textura
   - Ambiente sempre tem desordem natural
   - Lighting sempre tem discord de temperatura

---

## 💡 FASE 3: NATURAL LIGHTING STRATEGY

**Objetivo:** Definir iluminação natural baseada em local + hora

### **Consulta Framework:**
```
Carrega: FRAMEWORKS/LIGHTING_NATURAL.md
Seção: [location + time_of_day]
```

### **Fórmula Universal:**

**REGRA DE OURO:** SEMPRE mixar 2-4 temperaturas de cor

```json
{
  "lighting_sources": [
    {
      "primary": "[fonte principal]",
      "temp": "[temperatura K]",
      "direction": "[ângulo/posição]",
      "quality": "[hard/soft]"
    },
    {
      "secondary": "[bounce/fill]",
      "temp": "[diferente de primary]",
      "direction": "[oposta/complementar]",
      "quality": "[soft fill]"
    },
    {
      "tertiary": "[ambiente/accent]",
      "temp": "[terceira temperatura]",
      "quality": "[ambient/sparkle]"
    }
  ],
  
  "COLOR_TEMP_DISCORD": "CRITICAL - mix creates natural dimension",
  "MINIMUM_DIFFERENCE": "2000K+ entre primary e secondary"
}
```

### **Exemplos por Contexto:**

#### **BEACH AFTERNOON (MODE 3):**
```json
{
  "primary": {
    "source": "direct bright sunlight",
    "temp": "5500K daylight",
    "direction": "side-back 45-degree",
    "creates": "rim light, muscle definition"
  },
  "secondary": {
    "source": "white sand reflection (VERY STRONG)",
    "temp": "6000K cool bounce",
    "direction": "upward fill from sand",
    "creates": "fills shadows, reduces contrast"
  },
  "tertiary": {
    "source": "ocean water reflection",
    "temp": "6500K cool sparkle",
    "creates": "background shimmer, atmosphere"
  }
}
```

#### **OFFICE MORNING (MODE 2):**
```json
{
  "primary": {
    "source": "large window with soft daylight",
    "temp": "6500K cool",
    "direction": "45-degree side creating modeling",
    "creates": "strong directional, dimensional shadows"
  },
  "secondary": {
    "source": "warm desk lamp",
    "temp": "2700K tungsten",
    "direction": "opposite creating rim separation",
    "creates": "warm hair glow, shoulder separation"
  },
  "tertiary": {
    "source": "neutral ceiling light",
    "temp": "4000K",
    "creates": "subtle fill preventing deep blacks"
  }
}
```

### **Validação de Lighting:**

✅ **PASSAR:**
- Mínimo 2 fontes com temperaturas diferentes
- Diferença de 2000K+ entre principal e secundária
- Sombras visíveis mas não deep black
- Color discord criando dimensão

❌ **FALHAR:**
- Fonte única de luz
- Mesma temperatura em todas as fontes
- "Soft even lighting" sem direção
- Flat sem sombras

---

## 📱 FASE 4: CAMERA REALISM & ARTIFACTS

**Objetivo:** Aplicar comportamento e artifacts de iPhone real

### **Consulta Framework:**
```
Carrega: FRAMEWORKS/CAMERA_REALISM.md
Seção: [device + mode]
```

### **Especificações por Modo:**

#### **MODE 1-2 (Portrait Mode):**
```json
{
  "device": "iPhone 14 Pro Portrait Mode",
  "lens": "26mm equivalent",
  "aperture_simulation": "f/2.2 computational",
  
  "depth_artifacts": [
    "neural network edge halos around hair",
    "slight bokeh mistakes at complex edges",
    "computational depth NOT professional circular bokeh"
  ],
  
  "technical_artifacts": [
    "12-15% natural vignetting",
    "mild chromatic aberration (dark vs bright edges)",
    "slight barrel softness at frame edges",
    "possible tiny dust spots in light"
  ]
}
```

#### **MODE 3 (Action Mode):**
```json
{
  "device": "iPhone 14 Pro Action Mode",
  "lens": "26mm or 13mm ultrawide",
  "shutter": "1/800s to 1/1000s (fast freeze)",
  
  "action_artifacts": [
    "slight rolling shutter if extreme motion",
    "Action Mode stabilization crop (subtle edge)",
    "motion blur ONLY on ball/equipment (speed indicator)"
  ],
  
  "technical_artifacts": [
    "higher ISO (640-800) = visible grain",
    "fast shutter + bright light = crisp sharp",
    "natural sports photo grain texture"
  ]
}
```

### **ISO & Grain por Contexto:**

```python
def calculate_iso(mode, location, time):
    base_iso = {
        "outdoor_bright": 200,
        "outdoor_shade": 400,
        "indoor_window": 640,
        "indoor_mixed": 800,
        "indoor_dim": 1600
    }
    
    mode_multiplier = {
        1: 1.0,  # UGC Intimate
        2: 1.2,  # Lifestyle
        3: 1.5,  # Action (fast shutter needs more ISO)
        4: 1.5,  # Environmental (wider scene)
        5: 1.2,  # Street
        6: 1.8   # Group (often dim events)
    }
    
    return base_iso[location] * mode_multiplier[mode]
```

**Resultado:** Grain visível = autenticidade

---

## 🌆 FASE 5: BACKGROUND LEGIBILITY

**Objetivo:** Background soft MAS legível (não heavy blur)

### **Princípio Core:**

❌ **ERRADO:** Heavy bokeh blur, fundo irreconhecível  
✅ **CERTO:** Soft dreamy mas elementos identificáveis

### **Por Modo:**

#### **MODE 1-2 (Close proximity):**
```json
{
  "background_strategy": "clearly soft but readable",
  "examples": [
    "bookshelf: spines blurred but titles partially visible",
    "window: view soft but outdoor elements identifiable",
    "desk items: shape recognizable, texture soft"
  ],
  "avoid": "professional circular bokeh, complete blur"
}
```

#### **MODE 3 (Action):**
```json
{
  "background_strategy": "soft but context-providing",
  "examples": [
    "ocean: waves visible with texture, horizon clear",
    "net: clearly identifiable as futevôlei net",
    "beachgoers: blurred but recognizable as people"
  ],
  "maintain": "beach sports context obvious"
}
```

### **Técnica de Descrição:**

**Template:**
```
"[element] visible and [identifiable/readable] but soft focus, 
 NOT heavy blur - iPhone Portrait Mode computational depth 
 with slight neural network artifacts"
```

**Exemplos:**
- ✅ "bookshelf with readable spines but soft detail"
- ✅ "ocean waves visible with white caps, soft but clear"
- ❌ "heavily blurred background"
- ❌ "bokeh blur with circular shapes"

---

## 🎯 FASE 6: REALITY ARTIFACTS INJECTION

**Objetivo:** Injetar 4-6 artifacts de realidade sempre presentes

### **Artifacts Obrigatórios (TODO prompt):**

```json
{
  "reality_artifacts": [
    {
      "artifact": "ISO grain",
      "visibility": "visible in shadows and midtones",
      "iso_level": "[calculado na Fase 4]",
      "effect": "organic texture throughout image"
    },
    {
      "artifact": "vignetting",
      "amount": "12-15% natural light falloff",
      "location": "frame corners",
      "effect": "draws eye to center, authentic lens"
    },
    {
      "artifact": "chromatic aberration",
      "location": "high contrast edges (dark vs bright)",
      "visibility": "slight color fringing",
      "effect": "optical authenticity"
    },
    {
      "artifact": "lens softness",
      "location": "extreme frame edges",
      "type": "mild barrel distortion",
      "effect": "non-perfect optics"
    }
  ],
  
  "optional_artifacts": [
    {
      "artifact": "dust spots",
      "trigger": "bright backlight or window",
      "visibility": "tiny diffractions in light",
      "effect": "lived-in camera"
    },
    {
      "artifact": "JPEG compression",
      "location": "shadow detail and gradients",
      "visibility": "subtle micro-artifacts",
      "effect": "compressed file reality"
    }
  ]
}
```

### **Quantidade por Modo:**

- **MODE 1-2:** 4-5 artifacts (intimate = mais visível)
- **MODE 3:** 5-6 artifacts (action = mais imperfeição)
- **MODE 4-6:** 4 artifacts (foco não é técnico)

### **Descrição em Prompt:**

**Seção dedicada:**
```json
{
  "technical_imperfection_signature": {
    "iso": "ISO [valor] - [grain description]",
    "grain_visibility": "[onde aparece]",
    "compression": "subtle JPEG artifacts in [location]",
    "vignetting": "12-15% natural falloff at corners",
    "chromatic_aberration": "slight fringing at [edges]",
    "lens_artifacts": "[specific to mode]"
  }
}
```

---

## ✅ VALIDAÇÃO vs 7 GOLDEN RULES

**Após as 6 fases, validar contra os padrões de ouro do modo escolhido:**

### **Checklist Universal:**

```python
def validate_prompt(prompt_json, mode):
    rules_by_mode = {
        1: [  # UGC INTIMATE
            "distance_40_60cm",
            "framing_tight_chest_to_head",
            "depth_face_only_sharp",
            "lighting_contrast_strong",
            "skin_texture_brutal",
            "grain_visible",
            "energy_casual"
        ],
        3: [  # ACTION/SPORTS
            "distance_2_3m",
            "framing_full_body_action",
            "depth_subject_sharp_background_soft",
            "lighting_bright_directional",
            "skin_texture_athletic_sweat",
            "grain_action_high",
            "energy_competitive"
        ],
        # ... outros modos
    }
    
    for rule in rules_by_mode[mode]:
        if not check_rule(prompt_json, rule):
            return {"valid": False, "failed_rule": rule}
    
    return {"valid": True}
```

### **Se Falha Validação:**

1. Identificar regra quebrada
2. Ajustar seção relevante do prompt
3. Re-validar
4. Repetir até passar

---

## 📤 OUTPUT FINAL

### **Estrutura JSON Completa:**

```json
{
  "CRITICAL_REALISM_INSTRUCTION": "[visão geral do que DEVE parecer]",
  "CRITICAL_FORMAT_INSTRUCTION": "9:16 vertical portrait ONLY",
  "MODE": "[modo escolhido]",
  
  "scenario": "[descrição da cena completa]",
  
  "camera_setup": {
    "CRITICAL_DISTANCE": "[distância do modo]",
    "device": "iPhone 14 Pro [variant]",
    "lens": "[mm equivalent]",
    "angle": "[perspectiva]",
    "shooting_mode": "[Portrait/Action/Standard]"
  },
  
  "composition": {
    "aspect_ratio": "9:16 vertical portrait - MANDATORY",
    "framing": "[específico do modo]",
    "subject_dominance": "[% do frame]"
  },
  
  "depth_of_field": {
    "sharp_zone": "[o que fica sharp]",
    "soft_transition": "[transição]",
    "background": "[como background se comporta]"
  },
  
  "lighting": {
    "[sources array da Fase 3]",
    "COLOR_TEMP_DISCORD": "CRITICAL - [mix description]",
    "shadow_characteristics": "[descrição]"
  },
  
  "skin_texture_[context]": {
    "CRITICAL_detail_level": "[baseado no modo]",
    "[context]_specific_texture": [
      "[elementos da Fase 2]"
    ]
  },
  
  "posture_and_energy": {
    "[específico da cena]"
  },
  
  "[environment]_background": {
    "[elementos do contexto com legibilidade da Fase 5]"
  },
  
  "technical_imperfection_signature": {
    "[artifacts da Fase 6]"
  },
  
  "CRITICAL_AVOIDANCE": [
    "[o que NUNCA fazer neste modo]"
  ],
  
  "style_override": "[parágrafo final de 200-300 palavras sintetizando TUDO]",
  
  "FINAL_FORMAT_ENFORCEMENT": "9:16 vertical portrait. 1080x1920. Reject landscape."
}
```

---

## 🎛️ PARÂMETROS AJUSTÁVEIS

### **Por Modo:**

| Parâmetro | MODE 1 | MODE 2 | MODE 3 | MODE 4-6 |
|-----------|--------|--------|--------|----------|
| Distance | 40-60cm | 1-1.5m | 2-3m | 1.5-5m |
| Subject Fill | 70-80% | 50-60% | 60-70% | 30-50% |
| Skin Detail | BRUTAL | HIGH | MOD-HIGH | LOW-MOD |
| Depth | Very Shallow | Shallow | Moderate | Deep |
| ISO Range | 400-800 | 640-1000 | 640-800 | 800-1600 |
| Grain | Moderate | Moderate | High | High |

---

## 🚀 EXECUÇÃO

Quando skill é acionada:

```python
def execute_engine(user_input, selected_mode):
    # FASE 1
    context = extract_context(user_input)
    
    # FASE 2
    imperfections = apply_anti_perfection(context, selected_mode)
    
    # FASE 3
    lighting = define_lighting(context.location, context.time)
    
    # FASE 4
    camera = apply_camera_realism(selected_mode, context)
    
    # FASE 5
    background = define_background_legibility(selected_mode, context)
    
    # FASE 6
    artifacts = inject_reality_artifacts(selected_mode, camera.iso)
    
    # COMPILE
    prompt_json = compile_json(
        context, imperfections, lighting, 
        camera, background, artifacts, selected_mode
    )
    
    # VALIDATE
    validation = validate_vs_golden_rules(prompt_json, selected_mode)
    
    if not validation.valid:
        prompt_json = fix_rule(prompt_json, validation.failed_rule)
    
    return format_for_output(prompt_json)
```

---

**Motor de 6 fases concluído.**  
**Próximo:** Carregar modo específico e gerar prompt.
