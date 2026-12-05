# 👤 SKIN TEXTURE FRAMEWORK

**Textura por idade, tipo, contexto e distância da câmera**

---

## 📏 TEXTURA POR MODO (Distância)

```python
texture_intensity = {
    "MODE_1 (40-60cm)": "BRUTAL - everything visible",
    "MODE_2 (1-1.5m)": "HIGH - strong detail",
    "MODE_3 (2-3m)": "MODERATE-HIGH - compensated by context",
    "MODE_4 (3-5m)": "LOW - presence > detail",
    "MODE_5 (1.5-2m)": "MODERATE",
    "MODE_6 (1.5-2.5m)": "LOW-MODERATE"
}
```

---

## 👶 TEXTURA POR IDADE

### **20-30 anos:**
- Pores visíveis mas smaller
- Minimal fine lines
- Natural oil more prominent
- Smooth overall but NOT airbrushed
- Possible acne or blemishes (authentic)

### **30-40 anos:**
- Moderate fine lines at eye corners
- Visible pores across T-zone
- Slight under-eye texture
- Natural expression lines beginning
- Stubble texture if applicable

### **40-50 anos:**
- Pronounced crow's feet
- Forehead lines visible
- Deeper nasolabial folds
- Jowl beginning if heavier
- More pronounced pore texture
- Stubble often gray-mixed

### **50+ anos:**
- Deep expression lines
- Neck texture visible
- Age spots possible
- Pronounced facial texture
- Gray stubble dominant if applicable

---

## 🏃 TEXTURA POR CONTEXTO

### **Athletic/Sports:**
```
Base texture + athletic additions:
- HEAVY perspiration glistening
- Flushed red skin from exertion
- Veins prominent on neck/arms
- Muscle definition creating shadows
- Salt/sand particles if outdoor
```

### **Office/Professional:**
```
Natural indoor texture:
- Slight oil on T-zone
- Possible tired eyes
- Stubble (1-2 day) if casual
- Natural complexion
```

### **Outdoor/Beach:**
```
Sun-exposed texture:
- Sunburn flush developing
- Salt residue
- Windburn on cheeks
- Sun-kissed glow
- Squinting lines from bright light
```

---

## 📋 UNIVERSAL ELEMENTS (All Modes)

**Always include minimum 3:**

1. Visible pores (location varies by mode)
2. Natural oil sheen (T-zone or exertion)
3. Fine lines (age-appropriate)
4. Stubble if applicable (texture described)
5. Color variation (flush, sun, etc)
6. Lip texture (slight dryness)
7. Context-specific (sweat, salt, etc)

---

## ✅ VALIDATION

- [ ] Texture intensity matches mode
- [ ] Age-appropriate detail
- [ ] Context-specific additions
- [ ] Minimum 3 universal elements
- [ ] NO "smooth", "flawless", "perfect"
- [ ] Specific detail (not vague "natural texture")

**Proximidade revela textura. Contexto compensa distância.**
