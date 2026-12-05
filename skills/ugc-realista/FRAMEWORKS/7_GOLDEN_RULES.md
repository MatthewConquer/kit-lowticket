# 🏆 7 PADRÕES DE OURO — REALISMO UGC ULTRA-FIEL

**Baseado em análise comparativa de outputs reais**

---

## ⚡ REGRA #1: DISTÂNCIA DA CÂMERA (CRÍTICA!)

### ✅ REALISTA:
```
"camera_distance": "40-60cm (arm's length selfie distance or friend shooting very close)",
"perspective": "intimate conversational proximity, NOT professional photographer distance"
```

**Por quê funciona:**
- Revela textura de pele (poros, stubble, oils)
- Cria depth of field natural raso
- Sensação de proximidade humana real
- iPhone Portrait Mode se comporta assim naturalmente

### ❌ NÃO REALISTA:
```
"camera_distance": "1.5m+ (professional photographer standing back)"
```

**Por quê falha:**
- Perde textura de pele
- Depth muito profundo (muita coisa em foco)
- Parece headshot corporativo
- Distanciamento emocional

---

## ⚡ REGRA #2: FRAMING TIGHT (CLOSE-UP)

### ✅ REALISTA:
```
"framing": "chest to top of head, TIGHT close-up, minimal headroom, subject fills frame",
"crop": "intimate portrait distance, NOT full environmental context"
```

**Por quê funciona:**
- Força atenção no rosto (onde textura importa)
- Fundo naturalmente fica mais soft
- Sensação de conversa íntima
- Típico de selfies e UGC casual

### ❌ NÃO REALISTA:
```
"framing": "full body or wide environmental shot showing desk/room"
```

**Por quê falha:**
- Rosto pequeno demais = textura invisível
- Parece portrait corporativo
- Muito contexto ambiental = menos intimidade

---

## ⚡ REGRA #3: DEPTH OF FIELD RASO & DRAMÁTICO

### ✅ REALISTA:
```
"depth_strategy": {
  "sharp_zone": "face and eyes ONLY - critical focus, tack sharp",
  "transition": "gradual softness beginning at shoulders and desk items",
  "background": "clearly soft but NOT heavy blur - iPhone computational depth, readable but dreamy",
  "bokeh_type": "iPhone Portrait Mode neural network artifacts, NOT professional circular bokeh"
}
```

**Por quê funciona:**
- Separa subject dramaticamente do ambiente
- iPhone Portrait Mode se comporta assim
- Fundo soft mas legível = autenticidade
- Artifacts de neural network = assinatura iPhone

### ❌ NÃO REALISTA:
```
"depth": "everything relatively sharp from foreground desk to background wall"
```

**Por quê falha:**
- Sem separação visual = flat
- Parece foto wide-angle de ambiente
- Muito contexto em foco = dispersa atenção do rosto

---

## ⚡ REGRA #4: CONTRASTE DE LIGHTING FORTE

### ✅ REALISTA:
```
"lighting_contrast": {
  "primary": "strong directional window light from 45-degree angle (cool 6500K)",
  "secondary": "warm practical desk lamp creating hair rim light (2700K)",
  "result": "visible shadows on one side of face, warm rim separation from background, dramatic but natural contrast"
},
"color_temperature_discord": "CRITICAL - mix cool + warm = 3800K+ difference minimum"
```

**Por quê funciona:**
- Cria dimensão e profundidade no rosto
- Color temp mixing = assinatura de luz natural indoor
- Sombras suaves mas presentes = realismo
- Rim light separa cabelo do fundo

### ❌ NÃO REALISTA:
```
"lighting": "even soft fill from all directions, no strong shadows, uniform illumination"
```

**Por quê falha:**
- Flat sem dimensão = parece studio portrait
- Sem contraste = artificial
- Uma só temperatura de cor = luz controlada (não natural)

---

## ⚡ REGRA #5: TEXTURA DE PELE BRUTAL

### ✅ REALISTA:
```
"skin_micro_details": [
  "individual visible pores across nose bridge and cheeks",
  "natural oil sheen on T-zone catching light",
  "stubble texture with individual hairs visible (2-day growth)",
  "fine lines and wrinkles at eye corners pronounced",
  "slight redness variation across face",
  "natural imperfections NOT airbrushed"
],

"enforcement": "proximity (40-60cm) + sharp focus on face = these details MUST be visible"
```

**Por quê funciona:**
- Close distance revela tudo
- iPhone resolve textura bem nessa distância
- Imperfeições = autenticidade
- Olho humano reconhece pele real vs artificial

### ❌ NÃO REALISTA:
```
"skin": "smooth, even tone, minimal visible texture due to distance or blur"
```

**Por quê falha:**
- Distância (1.5m+) esconde detalhes
- Parece airbrushed ou beauty mode
- Perda de imperfeições = artificial

---

## ⚡ REGRA #6: GRAIN & IMPERFEIÇÃO TÉCNICA

### ✅ REALISTA:
```
"technical_imperfection": {
  "iso_grain": "ISO 640-800 visible sensor noise in shadows and midtones",
  "compression": "subtle JPEG compression artifacts in shadow detail",
  "vignetting": "12-15% natural falloff at frame corners",
  "chromatic_aberration": "slight color fringing where dark meets bright (blazer vs window)",
  "lens_artifacts": "mild barrel softness at edges, possible tiny dust spots in window light"
},

"philosophy": "perfection = artificial, imperfection = real"
```

**Por quê funciona:**
- iPhone real tem esses artifacts
- Grain orgânico = textura adicional
- Imperfeições técnicas = assinatura de captura casual

### ❌ NÃO REALISTA:
```
"image_quality": "perfectly clean, no noise, no artifacts, studio-grade sharpness throughout"
```

**Por quê falha:**
- Limpo demais = profissional demais
- Sem grain = render 3D ou stock photo
- Perfeição técnica = não é captura casual

---

## ⚡ REGRA #7: POSTURA & ENERGIA CASUAL

### ✅ REALISTA:
```
"body_language": {
  "posture": "relaxed, natural lean or angle, NOT stiff upright",
  "hands": "casually positioned, maybe one touching desk or gesturing naturally",
  "eye_contact": "direct but warm, conversational energy, NOT posed serious gaze",
  "expression": "genuine smile reaching eyes, natural micro-expressions",
  "overall_vibe": "friend showing me something vs professional being photographed"
}
```

**Por quê funciona:**
- Casual = autenticidade
- Relaxado = momento real capturado
- Energia conversacional = UGC signature

### ❌ NÃO REALISTA:
```
"posture": "perfectly upright, hands formally placed, professional headshot pose"
```

**Por quê falha:**
- Posed = artificial
- Formal = corporativo
- Sem naturalidade = stock photo

---

## 🎯 FÓRMULA COMBINADA (Aplique TODAS)

```json
{
  "GOLDEN_FORMULA": {
    "distance": "40-60cm (arm's length or very close friend)",
    "framing": "tight close-up, chest to head, subject fills frame",
    "depth": "face tack sharp, background soft but readable, iPhone Portrait Mode artifacts",
    "lighting": "strong directional window + warm practical = visible shadows + rim light",
    "skin": "brutal micro-detail - pores, stubble, oils, lines all visible",
    "grain": "ISO 640-800 noise present, JPEG artifacts, vignetting, imperfection",
    "energy": "casual relaxed posture, conversational warmth, NOT posed"
  },
  
  "RESULT": "95%+ realism - indistinguishable from real iPhone casual portrait"
}
```

---

## ⚠️ RED FLAGS (Se aparecer = NÃO vai ser realista)

❌ **"1.5 meters distance"** → Vai parecer headshot profissional  
❌ **"full body in frame"** → Perde textura de pele  
❌ **"everything in focus"** → Sem drama de depth  
❌ **"even soft lighting"** → Artificial demais  
❌ **"smooth skin texture"** → Airbrushed  
❌ **"clean no grain"** → Render 3D  
❌ **"upright formal posture"** → Corporate posed  

---

## 📐 PROMPT TEMPLATE CORRIGIDO

Use esta estrutura SEMPRE:

```json
{
  "CRITICAL_REALISM_INSTRUCTION": "This MUST look like a casual iPhone photo taken by a friend standing very close (40-60cm), NOT a professional photographer portrait. Emphasis on intimate proximity, natural imperfection, and authentic moment capture.",
  
  "camera": {
    "distance": "40-60cm maximum (arm's length selfie or friend shooting very close)",
    "device": "iPhone 14 Pro Portrait Mode",
    "perspective": "intimate conversational proximity, NOT professional distance"
  },
  
  "composition": {
    "framing": "tight close-up - chest to top of head, subject fills frame 70-80%",
    "headroom": "minimal, intimate portrait crop",
    "aspect_ratio": "9:16 vertical MANDATORY"
  },
  
  "depth_of_field": {
    "sharp": "face and eyes ONLY - critical tack sharp focus",
    "soft_transition": "shoulders and desk items begin gentle softness",
    "background": "clearly soft but readable - iPhone computational depth with neural artifacts, NOT professional bokeh"
  },
  
  "lighting": {
    "contrast": "strong directional creating visible shadows",
    "primary": "window light 6500K from 45-degree side",
    "secondary": "warm desk lamp 2700K creating hair rim light",
    "color_discord": "CRITICAL - 3800K+ temperature difference"
  },
  
  "skin_texture": {
    "detail_level": "BRUTAL - proximity reveals everything",
    "required": [
      "individual pores visible across nose and cheeks",
      "natural oil sheen on T-zone",
      "stubble texture with individual hairs",
      "fine lines at eyes pronounced",
      "natural imperfections NOT airbrushed"
    ]
  },
  
  "technical_imperfection": {
    "iso": "640-800 (visible grain in shadows)",
    "artifacts": "JPEG compression, vignetting 12%, chromatic aberration, lens softness at edges"
  },
  
  "energy": {
    "posture": "relaxed casual, NOT posed upright",
    "expression": "warm conversational, genuine smile",
    "vibe": "friend showing me something, NOT professional headshot"
  }
}
```

---

## 💡 RESUMO EXECUTIVO

**A imagem 1 funcionou porque:**
1. Você tava MUITO PERTO (50cm vs 1.5m)
2. Close TIGHT no rosto
3. Fundo soft mas visível
4. Luz com CONTRASTE forte
5. Textura de pele BRUTAL
6. Grain presente
7. Energia casual

**As imagens 2 e 3 falharam porque:**
1. Distância profissional (1.5m+)
2. Mostra ambiente todo
3. Muita coisa em foco
4. Luz uniforme
5. Textura perdida
6. Limpo demais
7. Energia corporativa

---

**USE ESTA FÓRMULA EM TODO PROMPT DAQUI PRA FRENTE.**
