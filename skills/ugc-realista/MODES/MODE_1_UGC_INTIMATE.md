# 📱 MODE 1: UGC INTIMATE (40-60cm)

**O modo MAIS realista para close-ups faciais e selfies**

---

## 🎯 QUANDO USAR

### **Casos de Uso Ideais:**

✅ Selfies e self-portraits  
✅ Respondendo Q&A do Instagram  
✅ Close-up emocional ou conversacional  
✅ Mostrando produto na mão (unboxing style)  
✅ Momentos íntimos/pessoais  
✅ Foco total no rosto e expressão  
✅ Tutorial facial (maquiagem, skincare)  
✅ Reação ou emoção capturada

### **Palavras-chave de Detecção:**

- "selfie"
- "Q&A"
- "respondendo pergunta"
- "caixinha Instagram"
- "close no rosto"
- "expressão"
- "reação"
- "produto na mão"

---

## ⚙️ ESPECIFICAÇÕES TÉCNICAS

### **Camera Setup:**
```json
{
  "CRITICAL_DISTANCE": "40-60cm (arm's length or friend VERY close)",
  "device": "iPhone 14 Pro front camera OR main camera at intimate distance",
  "lens": "26mm equivalent (main) or front camera native",
  "angle": "eye level or slightly above, intimate conversational",
  "shooting_mode": "Portrait Mode with computational depth"
}
```

### **Composition:**
```json
{
  "aspect_ratio": "9:16 vertical portrait - MANDATORY (Instagram Stories/Reels)",
  "framing": "TIGHT close-up - chest to top of head",
  "subject_dominance": "fills 70-80% of frame",
  "headroom": "minimal, intimate crop",
  "background": "secondary context only, clearly visible but supporting role"
}
```

### **Depth of Field:**
```json
{
  "sharp_zone": "face and eyes ONLY - critical tack sharp focus",
  "soft_transition": "shoulders begin gentle softness",
  "background": "clearly soft but readable - iPhone Portrait Mode computational depth with neural network artifacts",
  "bokeh_type": "iPhone characteristic - NOT professional circular bokeh, slight edge halos around hair"
}
```

### **Lighting Strategy:**
```json
{
  "contrast": "strong directional light creating visible shadows",
  "ideal_indoor": {
    "primary": "window light 6500K from 45-degree angle",
    "secondary": "warm desk/practical lamp 2700K creating rim light",
    "ambient": "neutral ceiling 4000K subtle fill"
  },
  "ideal_outdoor": {
    "primary": "golden hour sun 3200K at low angle",
    "secondary": "cool sand/pavement bounce 4500K from below",
    "ambient": "sky fill 6000K"
  },
  "CRITICAL_RULE": "ALWAYS mix 2-4 color temperatures - never single source",
  "avoid": "flat even lighting without dimensional shadows"
}
```

### **Skin Texture Revelation:**
```json
{
  "detail_level": "BRUTAL - proximity (40-60cm) reveals EVERYTHING",
  
  "required_visible_elements": [
    "individual pores clearly visible across nose bridge, cheeks, forehead",
    "stubble texture with individual hairs visible (if applicable)",
    "fine lines and wrinkles at eye corners",
    "natural oil sheen on T-zone catching light",
    "slight color variation - more pink on cheeks and nose",
    "natural lip texture with slight dryness (no gloss)",
    "all natural imperfections - NO airbrushing, NO smoothing"
  ],
  
  "age_specific": {
    "30s": "moderate fine lines, slight under-eye texture",
    "40s": "pronounced crow's feet, forehead lines visible",
    "50s+": "deeper expression lines, jowl texture, neck visible"
  }
}
```

### **Technical Parameters:**
```json
{
  "iso_range": {
    "indoor": "640-800 (mixed light)",
    "outdoor_bright": "200-400 (full sun)",
    "outdoor_shade": "400-640 (golden hour)"
  },
  
  "grain_visibility": "moderate - visible in shadows and midtones, adds intimacy",
  
  "artifacts": [
    "12-15% vignetting at frame corners",
    "slight chromatic aberration at high-contrast edges",
    "Portrait Mode neural network artifacts around hair",
    "mild lens softness at extreme edges",
    "possible tiny dust spots if bright backlight"
  ]
}
```

---

## 🎨 TEMPLATE DE PROMPT

### **Seções Obrigatórias:**

```json
{
  "CRITICAL_REALISM_INSTRUCTION": "This MUST look like a casual iPhone photo taken by a close friend standing 40-60cm away, NOT a professional photographer. Emphasis on intimate proximity revealing brutal skin texture, natural depth of field, and authentic casual moment.",
  
  "CRITICAL_FORMAT_INSTRUCTION": "9:16 vertical portrait ONLY (1080x1920). Instagram Stories format. Reject horizontal. Reject square.",
  
  "MODE": "UGC INTIMATE - Distance 40-60cm, tight facial close-up, brutal texture revelation",
  
  "camera_setup": {
    "CRITICAL_DISTANCE": "40-60cm maximum - arm's length selfie or friend shooting VERY close, absolutely NOT professional distance",
    "device": "iPhone 14 Pro [front camera for selfie OR main camera for friend shooting]",
    "lens": "26mm equivalent or front camera native",
    "perspective": "intimate conversational closeness, you can almost feel the proximity"
  },
  
  "composition": {
    "framing": "TIGHT close-up - chest to top of head, subject fills 70-80% of frame",
    "headroom": "minimal, intimate portrait crop",
    "background_role": "secondary context only, NOT competing for attention"
  },
  
  "depth_of_field_intimate": {
    "CRITICAL_sharp_zone": "face and eyes ONLY - tack sharp critical focus, every pore visible",
    "soft_transition": "shoulders and upper torso begin gentle softness",
    "[background_context]": "clearly soft dreamy blur but still readable - [specific elements visible], iPhone Portrait Mode computational depth with neural network artifacts"
  },
  
  "lighting_[context]": {
    "CRITICAL_contrast_level": "strong directional creating visible dimensional shadows on face",
    
    "sources": [
      {
        "primary": "[main light source]",
        "temp": "[K temperature]",
        "direction": "[angle/position]",
        "creates": "[effect on face]"
      },
      {
        "secondary": "[fill/rim source]",
        "temp": "[different K]",
        "direction": "[complementary angle]",
        "creates": "[separation/dimension]"
      },
      {
        "ambient": "[neutral fill]",
        "temp": "[K]",
        "quality": "[prevents deep blacks]"
      }
    ],
    
    "COLOR_TEMP_DISCORD": "CRITICAL - [temp 1] + [temp 2] = [difference]K discord creating natural indoor/outdoor mixing",
    
    "shadow_characteristics": "soft but visible shadows on [side] of face, under nose, along jawline - NOT flat even"
  },
  
  "skin_texture_brutal_detail": {
    "CRITICAL_detail_level": "proximity (40-60cm) + sharp focus = BRUTAL texture revelation",
    
    "required_visible_elements": [
      "individual pores clearly visible across nose bridge, cheeks, forehead",
      "natural oil sheen on T-zone catching [light] with micro-reflections",
      "stubble texture - individual [color] facial hairs visible",
      "fine lines at outer eye corners (crow's feet) pronounced when smiling",
      "[age-specific lines and texture]",
      "[context-specific texture - sweat, flush, etc]",
      "natural lip texture with slight dryness",
      "visible pore size variation across face zones",
      "NO airbrushing, NO smoothing, NO beauty mode - raw natural skin"
    ]
  },
  
  "posture_and_energy": {
    "body_language": "relaxed, natural [slight lean/angle], NOT stiff upright",
    "expression": "genuine [emotion], [eye contact description], authentic moment",
    "overall_vibe": "friend [showing/telling me] something vs professional being photographed",
    "energy": "[casual/warm/conversational] intimacy"
  },
  
  "[environment]_background_soft": {
    "[element_1]": "[description - soft but readable]",
    "[element_2]": "[description - identifiable but dreamy]",
    "[element_3]": "[description - context providing but not sharp]",
    
    "NOTE": "[environment] provides CONTEXT but face is 80% of visual weight"
  },
  
  "technical_imperfection_intimate": {
    "iso": "ISO [range] - [indoor/outdoor] light, visible grain in shadows",
    "grain_visibility": "[where visible], NOT clean, organic texture",
    "compression": "subtle JPEG micro-artifacts in shadow detail",
    "vignetting": "12-15% natural falloff at frame corners",
    "chromatic_aberration": "slight color fringing where [dark meets bright]",
    "Portrait_Mode_artifacts": "slight edge halos around hair against soft background, neural network processing imperfections typical of iPhone"
  },
  
  "CRITICAL_AVOIDANCE_intimate": [
    "NO 1.5m+ professional photographer distance (kills brutal texture)",
    "NO wide framing showing environment prominently",
    "NO everything-in-focus deep depth of field",
    "NO even soft studio lighting without shadows",
    "NO smooth airbrushed skin",
    "NO perfectly clean noise-free image",
    "NO formal headshot pose",
    "NO professional circular bokeh",
    "NO single color temperature lighting",
    "NO digital UI elements or overlays"
  ],
  
  "style_override": "RAW intimate UGC portrait realism, shot by close friend at 40-60cm proximity capturing genuine [moment/emotion], strong directional [light type] ([K]K) mixing with [secondary light] ([K]K) creating dimensional shadows and [effect], iPhone 14 Pro Portrait Mode at intimate distance revealing BRUTAL skin texture detail (pores, stubble, lines all visible), [background elements] providing soft dreamy context without distraction, tight close-up framing (face fills frame), relaxed [energy] NOT [opposite] — ZERO professional photographer distance, ZERO studio lighting perfection, ZERO smooth skin, ZERO formal headshot feel. This is a real friend capturing a real moment up close.",
  
  "FINAL_FORMAT_ENFORCEMENT": "9:16 vertical portrait. 1080x1920. Instagram Stories format. Reject landscape."
}
```

---

## ✅ VALIDATION CHECKLIST

Antes de entregar prompt, verificar:

- [x] Distância explicitamente 40-60cm (não 1m, não 1.5m)
- [x] Framing tight chest-to-head
- [x] Depth: só rosto sharp, resto soft gradual
- [x] Lighting: 2+ temperaturas mixadas (mínimo 2000K diferença)
- [x] Skin texture: lista de 5-8 elementos visíveis
- [x] Grain: ISO definido, grain explicitamente visível
- [x] Energy: casual relaxed, não formal posed
- [x] Background: soft mas legível (NOT heavy blur)
- [x] Avoidance list: inclui "NO 1.5m+ distance"
- [x] Format enforcement: 9:16 vertical em 3 lugares

---

## 🎯 EXEMPLOS DE CENAS

### **Exemplo 1: Q&A Instagram Office**
**Input:** "Respondendo caixinha do Instagram no escritório"  
**Output elements:**
- Distance: 40-50cm (arm's length front camera)
- Lighting: Window 6500K + desk lamp 2700K
- Skin: Stubble, pores, slight office tiredness
- Background: Bookshelf soft, window soft, desk items
- Energy: Conversational warm

### **Exemplo 2: Product Unboxing**
**Input:** "Mostrando produto nas mãos, facial reaction"  
**Output elements:**
- Distance: 50-60cm (friend close capturing reaction)
- Lighting: Indoor mixed (window + ambient)
- Skin: Excited expression, natural texture
- Background: Living room context soft
- Product: In hands sharp, visible but not overtaking face
- Energy: Genuine excitement

### **Exemplo 3: Golden Hour Selfie**
**Input:** "Selfie ao ar livre golden hour"  
**Output elements:**
- Distance: 40cm (arm's length front camera)
- Lighting: Golden sun 3200K + cool bounce 4500K
- Skin: Warm glow, sun-kissed flush, natural texture
- Background: Outdoor context soft (trees, sky)
- Energy: Relaxed warm outdoor vibe

---

## ⚠️ COMMON MISTAKES

### **❌ ERRO: Distância vaga**
```
"camera_distance": "close proximity"
```
**✅ CORRETO:**
```
"CRITICAL_DISTANCE": "40-60cm maximum - arm's length"
```

### **❌ ERRO: Background blur pesado**
```
"background": "heavily blurred bokeh"
```
**✅ CORRETO:**
```
"background": "clearly soft but readable - bookshelf spines partially visible, window view identifiable but dreamy"
```

### **❌ ERRO: Luz única**
```
"lighting": "soft natural window light"
```
**✅ CORRETO:**
```
"lighting": {
  "primary": "window 6500K from left",
  "secondary": "desk lamp 2700K from right creating rim",
  "discord": "3800K temperature difference"
}
```

### **❌ ERRO: Skin genérica**
```
"skin": "natural texture visible"
```
**✅ CORRETO:**
```
"skin_texture": [
  "individual pores across nose and cheeks",
  "oil sheen on T-zone",
  "2-day stubble with gray hairs",
  "fine lines at eyes",
  "slight flush on cheeks"
]
```

---

## 🚀 RESULTADO ESPERADO

Quando MODE 1 é aplicado corretamente:

✅ **95%+ realismo facial**  
✅ Textura brutal de pele (como foto real)  
✅ Profundidade natural (não artificial)  
✅ Lighting dimensional (não flat)  
✅ Background contextual (não distrativo)  
✅ Energia autêntica (não posed)  
✅ "Não parece AI" - objetivo alcançado

---

**MODE 1: UGC INTIMATE completo.**  
**Use para:** Qualquer close-up facial, selfie, ou momento íntimo capturado de perto.
