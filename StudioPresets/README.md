# StudioPresets (Blender Add-on)

**StudioPresets** est un add-on pour Blender 5.1+ permettant de charger en un clic des studios 3D complets, déjà optimisés pour un rendu photoréaliste rapide sous **Cycles + AgX + Compositor**.

Accessible dans : **3D Viewport > Panneau N > Onglet `Studio`**.

---

## Studios inclus (`v1.0.0`)

| Studio | Contenu 3D | Éclairage & HDRI | Caméra |
|---|---|---|---|
| **Product Studio** | Cyclorama lisse (`Subsurf`) | Éclairage 3 points (Key / Fill / Rim) + HDRI `brown_photostudio_02` (CC0) | `85mm` orientée sur le centre |
| **Stand & Exhibition Hall** | Hangar d'exposition (38m x 32m), fermes métalliques, bandeaux LED, 5 stands voisins autour de la zone centrale `6m x 6m` | Wash plafond + 2 spots d'accentuation + HDRI `events_hall_interior` (CC0) | `28mm` grand-angle visiteur |
| **Mall & Supermarket** | Galerie marchande / supermarché avec sol carrelé brillant, gondoles avec produits, panneaux lumineux et podium central `2.4m x 2.4m` | Wash commercial + 2 spots d'accentuation + HDRI `leadenhall_market` (CC0) | `35mm` hauteur d'œil |

### Préconfigurations automatiques à chaque chargement :
- **Cycles optimisé** : GPU Compute auto (`OptiX` / `HIP` / `CUDA`), **Adaptive Sampling** (`0.01`, `256` samples max, `32` min), **OpenImageDenoise (Accurate)**, rebonds optimisés (`Total 6 / Diffuse 2 / Glossy 4 / Transmission 8`, `Indirect Clamp 10.0`).
- **Color Management** : **AgX** (`Medium High Contrast` si disponible).
- **Compositor Blender 5.1** (`QW_Studio_Compositing`) : `Denoise` → `Glare (Fog Glow)` → `Lens Distortion` → `Color Balance` + Compositor Viewport temps réel activé.
- **Non destructif** : Tous les objets créés sont placés dans une collection `Studio_*` sans jamais toucher à vos propres modèles.

---

## Historique des versions (Changelog)

### `v1.0.0` — Version initiale
- Sélecteur visuel avec aperçus (`thumbs/`) dans le panneau `N > Studio`
- 3 studios complets : **Product Studio**, **Stand & Exhibition Hall**, **Mall & Supermarket**
- Téléchargement & cache automatique des HDRIs CC0 2K Poly Haven (avec fallback offline)
- Préconfiguration complète Cycles rapide haute qualité + AgX + Compositor

---

## Installation
1. Utilisez `StudioPresets.zip` via `Edit > Preferences > Add-ons > Install from Disk...`
2. Ou copiez le dossier `StudioPresets` dans `%APPDATA%\Blender Foundation\Blender\5.1\scripts\addons\StudioPresets`.
