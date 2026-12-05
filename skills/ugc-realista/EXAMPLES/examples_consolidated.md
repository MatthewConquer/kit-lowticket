# 📚 EXEMPLOS PRÁTICOS — Skill em Ação

**3 exemplos completos: Input casual → Output enriquecido → Resultado**

---

## 🥥 EXEMPLO 1: Praia com Água de Coco

### **Input do usuário:**
```
"Foto dele na praia bebendo água de coco"
```

### **Skill detecta:**
- Modo sugerido: **MODE 2: LIFESTYLE PORTRAIT**
- Distância: 1-1.5m
- Contexto: Beach casual, golden hour ideal
- Props: Coconut visível

### **Output gerado (resumo):**
```json
{
  "MODE": "LIFESTYLE PORTRAIT - 1-1.5m, beach aesthetic",
  "distance": "1-1.5m friend shooting close portrait",
  "framing": "chest to head, coconut at mid-frame",
  "lighting": {
    "golden_hour": "3200K sun + 4500K sand bounce + 5500K ocean",
    "warm_glow": "natural beach aesthetic"
  },
  "skin_texture": [
    "natural healthy glow from beach environment",
    "slight sunburn developing on cheeks/nose",
    "salt residue from ocean spray",
    "windswept hair natural",
    "stubble catching golden light"
  ],
  "coconut_prop": "fresh green coconut with straw, natural texture",
  "background": "turquoise ocean soft, horizon visible, beach aesthetic"
}
```

### **Resultado:**
✅ Aesthetic beach vibe mantido  
✅ Textura natural (sun flush, salt, wind)  
✅ Coconut autêntico (não prop artificial)  
✅ Golden hour light perfeito  
✅ 95% realismo

---

## 🏐 EXEMPLO 2: Futevôlei na Praia

### **Input do usuário:**
```
"Jogando futevôlei na praia, em dupla"
```

### **Skill detecta:**
- Modo sugerido: **MODE 3: ACTION/SPORTS**
- Distância: 2-3m (necessário pra corpo inteiro)
- Contexto: Athletic action, bright daylight
- Parceiro: Visível

### **Output gerado (resumo):**
```json
{
  "MODE": "ACTION/SPORTS - 2-3m, frozen athletic moment",
  "distance": "2.5m courtside friend",
  "framing": "full body mid-air jump, ball contact visible",
  "shutter": "1/800s fast freeze action",
  "lighting": {
    "bright_sun": "5500K daylight + 6000K sand bounce (STRONG)",
    "athletic_light": "muscle definition revealed"
  },
  "skin_texture_compensated": [
    "HEAVY perspiration glistening on torso/face",
    "flushed red from athletic exertion",
    "sand particles stuck to sweaty legs/arms",
    "muscle definition pronounced",
    "veins visible from effort"
  ],
  "partner_visible": "in strategic court position, ready stance",
  "ocean_background": "soft but readable, horizon clear",
  "iso": "640-800 (bright but fast shutter)"
}
```

### **Resultado:**
✅ Ação congelada mid-air  
✅ Textura atlética brutal (compensou distância)  
✅ Parceiro presente (dupla authentic)  
✅ Contexto praia claro  
✅ Energia competitiva capturada  
✅ 95% realismo sports action

**KEY INSIGHT:** Distância 2-3m NÃO perdeu textura porque:
- Suor catching bright sun
- Flushed skin from effort
- Bright beach light revealing detail
- Athletic context compensating

---

## 💼 EXEMPLO 3: Office Q&A Instagram

### **Input do usuário:**
```
"Respondendo caixinha do Instagram no escritório"
```

### **Skill detecta:**
- Modo sugerido: **MODE 1: UGC INTIMATE**
- Distância: 40-60cm (selfie/close friend)
- Contexto: Office professional casual
- Energy: Conversational warm

### **Output gerado (resumo):**
```json
{
  "MODE": "UGC INTIMATE - 40-60cm, brutal facial texture",
  "distance": "50cm arm's length",
  "framing": "TIGHT chest to head, fills 75% frame",
  "lighting": {
    "window": "6500K cool from left side",
    "desk_lamp": "2700K warm from right creating rim",
    "discord": "3800K difference = dimension"
  },
  "skin_texture_brutal": [
    "individual pores across nose/cheeks/forehead",
    "2-day stubble with individual gray hairs",
    "fine lines at eye corners",
    "natural oil sheen on T-zone",
    "slight office tiredness under eyes",
    "nasolabial folds visible when smiling"
  ],
  "depth": "face tack sharp, bookshelf/window soft but readable",
  "energy": "warm conversational, genuine smile",
  "NO_digital_elements": "ZERO Q&A UI overlay (physical world only)"
}
```

### **Resultado:**
✅ Textura BRUTAL (proximidade revela tudo)  
✅ Lighting dimensional (não flat)  
✅ Background contextual (office clear mas soft)  
✅ Energia autêntica (não posed)  
✅ SEM elementos digitais (aprendizado do teste)  
✅ 95%+ realismo UGC intimate

**KEY INSIGHT:** 40-60cm é CRÍTICO para este nível de textura facial.

---

## 📊 COMPARATIVO DOS 3 EXEMPLOS

| Aspecto | Exemplo 1 (Praia) | Exemplo 2 (Futevôlei) | Exemplo 3 (Office) |
|---------|-------------------|----------------------|-------------------|
| **Modo** | Lifestyle (MODE 2) | Action (MODE 3) | UGC Intimate (MODE 1) |
| **Distância** | 1-1.5m | 2-3m | 40-60cm |
| **Textura** | Alta | Mod-Alta (compensada) | BRUTAL |
| **Contexto** | Beach aesthetic | Athletic action | Office professional |
| **Framing** | Torso-cabeça | Corpo inteiro | Peito-cabeça tight |
| **Lighting** | Golden hour warm | Bright daylight | Mixed window+lamp |
| **Props** | Coconut | Ball, net, partner | Office elements |
| **Energia** | Relaxed aesthetic | Competitive intense | Conversational warm |

---

## 💡 LIÇÕES DOS EXEMPLOS

### **1. Modo determina distância (não opcional):**
- Futevôlei PRECISA de 2-3m (corpo inteiro)
- Q&A PRECISA de 40-60cm (textura facial)
- Não são intercambiáveis

### **2. Textura pode ser compensada:**
- Distância maior (2-3m) normalmente perde detail
- MAS contexto atlético compensa (sweat, flush, light)
- Resultado: textura alta mesmo à distância

### **3. Lighting sempre mixado:**
- Praia: Sun + sand + ocean (3 temps)
- Office: Window + lamp + ceiling (3 temps)
- Nunca fonte única

### **4. Imperfeições são essenciais:**
- Beach: salt, wind, sun flush
- Sports: sweat, sand, flush
- Office: stubble, tiredness, natural

### **5. Background sempre legível:**
- Soft MAS identifiable
- Nunca heavy blur
- Contexto conta história

---

## 🎯 USE ESSES EXEMPLOS COMO TEMPLATE

Quando receber input similar:
1. Identifique o contexto (praia, esporte, office, etc)
2. Encontre exemplo mais próximo
3. Adapte elementos específicos
4. Mantenha estrutura e princípios
5. Valide contra 7 Golden Rules do modo

---

**Exemplos validados em produção. Use com confiança.**
