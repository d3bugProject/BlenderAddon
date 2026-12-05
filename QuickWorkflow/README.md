# QuickWorkflow (Blender Add-on)

**QuickWorkflow** est un add-on pour Blender 5.1+ conçu pour accélérer le workflow en mode Objet, la navigation dans les modes d'affichage du Viewport et la préparation instantanée des espaces de travail (Modeling, UV, Compositing photoréaliste).

---

## Raccourcis actuels (`v1.0.0`)

### Mode Objet (touche leader `Espace` + touche)
> Appuyez sur `Espace` (maintenu ou suivi rapidement de la touche) dans le Viewport 3D en **Object Mode** :

| Raccourci | Action | Description |
|---|---|---|
| `Espace + I` | **Isoler / Restaurer** | Masque tous les autres objets de la scène pour isoler la sélection. Rappuyez sur `Espace + I` pour restaurer la visibilité exacte d'avant l'isolation. |
| `Espace + R` | **Dimensions & Emplacement** | Ouvre une fenêtre flottante pour modifier en direct **Location**, **Dimensions** et **Scale** de l'objet actif. |
| `Espace + E` | **Toggle Extras** | Affiche ou masque les *Extras* du Viewport (lumières, caméras, empties, gizmos). |

### Modes d'affichage Viewport 3D

| Raccourci | Action | Description |
|---|---|---|
| `Alt + 1` | **Rendered** | Passe le Viewport 3D en mode rendu (`RENDERED`). |
| `Alt + 2` | **Solid + Textures** | Passe le Viewport 3D en mode `SOLID` avec affichage des textures (`TEXTURE`). |
| `Alt + 3` | **Wireframe** | Passe le Viewport 3D en mode fil de fer (`WIREFRAME`). |

### Setups & Workspaces (global)

| Raccourci | Action | Description |
|---|---|---|
| `F1` | **Setup Modeling** | Bascule sur le workspace `Modeling` avec affichage Solid + Cavity activé pour mieux lire les arêtes. |
| `F2` | **Setup UV** | Bascule sur le workspace `UV Editing` avec affichage Solid + Textures dans le Viewport 3D. |
| `F3` | **Setup Compositing Photoréaliste** | Bascule sur `Compositing`, configure **AgX** (`Medium High Contrast` si disponible), active les passes de débruitage, crée l'arbre de nœuds `QW_Photoreal_Compositing` (`Render Layers` → `Denoise` → `Glare (Fog Glow)` → `Lens Distortion` → `Color Balance` → `Output`) et active le Compositor en temps réel dans le Viewport. |

---

## Historique des versions (Changelog)

### `v1.0.0` — Version initiale
- Ajout de la touche leader `Espace` en Mode Objet :
  - `Espace + I` : Isolation / restauration des objets
  - `Espace + R` : Fenêtre flottante Dimensions, Emplacement & Échelle
  - `Espace + E` : Toggle Extras du Viewport
- Ajout des raccourcis de shading : `Alt + 1` (Rendered), `Alt + 2` (Solid + Textures), `Alt + 3` (Wireframe)
- Ajout des setups de workspaces : `F1` (Modeling), `F2` (UV), `F3` (Compositing photoréaliste rapide et clean pour Blender 5.1)

<!-- Modèle pour les futures versions :
### `v1.1.0` — Nouveaux raccourcis
- `Raccourci` : Description de la fonctionnalité
-->

---

## Installation

### Méthode 1 : Add-on Classique (Zip)
1. Utilisez le fichier `QuickWorkflow.zip` (ou compressez le dossier `QuickWorkflow`).
2. Dans Blender : `Edit` > `Preferences` > `Add-ons` (ou `Get Extensions`).
3. Cliquez sur la flèche / roue dentée en haut à droite > `Install from Disk...`.
4. Sélectionnez `QuickWorkflow.zip` et activez **QuickWorkflow**.

### Méthode 2 : Copie directe
Copiez le dossier `QuickWorkflow` dans votre dossier d'add-ons Blender 5.1 :
`%APPDATA%\Blender Foundation\Blender\5.1\scripts\addons\QuickWorkflow`
