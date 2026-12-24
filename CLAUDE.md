# postit — contenu organique à poster

Ce repo produit et publie les posts (TikTok, Reels, carrousels) de Stop Sugar, Brutal Motivation, StressLess et Alternly.
Thomas les poste depuis son téléphone via la page https://jaimai.github.io/postit/ (GitHub Pages, branche `gh-pages`).

## Branches
- `main` : les outils (`tools/`), le modèle de page (`site/index.html`) et ce fichier. Historique normal.
- `gh-pages` : le site publié (`index.html`, `posts.json`, `media/`). **Réécrite à chaque lot** par `tools/publish.py` (un seul commit, push forcé) pour que les vidéos ne s'accumulent pas dans l'historique. Ne jamais y committer à la main.

## Produire un lot
1. Écrire un fichier de spécification (JSON, une entrée par post) :
   - vidéo : `{"dir": "<app>/<AAAA-MM-JJ>-v<n>", "app": "stopsugar|brutal|stressless|alternly", "type": "video", "beats": [[texte, secondes, "line"], ...]}`. Le 1er beat est le hook, visible dès la 1re image.
   - carrousel : `{"dir": "<app>/<AAAA-MM-JJ>-c<n>", "app": ..., "type": "carousel", "slides": [[titre, sous-titre], ...]}`. La 1re slide est le hook, la dernière l'appel à l'action.
   - slideshow TikTok (format principal sur TikTok depuis le 09/12) : `{"dir": "<app>/<AAAA-MM-JJ>-s<n>", "app": ..., "type": "slideshow", "slides": [[texte, photo?, écran?], ...]}`, 1080×1920, texte blanc contouré sur une photo de `content/photos/<app>/` (ou fond uni de la marque). `écran` = `"<app>/<nom>"`, un vrai écran de l'app de `content/screens/` (liste dans son README) : texte en haut, téléphone en dessous, photo floutée derrière. **La slide 3 a toujours un écran.** Règles de structure : voir « Consignes de Thomas » dans `content/hooks.md` (hook en 1, app en 3, question en légende). Dans `posts.json`, `format` = `carousel`.
2. `python3 tools/gen.py <dossier_lot>/media <spec.json>` : vidéos 1080×1920 avec bruitages synthétisés (choc sur le hook, whoosh et pop à chaque changement de texte), carrousels 1080×1350. Des aperçus sont écrits dans `/tmp/check_*.png` : les regarder avant de publier.
3. Écrire `<dossier_lot>/posts.json` : une entrée par post avec `id`, `app`, `batch`, `day` (jour de publication suggéré, AAAA-MM-JJ), `format` (video|carousel|image), `media` (chemins `media/...`), `poster` (vidéos : `media/.../poster.jpg`), `hook`, `caption`, `hashtags` (liste), `sound` (type de musique tendance suggérée, à ajouter par Thomas dans l'app).
4. `python3 tools/publish.py <dossier_lot> <dossier_lot>/posts.json` : fusionne avec le site en ligne, retire les posts de plus de 21 jours, publie. Il affiche le nombre de posts et le poids des médias. Il écrit aussi la fiche du lot dans `content/archive/<batch>.json` (hook, légende, hashtags, jour) : committer ce fichier sur `main`.
5. Sur `main` : ajouter les hooks du lot à `content/history.md`, committer `content/` (et `tools/` si modifié), pousser.

**Tout contenu produit passe par ce circuit, sans exception.** Rien ne doit rester seulement dans une session. Si `publish.py` échoue, pousser le dossier du lot (médias + `posts.json`) sur une branche `pending/<AAAA-MM-JJ>` de ce repo, le signaler dans le rapport, et le prochain lot le publiera avec `publish.py` puis supprimera la branche.

## Test HyperFrames — EN PAUSE (décision de Thomas, 30/11/2026)
Ne pas produire de vidéo HyperFrames tant que Thomas ne le redemande pas. L'outil `tools/hf.py` reste disponible ; la description ci-dessous sert seulement si le test reprend.

Une seule vidéo par semaine (lot du dimanche), StressLess pour l'instant, est rendue avec HyperFrames (HTML/GSAP rendu en MP4 par Chrome sans fenêtre + FFmpeg, en local, sans crédits) au lieu de `gen.py`, pour comparer ses vues aux vidéos classiques.
- Spec : comme une vidéo `gen.py`, plus `"renderer": "hyperframes"`. Beats `[texte, secondes, "line"|"breathe", label?]` : `breathe` affiche un anneau de respiration (inspire sur la 1re moitié, expire sur la 2e ; le texte après `||` apparaît à la 2e moitié). Environ 6 beats, 18 à 22 s, et au moins un beat `breathe`.
- Rendu : `python3 tools/hf.py <dossier_lot>/media <spec.json>` (environ 2 min ; demande Node ≥ 22.19, FFmpeg, Chrome ; CLI `hyperframes@0.10.0` via npx, GSAP embarqué dans `tools/vendor/`). `gen.py` ignore ces entrées : lancer les deux scripts sur la même spec. Mettre `HF_KEEP=1` pour garder le projet et `check.json` en cas de souci.
- Dans `posts.json`, ajouter `"method": "hyperframes"` à ce post (les autres n'ont pas de `method`). Son hook va dans `history.md` suivi de « (HyperFrames) ».
- Suivi des vues : `content/views.md`.

## Volume et concepts (décision de Thomas, 24/12/2026)
Au plus un post par jour et par app. Par semaine : Brutal 6 réguliers + 1 concept, StressLess 6 + 1 concept, Alternly 6, Stop Sugar 3 + 1 concept. Les réguliers : dimanche (Brutal 3, StressLess 3, Alternly 3, Stop Sugar 2) et mercredi (3, 3, 3, 1). Les concepts : tâche du vendredi, avec fal et Higgsfield, selon `content/concepts.md` (budget par app et par semaine : 1,50 $ ou 16 crédits).

## Niveau visuel attendu
La référence est le lot du 25/11 (voir `content/archive/2026-11-25.json` et ses médias sur le site) : cadre type « étiquette d'avertissement », bandeau de marque, petite étiquette au-dessus du titre, compteur 01/07, « swipe » en bas, couleurs pleines (encre, os, jaune, rouge pour Brutal ; fond clair, bleu et orange pour Stop Sugar). `tools/gen.py` est volontairement simple : l'améliorer pour atteindre ce niveau plutôt que de baisser la qualité. Garder les bruitages.

## Règles de contenu
**Stop Sugar : pas de contenu organique depuis le 07/12/2026** (décision de Thomas). L'effort porte sur les créas de la pub Meta, produites à part. Les règles ci-dessous restent valables pour ces créas.
**Exception (demande de Thomas, 10/12/2026) : compte TikTok non marqué `howmuchsugar`, en français**, slideshows « combien de sucre dans… ». Produit par la tâche planifiée : 3 slideshows par semaine (dimanche 2, mercredi 1), décision de Thomas du 10/12/2026, plus 1 vidéo concept par semaine avec l'avatar (voir `content/concepts.md`). Chiffres tirés des étiquettes (Open Food Facts, sites des marques) et de l'OMS, sources dans la légende ; 1 morceau ≈ 6 g. Jamais de faux témoignage à la 1re personne (« j'ai perdu… », « 23 jours pour moi ») : l'app est présentée comme une appli qui existe (« une appli comme Stop Sugar… »). Photos de produits génériques sans logo. Rappeler à Thomas d'activer la mention de contenu promotionnel de TikTok.

- Stop Sugar : jamais de promesse médicale (« guérit », « traite »), jamais de culpabilisation, pas de chiffres inventés.
- StressLess : « ton stress est une météo, il passe ». Un reset de 2 minutes avec Sora, un chat gris rond qui tient un petit nuage (son stress), sous un ciel qui reflète le niveau de stress (orage → ciel clair). Ton doux, jamais culpabilisant, jamais de promesse médicale (« soigne », « thérapie ») : l'app aide à gérer le stress et ne remplace pas un avis médical. Couleurs et polices : voir `docs/v3/` et `lib/sky.ts` du repo stresslessv2 (Bricolage Grotesque pour les titres, Literata pour le texte).
- Alternly : app de coparentalité pour parents séparés (calendrier de garde alternée, dépenses partagées, échanges apaisés). Ton calme, centré sur les enfants, jamais de moquerie ou d'attaque envers l'autre parent, jamais de culpabilisation, jamais de conseil juridique présenté comme tel (renvoyer vers un avocat ou un médiateur), aucun cas réel ni enfant identifiable. Visuel clair et rassurant, couleurs du site alternly.
- Brutal Motivation : brutal mais jamais haineux, discriminant ou visant un groupe. Design « étiquette d'avertissement » (encre, os, rouge), polices Anton / Archivo.
- Jamais de musique sous copyright dans les fichiers : seulement les bruitages générés.
- Le texte reste dans les zones sûres (250 px en haut et en bas des vidéos).
