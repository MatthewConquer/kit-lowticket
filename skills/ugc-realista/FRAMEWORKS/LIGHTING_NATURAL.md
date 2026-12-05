# 💡 LIGHTING NATURAL FRAMEWORK

**Estratégias de iluminação natural por local e hora do dia**

---

## 🎯 REGRA DE OURO

**SEMPRE mixar 2-4 temperaturas de cor**  
**Diferença mínima: 2000K entre primary e secondary**

❌ Fonte única = Artificial  
✅ Mix de temperaturas = Natural

---

## 🏖️ BEACH AFTERNOON (14h-17h)

```json
{
  "primary": {
    "source": "direct bright sunlight",
    "temp": "5500K pure daylight",
    "direction": "40-50 degree side-back angle",
    "creates": "rim light, muscle definition, strong shadows"
  },
  "secondary": {
    "source": "white sand reflection (VERY STRONG)",
    "temp": "6000K cool bright bounce",
    "direction": "upward fill from sand",
    "power": "eliminates deep shadows, fills from below"
  },
  "tertiary": {
    "source": "ocean water reflection",
    "temp": "6500K cool sparkle",
    "creates": "background shimmer, atmospheric depth"
  }
}
```

---

## 🌅 BEACH GOLDEN HOUR (17h-18h30)

```json
{
  "primary": {
    "source": "low golden sun",
    "temp": "3200K warm orange-gold",
    "direction": "20-30 degree low angle",
    "creates": "warm glow, rim light on hair/shoulders"
  },
  "secondary": {
    "source": "sand bounce",
    "temp": "4500K cooler than sun but still warm",
    "direction": "upward fill",
    "creates": "softens shadows, maintains warmth"
  },
  "sky_ambient": {
    "temp": "6000K cool blue upper sky",
    "creates": "color gradient, depth"
  }
}
```

---

## 💼 OFFICE MORNING (8h-11h)

```json
{
  "primary": {
    "source": "large window soft daylight",
    "temp": "6500K cool morning light",
    "direction": "45-degree side angle",
    "quality": "bright directional creating modeling"
  },
  "secondary": {
    "source": "warm desk lamp",
    "temp": "2700K tungsten",
    "direction": "opposite side creating rim separation",
    "creates": "warm glow on hair/shoulder edge"
  },
  "ambient": {
    "source": "neutral ceiling fluorescent",
    "temp": "4000K",
    "creates": "subtle overall fill preventing deep blacks"
  }
}
```

**Discord:** 6500K - 2700K = 3800K difference ✅

---

## 🏠 HOME INTERIOR DAY

```json
{
  "window_light": {
    "temp": "6000K diffused daylight",
    "direction": "from window angle",
    "quality": "soft natural"
  },
  "practical_lamps": {
    "temp": "2700-3000K warm",
    "creates": "cozy accent, warm zones"
  },
  "ambient_ceiling": {
    "temp": "4000K neutral",
    "quality": "general fill"
  }
}
```

---

## ☕ CAFÉ INDOOR

```json
{
  "window_storefront": {
    "temp": "6500K daylight",
    "direction": "from front/side",
    "quality": "bright natural"
  },
  "cafe_pendants": {
    "temp": "2700K warm tungsten",
    "creates": "cozy ambient, warm pools"
  },
  "ambient_mixed": {
    "temp": "3500-4000K",
    "quality": "general cafe warmth"
  }
}
```

---

## 🌃 NIGHT INDOOR

```json
{
  "primary_practicals": {
    "temp": "2700K warm lamps",
    "quality": "main illumination, warm zones"
  },
  "secondary_ambient": {
    "temp": "3000K slightly cooler practicals",
    "creates": "depth, variation"
  },
  "possible_screen_glow": {
    "temp": "6500K cool blue",
    "creates": "face illumination, modern tech aesthetic"
  }
}
```

---

## 🚶 STREET EVENING

```json
{
  "streetlights": {
    "temp": "3000K sodium vapor OR 4000K LED",
    "creates": "urban ambient"
  },
  "storefronts": {
    "temp": "2700-6500K mixed (varies by store)",
    "creates": "chaotic urban color mixing"
  },
  "sky_dusk": {
    "temp": "7000K deep blue hour",
    "creates": "cool upper ambient"
  }
}
```

---

## 🏋️ GYM INDOOR

```json
{
  "overhead_fluorescent": {
    "temp": "5000K harsh cool white",
    "quality": "bright flat institutional",
    "creates": "strong muscle definition"
  },
  "ambient_fill": {
    "temp": "4000K general gym ambient",
    "quality": "prevents deep shadows"
  }
}
```

**Note:** Gym = harsh unflattering = AUTHENTIC

---

## 📋 SELECTION LOGIC

```python
def select_lighting(location, time_of_day):
    contexts = {
        ("beach", "afternoon"): BEACH_AFTERNOON,
        ("beach", "golden_hour"): BEACH_GOLDEN_HOUR,
        ("office", "morning"): OFFICE_MORNING,
        ("office", "afternoon"): OFFICE_AFTERNOON,
        ("home", "day"): HOME_DAY,
        ("cafe", "any"): CAFE_INDOOR,
        ("street", "evening"): STREET_EVENING,
        ("gym", "any"): GYM_INDOOR
    }
    
    return contexts.get((location, time_of_day), DEFAULT_MIXED)
```

---

## ✅ VALIDATION CHECKLIST

Every prompt lighting section must have:

- [ ] Minimum 2 light sources
- [ ] Different color temperatures (2000K+ difference)
- [ ] Direction/angle specified
- [ ] Creates dimensional shadows (NOT flat)
- [ ] No single-source language
- [ ] Color temp discord explicitly stated

---

**Mix de temperaturas = Dimensão natural = Realismo**
