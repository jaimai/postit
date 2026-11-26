# postit — contenu organique à poster

Ce repo produit et publie les posts (TikTok, Reels, carrousels) de Stop Sugar et Brutal Motivation.
Thomas les poste depuis son téléphone via la page https://jaimai.github.io/postit/ (GitHub Pages, branche `gh-pages`).

## Branches
- `main` : les outils (`tools/`), le modèle de page (`site/index.html`) et ce fichier. Historique normal.
- `gh-pages` : le site publié (`index.html`, `posts.json`, `media/`). **Réécrite à chaque lot** par `tools/publish.py` (un seul commit, push forcé) pour que les vidéos ne s'accumulent pas dans l'historique. Ne jamais y committer à la main.

## Produire un lot
1. Écrire un fichier de spécification (JSON, une entrée par post) :
   - vidéo : `{"dir": "<app>/<AAAA-MM-JJ>-v<n>", "app": "stopsugar|brutal", "type": "video", "beats": [[texte, secondes, "line"], ...]}`. Le 1er beat est le hook, visible dès la 1re image.
   - carrousel : `{"dir": "<app>/<AAAA-MM-JJ>-c<n>", "app": ..., "type": "carousel", "slides": [[titre, sous-titre], ...]}`. La 1re slide est le hook, la dernière l'appel à l'action.
2. `python3 tools/gen.py <dossier_lot>/media <spec.json>` : vidéos 1080×1920 avec bruitages synthétisés (choc sur le hook, whoosh et pop à chaque changement de texte), carrousels 1080×1350. Des aperçus sont écrits dans `/tmp/check_*.png` : les regarder avant de publier.
3. Écrire `<dossier_lot>/posts.json` : une entrée par post avec `id`, `app`, `batch`, `day` (jour de publication suggéré, AAAA-MM-JJ), `format` (video|carousel|image), `media` (chemins `media/...`), `poster` (vidéos : `media/.../poster.jpg`), `hook`, `caption`, `hashtags` (liste), `sound` (type de musique tendance suggérée, à ajouter par Thomas dans l'app).
4. `python3 tools/publish.py <dossier_lot> <dossier_lot>/posts.json` : fusionne avec le site en ligne, retire les posts de plus de 21 jours, publie. Il affiche le nombre de posts et le poids des médias.

## Règles de contenu
- Stop Sugar : jamais de promesse médicale (« guérit », « traite »), jamais de culpabilisation, pas de chiffres inventés.
- Brutal Motivation : brutal mais jamais haineux, discriminant ou visant un groupe. Design « étiquette d'avertissement » (encre, os, rouge), polices Anton / Archivo.
- Jamais de musique sous copyright dans les fichiers : seulement les bruitages générés.
- Le texte reste dans les zones sûres (250 px en haut et en bas des vidéos).
