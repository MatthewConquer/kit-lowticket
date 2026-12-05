# 📱 CAMERA REALISM FRAMEWORK

**iPhone 14 Pro comportamento e artifacts autênticos**

---

## 📸 DEVICE SPECS

```json
{
  "device": "iPhone 14 Pro",
  "main_camera": {
    "lens": "26mm equivalent (1x)",
    "sensor": "48MP quad-pixel",
    "aperture": "f/1.78"
  },
  "ultrawide": {
    "lens": "13mm equivalent (0.5x)",
    "aperture": "f/2.2"
  },
  "front_camera": {
    "lens": "~25mm equivalent",
    "aperture": "f/1.9"
  }
}
```

---

## 🎨 PORTRAIT MODE BEHAVIOR

### **Computational Depth:**
```
- NOT optical bokeh (not f/1.4 DSLR)
- Neural network segmentation
- Edge artifacts around complex shapes (hair)
- Slight halos where subject meets background
- Imperfect edge detection = authentic iPhone signature
```

### **Typical artifacts:**
- Hair edge glow/halo against soft background
- Occasional segmentation mistakes
- Computational NOT circular bokeh
- Depth map sometimes slightly off

**Include in prompt:** "iPhone Portrait Mode neural artifacts around hair"

---

## ⚡ ACTION MODE ARTIFACTS

### **Fast Shutter Effects:**
```
Shutter: 1/500s - 1/1000s
ISO: Higher to compensate (640-800 outdoor, 800-1600 indoor)
Result: Visible grain, crisp freeze, slight rolling shutter possible
```

### **Stabilization:**
- Slight edge crop from digital stabilization
- Ultra-stable footage = computational crop visible
- Motion blur ONLY on fastest moving objects (ball, etc)

---

## 📊 ISO & GRAIN MAP

| Lighting | Base ISO | Grain Visibility |
|----------|----------|------------------|
| Outdoor bright | 200-400 | Minimal |
| Outdoor shade | 400-640 | Light |
| Indoor window | 640-800 | Moderate |
| Indoor mixed | 800-1000 | Visible |
| Indoor dim | 1000-1600 | Heavy |
| Night | 1600-3200 | Prominent |

**ACTION MODE:** Add +200-400 ISO (fast shutter needs more light)

---

## 🎯 LENS ARTIFACTS (Always Include)

```json
{
  "vignetting": "12-15% natural light falloff at frame corners",
  "chromatic_aberration": "slight color fringing at high-contrast edges (dark vs bright)",
  "barrel_softness": "mild softness at extreme frame edges",
  "dust_spots": "possible tiny diffractions if bright backlight/window present",
  "compression": "subtle JPEG compression artifacts in shadow detail"
}
```

---

## ✅ VALIDATION

- [ ] Device specified (iPhone 14 Pro)
- [ ] Lens choice appropriate (26mm vs 13mm)
- [ ] ISO calculated based on lighting
- [ ] Grain visibility stated
- [ ] 4+ artifacts listed
- [ ] Portrait Mode neural network artifacts if applicable

**iPhone = Imperfeição autêntica = Realismo**
