# SelectOutline (Blender Add-on)

**SelectOutline** est un add-on pour Blender (compatibilité Blender 4.x / 5.x+) qui améliore la lisibilité de la sélection dans l'Outliner.

## Fonctionnalités

- **Auto-Déroulage & Centrage (Auto-Reveal)** : Dès que vous sélectionnez un objet dans la vue 3D, l'Outliner déplie automatiquement toute la chaîne de parents et la collection, puis fait défiler la vue pour centrer l'élément actif.
- **Mise en valeur de la Collection** : La collection parente devient active et reçoit une étiquette de couleur vive (`COLOR_04` Vert) pour être immédiatement repérable.
- **Option Surlignage Parent** : Option permettant de sélectionner également le parent afin qu'il s'affiche avec la couleur secondaire du thème (Orange vif).
- **Contrôle en un clic** : Bouton d'activation rapide avec icône cible directement dans la barre d'en-tête de l'Outliner.

## Installation

### Méthode 1 : Add-on Classique (Zip)
1. Compressez le dossier `SelectOutline` en `SelectOutline.zip`.
2. Dans Blender : `Edit` > `Preferences` > `Add-ons` (ou `Get Extensions`).
3. Cliquez sur la roue dentée en haut à droite > `Install from Disk...`.
4. Sélectionnez le fichier `.zip`.

### Méthode 2 : Copie directe
Copiez le dossier `SelectOutline` dans votre dossier d'extensions utilisateur :
`%APPDATA%\Blender Foundation\Blender\<version>\extensions\user_default\SelectOutline`
