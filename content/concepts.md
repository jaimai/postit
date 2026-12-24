# Concepts test de la semaine (décision de Thomas, 24/12/2026)

Chaque semaine, **un post « concept » par app** (Stop Sugar, Brutal, StressLess) sort du format habituel pour tester autre chose. Le format principal (slideshows) continue à côté. Produit par la tâche planifiée du vendredi, avec fal. Les posts réguliers restent produits par la tâche du dimanche et du mercredi.

## Règles communes
- **Budget fal : 1,50 $ maximum par app et par semaine** (environ 3 plans vidéo de 5 s plus 1 ou 2 images). Une seule nouvelle tentative par plan raté, jamais de série de variantes « pour voir ».
- Modèles (prix vérifiés le 24/12/2026) : image ou nouvelle scène avec le même personnage : `fal-ai/nano-banana-2/edit` (0,08 $ l'image) ; plan vidéo : `minimax/h3-max-turbo/image-to-video` (0,20 $ les 5 s, 768p). L'ancien `fal-ai/minimax-h3-turbo/image-to-video` n'existe plus. Vérifier le prix avec `estimate_cost` avant de lancer si un modèle change.
- Vidéo finale : 9:16, 12 à 20 s, montée avec ffmpeg (plans fal + écran de l'app de `content/screens/` + texte incrusté dans les zones sûres). Pas de voix générée, pas de musique sous copyright : texte à l'écran, Thomas ajoute un son tendance dans TikTok.
- Le 1er plan est le hook, visible et compréhensible dès la 1re seconde, sans l'app. L'app arrive au milieu (vers 40 %), intégrée à l'histoire, avec son vrai écran.
- **Personnage généré par IA** : jamais de faux témoignage ni de résultat personnel (« j'ai perdu 5 kg », « 23 jours pour moi »). Le personnage montre, pose une question, réagit, explique ; il ne raconte pas une expérience vécue. Rappeler à Thomas d'activer l'étiquette « contenu généré par l'IA » de TikTok sur ces posts (et, pour Stop Sugar, la mention de contenu promotionnel).
- Dans `posts.json` : `"method": "concept"` et `"concept": "<identifiant ci-dessous>"`, `format` = `video`. Dans `history.md`, le hook suivi de « (concept : <identifiant>) ».
- Tourner dans la liste ci-dessous (ne pas refaire le même concept deux semaines de suite), et noter chaque semaine le concept utilisé dans le journal en bas. Thomas reporte les vues dans `content/views.md` : quand un concept bat nettement la moyenne de l'app, le refaire en variante ; quand il floppe deux fois, le retirer.

## Stop Sugar (compte howmuchsugar, français)
Personnage : **l'avatar « la fille »** créé sur fal le 10/12/2026 (femme de 24 ans, cheveux bruns, petites créoles dorées, t-shirt gris). Image de référence : `content/avatars/stopsugar-fille.jpg` (à envoyer à fal avec `upload_file`, puis à passer à `nano-banana-2/edit` pour chaque nouvelle scène : « same woman, same face, same small gold hoop earrings »). Chiffres de sucre : mêmes règles que les slideshows (étiquette réelle ou OMS vérifiée pendant le run, sources en légende, 1 morceau ≈ 6 g).
- `ss-devine` — « Devine combien de sucre il y a là-dedans » : elle tient un produit générique (sans logo), regard complice ; puis l'écran de l'app ; puis la réponse en grand (« 35 g, environ 6 morceaux »).
- `ss-supermarche` — « Le rayon le plus piégeux du supermarché » : elle dans un rayon (flou, sans marques lisibles), montre 2 ou 3 produits « healthy » ; chiffres d'étiquette ; l'app au milieu.
- `ss-reflexe` — « Le réflexe qui prend 5 secondes en magasin » : elle retourne un produit et montre la ligne « dont sucres » ; l'app pour suivre ses jours sans sucre ajouté.
- `ss-saison` — sujet de saison (fêtes, rentrée, Pâques, été : boissons) : « Combien de sucre dans un goûter de Noël ? », avec des chiffres d'étiquette vérifiés.
- `ss-scanner` — quand Thomas aura fourni des captures du scanner en français (`content/screens/stopsugar/scanner-*.png`) : elle « scanne » un produit, l'écran du scanner montre le résultat. **À ne pas faire tant que la capture n'existe pas** (jamais d'écran inventé).

## Brutal Motivation (anglais)
Esthétique « Pinterest » : très beau, très simple, une seule couleur dominante par vidéo, grain léger, ralenti. Personnage vu de dos, de loin ou en silhouette (jamais un visage reconnaissable mis en avant). Une phrase courte par plan, typo Anton, texte blanc ou os.
- `br-plage-5h` — un homme court seul sur une plage à l'aube, ralenti, vagues. « 5:12 AM. Nobody's watching. That's the point. »
- `br-boxe-seul` — shadow boxing seul dans une salle sombre, une lampe au-dessus, poussière dans la lumière.
- `br-chambre-nuit` — quelqu'un travaille tard dans sa chambre, lampe de bureau, ville floue derrière la fenêtre. « They're asleep. You're building. »
- `br-pluie` — course sous la pluie la nuit, reflets des réverbères.
- `br-miroir` — reflet dans un miroir de salle de sport, « POV: the version of you that didn't quit ».
- `br-roast-live` — sans fal : la vidéo montre un vrai Roast Me (écran `brutal/roast-me`, une « crime » choisie, la réponse qui s'affiche), façon enregistrement d'écran, hook « I asked an app to roast my excuses. It didn't hold back. »

## StressLess (anglais)
Rester doux, jamais de promesse médicale. Sortir du slideshow « ciel » habituel.
- `sl-sora-respire` — animer Sora (le chat gris rond qui tient son petit nuage, images dans `assets/sora/` du repo stresslessv2) avec `h3-max-turbo` : il inspire, souffle, le nuage rapetisse. Texte : « Breathe out with Sora. Longer than you breathe in. » Puis l'écran `stressless/breathe`.
- `sl-pluie-15s` — 15 secondes pour souffler : fenêtre sous la pluie, tasse fumante, le texte guide une respiration (inspire 4 s, expire 6 s). Hook : « Do this before you open that email. »
- `sl-2h-du-mat` — « 2 AM brain vs 2 minutes later » : chambre sombre, téléphone allumé, puis la même chambre au matin, lumière douce ; l'écran `stressless/proof` entre les deux.
- `sl-meteo` — « Things that are weather, not you » : un ciel d'orage qui se dégage (plan fal), une liste courte par-dessus.

## Journal
| Semaine | Stop Sugar | Brutal | StressLess | Coût fal |
|---|---|---|---|---|
