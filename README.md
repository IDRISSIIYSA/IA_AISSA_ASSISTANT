# IA AISSA — l'intelligence artificielle marocaine de l'entreprise

IA AISSA est un **nouveau-né numérique** : elle naît sans aucune connaissance et apprend seule,
par essais, récompenses et pénalités, les métiers de l'entreprise marocaine. Elle est complétée
par une **assistante conversationnelle** (API Claude) qui parle arabe, darija, français, anglais
et espagnol, à l'écrit comme à l'oral.

## Indépendante : son propre serveur et son propre modèle (`deploy/`)

Sans clé d'API payante : le moteur « Modèle local (Ollama) » est activé par `OLLAMA_URL`. Ses calculs exacts et ses
fiches vérifiées répondent d'abord ; le petit modèle ne fait que parler, à partir de ses lectures, et tout chiffre non
sourcé est signalé. Installation sur un VPS en une commande (Docker, Ollama, HTTPS) : voir [deploy/README.md](deploy/README.md).
Affinage LoRA du modèle local sur les corrections validées : l'administration (onglet 📈 Apprentissage) compte les
corrections utilisables (20 conseillées), télécharge le jeu JSONL et compare le taux de chiffres non sourcés AVANT et
APRÈS (`python -m ia_aissa.affinage mesurer --garder avant|apres` sur le serveur avec carte graphique), puis les situe
par rapport au grand moteur mesuré sur le même jeu (bouton « 📏 Mesurer le grand moteur », ou `mesurer --grand-moteur
--garder reference`) : même consigne, mêmes sources, sans outils.

## Données ouvertes (`ia_aissa/donnees_ouvertes.py`)

Chaque semaine, IA AISSA lit les indicateurs du Maroc publiés par la Banque mondiale (API publique, licence CC BY 4.0) :
PIB, croissance, inflation, chômage, population, commerce extérieur, dette, transferts des Marocains du monde. Ils sont
rangés dans sa mémoire de lecture : elle répond « l'inflation au Maroc » en citant la source et l'année, sans clé API.

Données officielles marocaines (`ia_aissa/donnees_maroc.py`) : chaque semaine, le portail national data.gov.ma (API
publique, licence ODbL) lui donne les catalogues du HCP, de Bank Al-Maghrib et de la CNSS, et des tableaux sur le
chômage, les prix, le PIB, les crédits et les salariés (« taux de chômage à Casablanca : 17,7 % en 2025, HCP »).
S'y ajoutent l'ACAPS (retraites, AMO), la CMR, la CNRA et la CNOPS. Les tableaux sont lus à tour de rôle (les jamais lus d'abord)
jusqu'à couvrir tout le catalogue ; chaque ligne annonce le dernier chiffre publié, puis les précédents, et finit par sa date de lecture (« lu le 24/12/2026 » ; la réponse garde la ligne entière et dit l'évolution sur un an : « -0,4 point(s) par rapport à 2024 », et la tendance « en baisse depuis 2021 » quand les cinq dernières années vont dans le même sens), et les tableaux lus avant ce format (12/11/2026) sont relus une fois, jusqu'à 8 de plus par semaine ; sans région nommée dans la question, c'est la ligne d'ensemble (« Ensemble, Total ») qui répond, et un tableau qui en a une passe avant un tableau par province ; deux régions nommées (« Casablanca contre Fès en 2025 ») sont comparées la même année, et une région peut l'être à l'ensemble du pays (« Casablanca par rapport à la moyenne nationale », avec la ligne « Ensemble, Total » du même tableau). Les jeux sans fichier XLSX (ancien XLS, PDF) sont listés dans l'administration. La DEPF et l'Office des changes ne sont pas lus
(pas de licence de réutilisation, robots refusés) : IA AISSA donne leur lien sans recopier leurs publications.
Les courriels de demande d'autorisation sont prêts dans `docs/demande_autorisation_donnees.md`.
Pour ne pas prendre l'arabe standard pour de la darija, la voix compare les mots ajoutés à deux références : le CGI 2026
en arabe (DGI) et 18 000 formes de mots de la vie courante tirées des phrases arabes de Tatoeba (tatoeba.org,
licence CC BY 2.0 FR, export du 30/11/2026) ; seuls les mots et leurs nombres d'occurrences sont gardés.
L'administration liste aussi les mots darija intégrés qu'on trouve dans ces références (ديما، مشيت، شي، هادي…) :
l'administratrice peut écarter chacun (il ne fait plus choisir la voix marocaine) ou le remettre. Les voyelles brèves
sont ignorées (« وَاشْ » = « واش »), et une phrase voyellée comme l'arabe standard (tanwin, terminaisons casuelles)
garde la voix de l'arabe standard.

## Deux espaces : visiteurs et administration

| Espace visiteurs (page d'accueil, ouverte à tous) | Administration (`/admin`, réservée au propriétaire) |
|---|---|
| L'alien Nour et la conversation (texte, voix, fichiers) | 📊 Tableau de bord : savoir, mémoire vive, travailleur autonome, fréquentation |
| Conseil juridique, comptable et fiscal, social et paie, financier, technique, cours, contrôle de gestion | 📈 Apprentissage : croissance, bulletin, vitesse par matière, révisions, lacunes, corrections apprises |
| 💚 Écoute bienveillante (pas un psychologue) ; en cas de détresse, les urgences d'abord : 141, 15, 19 | ✅ Corrections proposées par les visiteurs, à valider ou rejeter avant qu'elle les apprenne |
| 💼 Simulateur de paie | 📚 Livres : dépôt PDF/EPUB, lien libre à lire, livres lus, quarantaine, bibliothèque |
| Réglages : réponses écrites/vocales, niveau, ses conversations | 🕹️ Commandes : repas, manuel libre, crises, pratique, élagage, mémoire vive, broutage |
| Grand moteur dans la limite du quota quotidien, sinon sa pensée propre | 👥 Accès : espace ouvert ou réservé, grand moteur et quota des visiteurs, comptes |
| Conversations et documents privés (identifiant anonyme gardé sur l'appareil) | 🔑 Clés API de l'application, déconnexion |

**Créer le compte administrateur** : ajoutez d'abord dans Streamlit Cloud (Settings → Secrets) `ADMIN_CODE = "…"`
(un code secret à vous) et `MEMOIRE_URL = "postgresql://…"` (sinon tout est effacé à chaque redémarrage), puis
ouvrez `/admin` (ou le lien « 🛡️ Administration » en bas de l'accueil, ou `?admin`) : le code est demandé à la création, pour que personne d'autre ne puisse se déclarer administrateur.

L'administration ne montre jamais le contenu des conversations des visiteurs, seulement des comptes. Les corrections
d'un visiteur (« non, c'est … ») n'entrent dans les cerveaux qu'après validation, pour qu'on ne puisse pas lui
apprendre des erreurs. Les rôles de conseil rappellent leurs limites (avocat, expert-comptable, médecin).

## Un seul espace : l'alien et une ligne de conversation

Toute l'application tient dans un seul écran (`ia_aissa/interface.py`), dans un thème clair
(ciel d'aube pastel, poussière d'étoiles discrète, messages en verre dépoli blanc) : IA AISSA, « Nour », un alien de lumière en 3D (tête de perle irisée, yeux-galaxies, étoile marocaine au front,
antennes à perles de lumière, anneau de zellige), grand et centré, et une seule ligne de conversation qui accepte le texte, la voix (🎙️) et les fichiers (📎).
Les réglages (moteur, clé API, réponses écrites/vocales, niveau, conversations, souvenirs, reconnaissance du
visage, image de l'alien) tiennent dans un seul panneau ⚙️.

Selon la demande, IA AISSA change seule de rôle (`ia_aissa/espace.py`) :

| Ce que vous lui donnez | Son rôle | Ce qu'elle fait |
|---|---|---|
| Une demande de code | 💻 Programmeur senior | Écrit le code et, avec Claude, l'exécute dans le bac à sable sécurisé d'Anthropic (jamais sur votre serveur) |
| Une question de science ou d'école | 🎓 Prof / Savant | Explique pas à pas, au niveau choisi, du primaire au doctorat |
| Un fichier CSV/Excel ou une question de budget | 📊 Contrôleur de gestion | Monte les données brutes, entraîne l'agent méta-intelligent, diagnostique écarts et erreurs (graphiques, alertes, doutes, export) |
| « Invente… », « une idée pour… » | 💡 Inventeur | Évolution génétique des idées + débat Créateur × Critique, portail en « QUANTUM FUSION », annonce en darija |
| Un lien ou un document (PDF, texte) | 📚 Lecteur | Broute, rumine, comble ses lacunes, nourrit son école |
| « Ton bulletin », « qu'as-tu lu ? », « apprends-moi à prononcer » | — | Sa croissance, sa bibliothèque, l'atelier de prononciation |
| Tout le reste | 👽 Compagnon | Converse, se souvient de vous |

**Broutage autonome** (`ia_aissa/broutage.py`) : dès qu'une clé API est dans les secrets, un travailleur
d'arrière-plan part seul se nourrir (6 repas par jour par défaut, secret `BROUTAGE_PAR_JOUR` ; `BROUTAGE_AUTONOME =
"non"` pour l'arrêter). Il choisit d'abord ses lacunes, sinon un sujet des quatre familles de sciences ou du
contrôle de gestion, le cherche sur des sources ouvertes (API Wikipédia, API arXiv), le rumine en concepts denses
et injecte chaque analogie avec le contrôle de gestion dans la galerie d'inventions. Le compteur « 🌱 concepts
maîtrisés » se met à jour chaque minute sous l'alien. Brouteur poli et honnête : il s'annonce
(`IA-AISSA/1.0`), respecte robots.txt, attend 2 à 5 s entre deux visites d'un site, se met au repos sur un 429
et ne garde que le texte utile (10 000 caractères au plus) ; il ne se déguise jamais en navigateur humain.

Sans clé API, l'alien répond quand même avec ses propres cerveaux d'école et analyse les fichiers de contrôle
de gestion. Chaque échange nourrit sa boucle d'auto-évolution : lacunes, corrections, étude autonome, lectures.
Une vraie question hors de son programme (« comment se forme un séisme ? ») reste ouverte tant que ses lectures n'y
répondent pas ; le grand moteur payant ne la revoit qu'une fois par semaine au plus, et une salutation est oubliée.

## L'école d'IA AISSA (`ia_aissa/ecole.py`)

Chaque matière génère des exercices tirés des règles marocaines (`ia_aissa/connaissances.py`) ;
IA AISSA y répond, gagne +1 ou perd 1, garde ses expériences en mémoire et ajuste son petit
réseau de neurones. Personne ne lui donne les règles : elle les découvre.

| Domaine | Matières |
|---|---|
| Comptabilité | Imputation au Plan Comptable Marocain (CGNC, 30 comptes) |
| Fiscalité | Régime de TVA 2026, tranche d'IR, taux d'IS |
| Ressources humaines | Plafond CNSS, diagnostic social |
| Gestion de production | Réapprovisionnement (point de commande) |
| Finance | Décision d'investissement (VAN), analyse financière |
| Mathématiques | Placements à intérêts composés |
| Commercial | Seuil de rentabilité |
| Économie | Politique monétaire de Bank Al-Maghrib (règle stylisée) |
| Contrôle de gestion | Pilotage des écarts |
| Juridique | Texte de loi applicable (Code du travail, Code de commerce, lois 17-95, 5-96, 31-08, 09-08…) |
| Création d'entreprise | Choix de la forme juridique (auto-entrepreneur, SARL AU, SARL, SA) |
| Langues | Reconnaître l'arabe, la darija (écriture arabe ou latine), le français, l'anglais, l'espagnol |
| Marketing | Mix marketing (4P), cycle de vie du produit |
| Commerce international | Incoterms 2020 (les 11 règles) |
| Transit et douane | Documents et procédures au Maroc (DUM, BADR, connaissement, LTA, CMR, EUR.1…) |
| Logistique | Quantité économique de commande (Wilson) |
| Histoire | Dynasties du Maroc (Idrissides, Almoravides, Almohades, Mérinides, Saadiens, Alaouites) |
| Sciences | Physique, chimie, SVT, mathématiques, géologie, astronomie |
| Épistémologie | Popper, Kuhn, Bachelard, Descartes, Hume, Comte, Feyerabend, Ibn Khaldoun |
| Sciences (suite) | Grandes familles : formelles, naturelles, humaines et sociales, appliquées |
| Juridique (suite) | Droit civil (DOC), famille (Moudawana), pénal, bancaire (103-12), blanchiment (43-05) ; droit comparé (français, musulman, pays arabes, common law) |
| Fiscalité (suite) | Quel impôt s'applique (IS, IR, TVA, enregistrement, impôts locaux, retenue à la source, cotisation minimale) |
| Gestion d'entreprise | Fonctions de l'entreprise |
| Stratégie | Outils du management stratégique (SWOT, PESTEL, Porter, BCG, Ansoff…), matrice BCG |
| Banque et finance | Opérations bancaires, décision de crédit (taux d'endettement) |
| Statistiques | Notions (moyenne, médiane, écart-type, corrélation, régression, tests…) |
| Économie (suite) | Faits économiques et sociaux |
| Visa et voyage | Pièces du dossier de visa |
| École — primaire | Comparer des fractions ; régions du Maroc (12 régions) |
| École — collège et lycée | Équation du second degré (discriminant) ; corps humain (SVT) ; grandeurs et unités (physique-chimie) ; nature des mots (français) ; النحو : اسم، فعل، حرف (arabe) ; English tenses ; philosophes (bac) ; quelle matière pour un exercice |
| École — lycée (suite) | Limites en l'infini (fractions rationnelles), équilibrer une réaction de synthèse, génétique (croisements), probabilités (urne), loi d'Ohm, dérivée et sens de variation, suites, nature d'un mouvement, pH, grandes époques de l'histoire, œuvres françaises du programme, الأدب العربي |
| Université | Écoles de pensée économique, élasticité-prix, méthodes de coûts, finance d'entreprise, structures de données, complexité des algorithmes, branches du droit, théories des organisations, auteurs des sciences sociales, écritures de comptabilité générale (CGNC, débit/crédit), audit et contrôle interne, marketing digital, choix du mode de transport |
| Invention | Principes inventifs TRIZ (segmentation, inversion, poupées russes…) |
| Intelligence artificielle | Types d'apprentissage (dont le sien : le renforcement) |
| Méta-intelligence | **Orientation automatique** : deviner seule la matière d'une question (42 matières) |

### Répondre sans qu'on lui indique la rubrique

Un cerveau « aiguilleur », né vide lui aussi, a appris par essais et erreurs (150 000 exercices) à
reconnaître de quelle matière relève une question, en lisant à la fois les mots et les lettres
(97,3 % de réussite à l'examen depuis le 01/11/2026, avec un pas d'apprentissage adaptatif : prudent au départ
pour 42 matières, divisé par deux dès que l'examen ne progresse plus, et le meilleur cerveau gardé). IA AISSA choisit ainsi seule la matière, répond, et combine les
deux confiances. En dessous de 25 %, elle dit qu'elle n'est pas sûre et passe la main à
l'assistante, qui comprend toutes les formulations. L'assistante peut aussi utiliser l'aiguilleur
(`consulter_ecole` avec `matiere = "auto"`).

Les cerveaux entraînés sont fournis dans `ia_aissa/cerveaux/`. Pour les réentraîner :
`python -m ia_aissa.entrainer` (toutes les matières) ou `python -m ia_aissa.entrainer tva ir`.
Chaque matière est entraînée avec 3 graines et comparée au cerveau actuel (examen, questions du banc d'essai) :
le meilleur essai à l'examen n'est écrit que si la moyenne des trois ne recule pas (`--une-graine` : un seul
entraînement, écrit sans comparaison). Mesuré le 01/12/2026 sur la Comptabilité : 15, 17 et 16/17 au banc selon la
graine, soit 2 questions d'écart dues au seul hasard.
Un second jeu de questions libres par matière (`banc.LIBRES` : formulations des tests, jamais apprises ni
posées au banc) ne doit pas reculer non plus, en moyenne.
Ajouter une matière = ajouter un générateur d'exercices dans `MATIERES`.

**Lecture mots + lettres** : chaque cerveau textuel lit à la fois les mots et les lettres ; il comprend le
français, l'arabe et la darija (en lettres latines ou arabes), même avec des variantes d'orthographe. Banc
d'essai de questions libres : `python tests/banc_questions.py` (11/20 au 29/10/2026, contre 3/20 avant ; 30/45 pour
les cerveaux d'école et 43/45 pour sa pensée propre au 04/12/2026). Aucune question du banc ne figure telle quelle
parmi les exemples d'entraînement (vérifié par un test) : le banc mesure la compréhension, pas la mémoire.

**Limite honnête :** un petit cerveau ne reconnaît que ce qui ressemble à ce qu'il a étudié.
Face à une formulation nouvelle, sa confiance baisse : l'assistante vérifie et corrige alors sa réponse.

## IA AISSA, compagnon alien qui grandit seul

- **Visage en 3D réaliste** (`ia_aissa/alien3d.py`, three.js) : sculpté d'après le rendu de référence d'Aissa —
  crâne large, menton fin, orbites creusées, peau gris-bleu satinée au grain fin et aux rides de front, éclairage
  cinéma avec reflets, halos lumineux ; grands yeux ambrés brillants, oreilles pointues, bandeau argenté à LED, harnais tech,
  panneau « AI COMPANION · ONLINE · SYNC 100% », icônes holographiques, bureau chaleureux. Il respire, cligne
  des yeux, suit la souris du regard et bouge la bouche quand il parle ; en invention, décor cosmique et
  « QUANTUM FUSION ». Sans WebGL, l'alien dessiné en 2D s'affiche ; remplaçable par votre image (page 👋).
  Sa bulle garde environ 400 caractères, coupés à la fin d'une phrase ; une réponse plus longue se déplie sous
  l'alien avec « 📖 Lire la suite ». La voix dit la même partie que la bulle ; la suite s'écoute avec « 🔊 Écouter la suite ».
- **Reconnaissance** : il reconnaît les personnes autorisées à la caméra (OpenCV YuNet + SFace, sur le serveur ;
  seules les empreintes sont gardées, dans la mémoire) et les salue selon l'heure du Maroc. À « quelle heure est-il ? », il répond par l'heure légale du Maroc (GMT
  depuis le 20/09/2026) et la date du jour ; échéances, quotas et sauvegardes suivent aussi la date marocaine.
  À « quel jour tombe le 31 décembre ? », il donne le jour de la semaine et le nombre de jours ; à « dans combien de jours
  est l'échéance de la TVA ? » (ou de la CNSS, de l'acompte d'IS…), la prochaine échéance non payée de votre profil.
  En haut de la barre latérale, l'heure du Maroc et la date s'affichent en petit (mises à jour chaque minute), pour les
  visiteurs de l'étranger.
- **Mémoire** : en ouvrant une conversation, il rappelle la précédente et ce qu'il sait de vous.
- **Étude autonome** (`ia_aissa/autonomie.py`) : chaque question à laquelle il ne sait pas répondre avec
  assurance devient une lacune ; dès trois lacunes, il les étudie seul avec son moteur de conversation,
  en tire des corrections et révise. Plus on lui parle, plus il apprend vite.
- **Atelier d'invention** : mode de conversation (TRIZ, SCAMPER, analogies, premiers principes) pour inventer
  dans tous les domaines ; le portail passe en hyper-propulsion (« QUANTUM FUSION »).
- **Laboratoire d'auto-simulation** (`ia_aissa/invention.py`, page 💡) : IA AISSA se dédouble.
  1. *Évolution génétique* : des paires de domaines éloignés (ex. microbiologie × contrôle de gestion) donnent une
     population d'idées ; le Critique les note (nouveauté, impact, faisabilité, coût), les meilleures survivent,
     sont croisées et mutées (SCAMPER) en corrigeant leurs défauts.
  2. *Débat* : pendant 3 tours, le Critique (règle de Dalio : faisabilité, efficience, équilibre financier,
     affirmations douteuses) attaque et le Créateur révise.
  3. *Score du contrôleur de méta-intelligence* : faisabilité finale, progrès et stabilité du débat, pénalité
     pour chaque affirmation encore douteuse (filtre anti-hallucination).
  L'alien annonce l'invention en darija, avec la salutation de l'heure et un proverbe marocain de sagesse.
- **Bibliothèque** (`ia_aissa/bibliotheque.py`, page 📚) : IA AISSA *broute* (page web, livre entier découpé en
  bouchées réparties du début à la fin, ou Wikipédia sur les sujets de ses lacunes, de sa propre initiative),
  *rumine* (concepts clés, famille de sciences, analogie avec le contrôle de gestion, confiance de digestion)
  et *intègre* : les concepts entrent dans sa bibliothèque (consultée par l'assistante, outil
  `consulter_bibliotheque`), deviennent des exercices et des révisions de ses cerveaux, et font monter sa
  courbe de croissance. Seuls les concepts sont gardés, jamais le texte complet ; les adresses internes sont
  refusées par sécurité. Une lacune n'est fermée que si un concept lu lui ressemble ET si la relecture (le texte
  qui vient d'être lu, ou ses passages gardés) retrouve vraiment la réponse : une simple ressemblance de mots la
  laisse ouverte.
- **Indicateur de méta-conscience** : à côté de l'alien, la confiance estimée de chaque réponse et son
  efficacité (outils utilisés, durée).
- **Croissance** (`ia_aissa/croissance.py`) : concepts maîtrisés par famille de sciences au fil du temps,
  ratio d'autonomie (appris seule / lacunes repérées) et accélération sur 7 jours, sur le tableau de bord
  et la page École.
- **Développement continu** : `ROADMAP.md` liste les prochaines compétences ; une tâche programmée les réalise
  une à une, tests compris.

## Apprentissage par les corrections (`ia_aissa/corrections.py`)

IA AISSA progresse d'elle-même au fil des conversations :

1. **Corrections** : quand l'assistante vérifie qu'un cerveau d'école s'est trompé, elle enregistre la bonne
   réponse (outil `corriger_ia_aissa`). Sur la page 🎓, vous pouvez aussi valider (✅) ou corriger (❌) chaque
   réponse. Si la matière avait été mal devinée, l'aiguilleur est corrigé lui aussi.
2. **Révision** : le cerveau repart de son état actuel (rien n'est oublié) et s'entraîne, toujours par essais
   et récompenses, sur ses exercices habituels mêlés à ses corrections reformulées.
3. **Règle de Dalio** : après révision, IA AISSA repasse son examen habituel. Si elle a régressé (plus de
   2 points depuis la dernière révision, ou plus de 3 points sous sa note d'école), elle garde l'ancien cerveau.
4. **Persistance** : corrections, cerveaux révisés et journal des révisions sont gardés dans la mémoire
   durable (`MEMOIRE_URL`), donc conservés après un redémarrage de l'application.

Exemple mesuré : après 5 corrections successives (facture Maroc Telecom, Koutoubia, ordinateurs, prêt
immobilier, licenciement), les 5 questions sont justes, l'aiguilleur reste à 91 % à son examen et les
autres matières ne bougent pas.

## Méta-intelligence : Sutton × Dalio × Hofstadter (contrôle de gestion)

L'agent de contrôle de gestion ne se contente plus de décider : il sait quand il sait.

- **Sutton — apprendre de zéro et explorer** : un conseil de 5 cerveaux nés vides, chacun formé sur un
  échantillon différent de la mémoire (bootstrapped DQN). Leur désaccord mesure ce que l'agent ignore ;
  un **bonus de curiosité** (récompense intrinsèque) le pousse à explorer ces zones, puis s'éteint.
- **Dalio — décider par principes et par crédibilité** : chaque cerveau vote avec un poids égal à sa
  crédibilité (ses résultats passés) ; un **journal des erreurs** suit les confusions épisode après
  épisode ; l'agent **énonce lui-même ses principes** (« au-delà de +10 % d'écart, j'alerte »).
- **Hofstadter (GEB) — la boucle étrange** : un **méta-cerveau** apprend, à partir des erreurs du
  conseil, à prédire si sa propre décision est juste : ✅ Sûr, 🟡 À confirmer, 🤔 Je ne sais pas.
  S'il doute de plus de 10 % de ses décisions, il demande à réapprendre.
- **Curiosité** : l'agent signale aussi les écarts sous les seuils d'alerte mais inhabituels pour leur centre.
- **Prévision** : réalisé de la période suivante par centre (saisonnalité mensuelle dès 24 périodes, tendance
  tirée des 12 dernières périodes pour suivre une dérive récente) avec un intervalle de confiance à 95 %. Sa
  couverture réelle est mesurée en rejouant le passé (chaque période prévue avec les seules données d'avant) : sur
  les données d'exemple, 80 à 87 % ; l'intervalle est alors élargi d'après les erreurs constatées, et la colonne
  « couverture_reelle » le dit. Un incident imprévisible reste imprévisible.
- **Prévision du trimestre** : les 3 périodes suivantes, avec un intervalle qui s'élargit à chaque pas ; pour chaque
  centre, la méthode (tendance des 12 dernières périodes, droite sur tout l'historique, ou moyenne des 12 dernières périodes pour une série stable) qui a le moins erré sur son passé ; la prévision du mois suivant suit la même méthode. Comme pour le mois suivant, la couverture
  de l'intervalle est rejouée à 1, 2 et 3 pas : trop étroit sur le passé, il est élargi (colonne « couverture_reelle »).
- **Ruptures de niveau** : un changement brutal et durable (pas une dérive lente ni la saisonnalité) est signalé avec
  la période où il a commencé, le niveau avant et après. Les prévisions partent alors du nouveau niveau seulement,
  mais gardent la saisonnalité mesurée sur tout l'historique quand elle est réelle (le nouveau niveau seul est trop court).

## Penser avec son propre cerveau (`ia_aissa/pensee.py`)

Sans clé API, IA AISSA ne se contente pas de classer : elle raisonne, et montre son raisonnement (🧠 Mon raisonnement).
1. **Comprendre** : salutation, remerciement, « qui es-tu », ou vraie question.
2. **Calculer** : avec des chiffres, elle calcule seule (opérations, paie, IR, IS, TVA avec le taux trouvé par son
   cerveau TVA, mensualité de crédit), sans jamais exécuter de code.
3. **Se souvenir par analogie** : une mémoire associative (TF-IDF sur mots, paires de mots et morceaux de 4 lettres,
   pour la darija écrite de mille façons) compare la question aux formulations de toutes ses matières et aux
   corrections qu'on lui a apprises : une correction compte tout de suite, sans attendre la révision.
4. **Consulter ses cerveaux d'école**, puis **confronter** : d'accord → sûre ; sinon la plus solide l'emporte, l'autre
   hypothèse est donnée ; trop faible → elle avoue ne pas savoir et note la lacune.
5. **Lire** : elle ajoute les concepts proches de sa bibliothèque.

Banc d'essai des 20 questions libres : 11/20 avec les cerveaux d'école seuls, 19/20 avec la pensée propre
(une partie de ces questions figure aussi dans ses formulations connues).

## IA AISSA autodidacte (`ia_aissa/autodidacte.py`)

Elle développe seule ses connaissances et ses compétences, **même sans clé API** :
- **Elle lit seule** : le travailleur d'arrière-plan broute Wikipédia et arXiv (poliment) ; sans moteur, elle
  rumine elle-même (mots-clés les plus fréquents et phrases qui les portent), classe par famille de sciences
  avec son propre cerveau, et range les concepts dans sa bibliothèque.
- **Repas du jour** : chaque jour, une lacune et l'article de Wikipédia qui y répond, puis, si la relecture n'y
  trouve pas la réponse, un article lié le lendemain ; quand les articles liés sont épuisés, une autre source ouverte,
  une fois : les jeux publics de data.gov.ma pour un chiffre marocain, sinon Wikipédia en anglais (arXiv ferme sa
  recherche aux robots, IA AISSA le respecte). L'administration montre le chemin suivi (titres essayés,
  articles lus, articles liés) et la raison d'un échec (« demain, l'article lié … », « aucun article trouvé »).
- **Elle s'exerce seule** : après chaque repas, une séance de pratique délibérée dans la matière où elle progresse
  le plus ; le nouveau cerveau n'est adopté que s'il gagne au moins 0,5 point à l'examen (jamais de régression).
  La nuit (1 h à 6 h, heure du Maroc), elle s'entraîne deux fois avec des graines différentes et n'adopte que si les
  deux essais progressent, pour ne pas garder un progrès dû au hasard.
- **Elle apprend de ses propres réponses** : quand sa mémoire associative et ses cerveaux d'école sont d'accord et
  sûrs (90 % et plus), la question devient un exemple de plus (source « auto-apprentissage »).
Avec une clé API, la rumination et l'étude des lacunes passent par le grand moteur, plus fin.

### Évolution accélérée, sous contrôle

- **Quarantaine thématique** : un article n'est digéré que si au moins 15 % de ses 30 mots-clés appartiennent au
  vocabulaire de ses 74 matières ; sinon il part en quarantaine (mesures : Photosynthèse 27 %, Contrôle de gestion
  67 %, Thermodynamique 70 % ; seuil volontairement bas, une biographie peut encore passer).
- **Rumination récursive** : sans moteur, sous 75 % de confiance, trois reformulations internes aussitôt
  (autre passage, texte entier, mots-clés globaux) ; la meilleure digestion est gardée.
- **Pollinisation croisée** : chaque article de Wikipédia digéré donne 3 analogies mathématiques avec le contrôle de
  gestion (écart relatif, conservation stock-flux, rétroaction), rangées dans la galerie, confiance 0,3 (à valider).
- **Crises synthétiques** : 5 crises budgétaires marocaines par heure (Textile Fès, Tourisme Marrakech…), pilotées
  par son cerveau « pilotage des écarts », corrigées par la règle du contrôleur ; une erreur déclenche une séance de
  pratique (adoptée seulement si l'examen progresse). Le score réel s'affiche sous l'alien.
- **Hygiène de la mémoire** (`pensee.elaguer`) : au-delà de 1 500 concepts lus, les doublons sont fusionnés et les
  faits lus seule sur le web, jamais utilisés pour répondre depuis 7 jours, sont oubliés (jamais vos livres).
- **Mémoire vive** : le savoir vit dans la base (SQLite ou PostgreSQL), pas en mémoire vive ; la jauge s'affiche
  sous l'alien, et au-delà de 400 Mo elle vide les caches qui se reconstruisent seuls.
- **Fiscalité locale** : IS dû = max(IS proportionnel, cotisation minimale 0,25 % des produits, au moins
  3 000 DH) ; TVA due = collectée − déductible (ou crédit de TVA).

## Mémoire de lecture : elle répond avec ce qu'elle a lu (`ia_aissa/lecture.py`)

Chaque livre ou document lu (CGI, codes, cours…) est gardé **mot pour mot**, en passages de ~900 caractères, dans la
base de données. Pour une question, un index BM25 (inversé et compact : environ 90 Mo pour 40 000 passages) retrouve les passages (bâti une fois, puis enrichi des seuls nouveaux passages ; avec la base persistante, gardé sur disque en fichier numpy compressé dans le dossier temporaire du serveur et relu en moins d'une seconde après un redémarrage, puis rattrapé des passages ajoutés ou supprimés ; « Santé du serveur » dit s'il a été relu ou rebâti au dernier démarrage, en combien de temps, et la taille du fichier ; les fichiers d'index inutilisés depuis 7 jours sont effacés une fois par jour), elle cite les phrases exactes et le document
(« D'après mes lectures : **CGI_2026.pdf** … »). Plusieurs éditions (CGI 2021, CGI 2026) : un extrait par document
pour comparer, filtré sur les années de la question. Ses lectures passent avant les connaissances écrites dans son
code, qui sont signalées « connaissance intégrée ». Un passage qui ne partage qu'une famille de mots avec une
question d'au moins trois (« employeur » et « employé » : une seule) ne compte pas comme réponse : les cerveaux reprennent la main (même règle pour les concepts « 📚 » de la bibliothèque ajoutés sous une réponse). Les livres déposés par l'administrateur sont lus en entier
(jusqu'à 3 000 pages) et deviennent un savoir commun, jamais oublié.

**Tester ses apprentissages** (Administration → 📈 Apprentissage → 🧪) : l'examen de lecture tire 20 phrases de ses
lectures, cache un mot-clé, et vérifie qu'elle retrouve le passage et le mot (le score est suivi dans le temps ; elle
s'examine aussi seule chaque jour) ; vos propres questions de test avec la réponse attendue sont notées et gardées.
⚠️ Sans `MEMOIRE_URL`, la mémoire de lecture est effacée à chaque redémarrage du serveur.

## Donner des livres à IA AISSA (sans clé API)

Déposez un livre ou un cours **PDF ou EPUB** dans « 🌌 Cosmic Knowledge Ingestion » (ou par 📎 dans la conversation) :
- elle lit tout le livre (jusqu'à 60 passages répartis du début à la fin pour les très gros livres), le rumine avec
  sa pensée propre et range les concepts dans sa mémoire durable (base de données) — vos livres ne sont jamais
  oubliés par l'élagage ; une copie distillée va aussi dans `data/aissa_memoire.json` ;
- le fichier temporaire est supprimé aussitôt (`os.remove`) et le dépôt est vidé ;
- l'alien confirme en darija et en français : « Klit lktab kamel… tu peux supprimer le fichier source ! »
  (ou, pour un très gros livre, combien de passages il a digérés) ;
- un PDF scanné (images de pages) : elle renvoie vers l'**OCR d'IWELAH** (https://iwelah.com/fr/ocr-pdf/, Tesseract
  dans le navigateur, gratuit, 50 Mo / 100 pages ; « Diviser un PDF » pour les livres plus longs, « Scanner un
  document » pour des photos), puis lit le résultat redéposé (PDF avec texte ou fichier .txt).
Sur Streamlit Cloud, le disque du serveur est effacé à chaque redémarrage : la mémoire qui dure est la base
(`MEMOIRE_URL`), le fichier JSON n'est qu'une copie.

### Bibliothèques libres : elle va chercher ses livres seule (`ia_aissa/livres_libres.py`)
- « Recommande-moi des sites de livres gratuits » : liste de bibliothèques **gratuites et légales** (OpenStax,
  Wikilivres, Wikisource, Free Management Library, Project Gutenberg, OAPEN, HAL, Bank Al-Maghrib, HCP), avec ce
  qu'elle peut y faire seule ou ce qu'il faut télécharger à la main.
- Avant d'entrer sur un site, elle lit son robots.txt : s'il l'accepte elle entre, sinon (ou sur un refus 401/403,
  comme management.org) elle cherche ailleurs ; elle respecte aussi le délai demandé (Crawl-delay).
- Un manuel libre par jour (OpenStax, gestion et économie d'abord, 70 Mo au plus) : téléchargé, lu (150 pages
  réparties pour un gros manuel), digéré, puis supprimé.
- Un lien vers un PDF/EPUB dans la conversation : elle le lit seule, sans clé API.
- Jamais de livres piratés : les sites repérés (livre21.com : livres commerciaux remis en ligne avec le filigrane
  de l'acheteur) sont refusés, et tout PDF portant un filigrane ou une fiche de commande d'acheteur est supprimé
  sans être lu. Vos propres livres achetés, vous pouvez toujours les déposer pour votre usage personnel.

### Confidentialité entre personnes autorisées
Les livres et documents déposés par une personne ne servent qu'à elle : la bibliothèque, la pensée propre,
l'assistante et l'atelier d'invention ne cherchent que dans ses documents et dans le savoir commun lu seule sur le
web. (Les données sont dans la base `MEMOIRE_URL` ; leur chiffrement au repos dépend de l'hébergeur de la base.)

### Simulations justifiées (`ia_aissa/espace_simulations.py`, `simulations.py`, `baremes.py`, `rapports.py`)
28 simulations, **classées par type dans la barre latérale** (catégories repliables, recherche) : 🧾 Fiscalité (IR par année, IS par secteur, TVA due par
année, auto-entrepreneur, douane) · 👥 RH et paie (paie brut ↔ net, heures supplémentaires, indemnité de
licenciement, congés payés) · 📒 Comptabilité (amortissement linéaire/dégressif, seuil de rentabilité, prix et
marges) · 🏦 Banque (crédit, capacité d'emprunt, épargne) · 💰 Finance (VAN/TRI, BFR, trésorerie, Monte-Carlo) ·
🛠️ Technique (consommation électrique, stock de Wilson) · 🏗️ Bâtiment (béton, peinture, carrelage) ·
🏠 Immobilier (rentabilité locative) · ☀️ Énergie (photovoltaïque) · 📈 Statistiques (TCAM et projection).
Bulletin de paie complet : prime d'ancienneté (art. 350), charges de famille (art. 74), toutes les charges patronales
(CNSS, allocations familiales 6,40 %, AMO 4,11 %, formation professionnelle 1,60 %), contrôle du SMIG 2026.
IS : secteur et date de début d'activité (exonération de cotisation minimale 36 mois), exercices 2022 à 2026 ; pour
2022, le résultat courant hors amortissement de l'exercice et du précédent fixe la cotisation minimale (0,40 %, 0,50 %
ou 0,60 %). Chaque rapport propose des
**pistes d'optimisation** chiffrées (💡).
Chaque résultat est **justifié** (méthode et calcul pas à pas), **référencé** (loi, article, année de référence et
taux de cette année, sources et date de vérification), avec les régimes particuliers non couverts, et
**téléchargeable en PDF**. Barèmes par année : seules les périodes vérifiées sont encodées (IR 2010-2024 et 2025-2026,
TVA 2021-2026, IS 2026) ; une année non vérifiée est signalée, jamais inventée, et l'administrateur peut ajouter un
barème lu au Bulletin officiel (loi et source obligatoires). **Traçabilité (démarche qualité type ISO 9001)** :
numéro unique, date, version, empreinte SHA-256, journal des rapports et vérification d'authenticité dans
l'administration.

### Simulateur de paie
« 💼 Simulateur de paie » : brut ou net, et en un coup d'œil brut, CNSS, AMO, IR, net, coût employeur
(barème IR 2026, frais professionnels 35 % / 25 %), avec le bulletin détaillé.

### Fiches de synthèse (`ia_aissa/fiches.py`)
« Parle de la TVA au Maroc », « c'est quoi l'IS », « explique la paie », « TVA ? » : sans grand moteur, elle
rassemble tout ce qu'elle sait en un exposé (définition, taux 2026 de sa base, exemples de ses matières, calcul
d'exemple, évolution, puis « Ce que disent mes lectures » avec les sources). Pour une de ses matières (« parle des
dynasties », « des incoterms »), elle présente la matière avec un exemple de chaque réponse. Une question précise
(« tva dyal dwa ») garde sa réponse précise.

### Pensée propre : conversation
« explique plus », « pourquoi » reprennent la question précédente en détail ; « non, c'est … » devient une
correction révisée aussitôt ; « non », « ok », « tu dois apprendre » ont une vraie réponse ; sous 50 % de
confiance, elle demande de préciser au lieu de répondre au hasard. Paie : salaire net → brut (dichotomie),
bulletin de paie détaillé, et optimisation légale avec indemnités exonérées (transport 500 DH/mois en ville,
panier 30 DH/jour), en signalant ce que l'on perd en droits CNSS.

## Atelier de prononciation en darija (`ia_aissa/voix.py`)

« Apprends-moi à dire… en darija » ouvre l'atelier : IA AISSA prononce une phrase du quotidien professionnel
(facture, devis, réunion, budget… avec son sens en français), vous la répétez, le navigateur la transcrit et la
note sur 100. Chaque essai est gardé avec votre compte : moyenne des 5 derniers essais, progression par rapport
aux 5 précédents et courbe de vos scores.
30 phrases professionnelles (bureau, banque, administration, douane). Le thème se choisit dans le chat (« apprends-moi le darija de la banque »), et l'élève peut aussi donner sa propre phrase (« apprends-moi à dire : wach kayn chi bank 9rib ? », « … à dire en anglais : … ») : elle est lue par la voix de sa langue et notée comme les autres. Sous l'atelier, la moyenne des 10 derniers essais de chaque thème (« douane 45/100 · banque 72/100 ») désigne le thème à travailler. Répétition espacée : l'atelier vous redonne la phrase où votre score récent est le plus faible (jamais celle que
vous venez d'essayer), et l'affiche aussi en écriture arabe (« شكرا على الخدمة ديالكم »).
Sous 70/100, l'atelier fait répéter mot par mot : chaque mot raté est relu seul, lentement (0,5 × la vitesse
choisie), avec un bouton « 🔁 Mot par mot » pour recommencer ; un clic sur un mot souligné le relit.
Lu en écriture arabe, chaque mot raté porte sa forme latine à côté (« الخدمة — l'khedma »).
Les mots ratés sont gardés : « mes mots difficiles » dans le chat ouvre une série faite des mots le plus
souvent ratés dans les 30 derniers essais (un mot réussi depuis compte moins).
Une phrase vraiment française ou anglaise est prononcée par la voix fr-FR ou en-US, pas par la voix marocaine
(un mot emprunté, comme « la facture » dans une phrase darija, ne change pas la voix).

Sur téléphone : vérifié en 360 px (petits Android) et en paysage, où l'alien entier est réduit au-dessus de la barre de
saisie ; dès 6 messages, un bouton ⬆️👽 ramène à l'alien. Texte saisi et invites (« Écris ou parle… ») ont un contraste
d'au moins 4,5:1, aussi quand le téléphone est en mode sombre (le thème clair est imposé). Légendes, pilules (rôle, « Chat / Simulations »), indicateur de méta-conscience et boutons « Écouter » aussi (mesuré dans Chromium le 31/12/2026).

Coefficients du profit foncier (`ia_aissa/coefficients_fonciers.py`, CGI art. 65-II) : tableau 2026 vérifié sur le
Bulletin officiel n° 7488 (arrêté n° 230-26) ; chaque
année, l'administrateur colle le nouveau tableau (arrêté de février) avec sa source, il est vérifié puis gardé ; les
anciens tableaux restent pour les ventes des années passées. Dès le 1er mars, tant que le tableau de l'année manque,
un rappel apparaît dans les alertes de l'administration.
Comptes courants d'associés : taux maximum des intérêts déductibles de l'année (2,15 % pour 2026, arrêté n° 231-26,
BO n° 7488) dans le chat et, dans la simulation IS, part déductible et part réintégrée (capital libéré, plafond du capital).

Taux par exercice (`ia_aissa/taux_exercice.py`) : les taux transitoires de l'IS 2023-2026 (note circulaire DGI n° 733)
et ceux de la TVA des produits de la réforme 2024-2026 (note circulaire DGI n° 735), par catégorie et par tranche.
« taux IS 2024 », « TVA sur 1000 DH d'électricité en 2025 » : la réponse cite le taux de l'exercice et sa source. « Taux de l'IS en 2024 » reçoit le tableau des taux par tranche de bénéfice de l'exercice, entre le précédent et le suivant. La simulation IS couvre aussi 2020 et 2021 : barème progressif de l'époque (10 %, 20 %, 31 % ; 28 % pour l'industrie sous 100 MDH ; 37 % crédit et assurances), calculé tranche par tranche, lu dans l'édition 2021 du CGI (DGI) le 01/01/2027.
Cotisation minimale (CGI, art. 144-I-D) exercice par exercice de 2020 à 2026 (LF 2020, notes circulaires n° 732 et
733, CGI 2026) : « cotisation minimale 2021 sur 2 000 000 DH » donne le taux, le montant et l'historique.

Articles du CGI (`ia_aissa/cgi_2026.py`) : intitulé et livre de chaque article cité (92 articles : 50 vérifiés le 21/11/2026, 42 ajoutés les 31/12/2026 et 01/01/2027), relus dans le PDF
officiel de l'édition 2026 (numérotation inchangée ; l'article 98 est abrogé). Un test refuse toute citation d'un
article absent ou abrogé. Dans le chat, « que dit l'article 99 du CGI ? » reçoit d'abord l'intitulé, le livre et le
lien du PDF officiel, puis le début de l'article lu mot pour mot si le PDF du CGI 2026 est dans la bibliothèque.
De même, « quels sont les taux de TVA en 2026 ? » (ou de l'IS, ou le barème de l'IR) reçoit le barème vérifié de l'année,
avec sa base légale et ses sources, avant toute lecture ; une année non vérifiée est signalée, jamais inventée.

Articles du Code du travail (`ia_aissa/code_travail.py`) : « que dit l'article 53 du Code du travail ? » reçoit la place de l'article dans le code (livre, titre, chapitre, section — les articles n'ont pas d'intitulé propre), relevée le 31/12/2026 dans la version consolidée du ministère de la Justice (adala.justice.gov.ma, au 26/10/2011, articles 1 à 589), le lien du texte officiel, puis l'article lu s'il est dans la bibliothèque ; il rappelle que des lois plus récentes ont pu en modifier le contenu.

Rappel des échéances : dans « Mes impôts et déclarations (calendrier) », le bouton « 💾 Retenir mon profil » garde votre
statut et vos chiffres ; demandez ensuite dans le chat « qu'est-ce que je dois payer ce mois-ci ? » (ou « chno khassni
nkhalles ? ») : échéances du mois, montants estimés, base légale et prochaine échéance.
« j'ai payé la CNSS » coche l'échéance du mois (plus rappelée), « annule mon dernier paiement » la décoche ; à
l'ouverture, une ligne ⏰ signale une échéance non payée à moins de 5 jours.
Dans la simulation, la colonne « ✅ Payée » du calendrier se coche et se décoche : c'est la même liste que dans le chat. En tête, un résumé dit « X échéances payées sur Y cette année, Z DH déjà versés (estimés) ; reste … à verser ».
Le profil peut inclure le loyer versé à un propriétaire particulier et les honoraires versés à des personnes
physiques : les retenues à la source (10 % ou 15 %, CGI art. 157 et 160 bis) et leurs déclarations entrent dans le calendrier.
Les loyers et honoraires HT versés à une société soumise à l'IS entraînent la retenue de 5 % de la loi de finances
2026 quand le chiffre d'affaires du dernier exercice clos atteint le seuil du moment : 500 MDH dès juillet 2026, 350 MDH
en 2027, 200 MDH dès 2028 (CGI 2026, art. 157-I et 247-XXXXVI, relu le 01/01/2027 ; versement avant la fin du mois
suivant, art. 174-V).
La taxe professionnelle y figure aussi : déclaration des éléments imposables chaque 31 janvier (loi 47-06, art. 13),
exonération de 5 ans à compter de l'année du début d'activité (art. 6), inscription dans les 30 jours du début
d'activité (art. 12) et, chaque 31 janvier, déclaration de chômage d'établissement pour la taxe professionnelle et la
taxe de services communaux (art. 15, modèle ADC180), à faire seulement en cas de chômage.

Démarrage rapide : PyTorch n'est importé qu'au premier cerveau utilisé (`ia_aissa/reseaux.py`) ; la page s'affiche
sans l'attendre.

Sauvegarde et santé (`ia_aissa/sauvegarde.py`) : dans l'administration, « 💾 Sauvegarde de la mémoire » télécharge
toutes les tables (JSON compressé ; restauration dans une base vide en ligne de commande) et « 🩺 Santé du serveur »
montre (avec la courbe heure par heure de la mémoire sur 14 jours et une alerte quand elle monte vers la saturation ;
l'alerte allumée, IA AISSA libère d'abord seule les cerveaux les moins utilisés, puis l'index de lecture, avant tout redémarrage)
mémoire, disque, modules chargés, index de lecture (passages et mémoire estimée) et passages gardés (lus
sur le web ou donnés) ; au-delà de 60 000 passages, un avertissement apparaît (rien n'est oublié sans décision), et dès que ce seuil est prévu à moins de 30 jours au rythme récent, un avertissement jaune le dit en haut du tableau de bord. Un point par jour (passages,
mémoire de l'index) trace la croissance de la bibliothèque et la date prévue du seuil, au rythme des 30 derniers jours. Sur un serveur dédié, deploy/sauvegarde.sh fait chaque
nuit un pg_dump (30 jours gardés).
Sauvegarde automatique hebdomadaire vers un stockage objet compatible S3 (AWS S3, Neon Object Storage, R2…) : ajoutez
dans les Secrets de Streamlit Cloud SAUVEGARDE_S3_ENDPOINT, SAUVEGARDE_S3_BUCKET, SAUVEGARDE_S3_CLE, SAUVEGARDE_S3_SECRET
(et SAUVEGARDE_S3_REGION) ; chaque sauvegarde est d'abord restaurée dans une base de test, puis envoyée si tout y est.
Le stockage garde les 8 dernières (les plus anciennes sont supprimées par une requête signée) et, une fois par mois, la
dernière est relue dans le stockage lui-même et restaurée dans une base de test ; le résultat s'affiche dans l'administration.
Le panneau « ⏱️ Temps d'ouverture des pages » garde chaque soir (après 20 h, heure du Maroc — GMT depuis le
20/09/2026) le résumé de la journée en base, pour suivre la tendance d'un redémarrage à l'autre (avec, pour les réponses, la part du grand moteur et de la pensée propre, tracée jour après jour) ; il donne aussi le
temps d'import de chaque gros module (pandas, numpy,
PyTorch…) mesuré dans le serveur : l'accueil s'ouvre sans pandas ni PyTorch, chargés à leur premier usage. Au démarrage, un fil charge d'avance la voix
(edge-tts, quelques secondes à froid), puis les SDK des moteurs ; leurs durées s'affichent sous le démarrage à froid. Chaque démarrage à froid (date du Maroc, secondes, pré-chauffage) est gardé en base, les 60 derniers, et tracé en courbe dans l'administration. Les cerveaux d'école sont gardés
en mémoire en float16 (moitié moins de mémoire, examen identique) ; les fichiers et les révisions restent en float32.
L'int8 a été mesuré (11/12/2026) et écarté : deux fois plus lent que le float16 sur ces petits réseaux, et moins juste pour 15 cerveaux.
Pour les réponses, le tableau sépare l'attente du grand moteur (appels réseau) de la pensée propre (cerveaux, lecture,
calculs) ; l'alerte 🐌 dit lequel des deux ralentit.

Comparer jusqu'à trois scénarios : sous chaque simulation, « 📌 Garder comme scénario A » (puis B), changez vos
chiffres, et IA AISSA met les scénarios côte à côte (avec un graphique des résultats en DH) avec les écarts et dit lequel est le plus avantageux selon le critère de la simulation
(total remboursé, VAN, impôt dû, net pour le vendeur…), dans un rapport de comparaison en PDF et Excel. Pour les choix à
arbitrer (acheter ou louer, masse salariale), il montre le gagnant de chacun des deux critères qui s'opposent (effort mensuel ↔
patrimoine, surcoût ↔ gain net du salarié) au lieu d'un seul verdict.
Chaque scénario peut porter un nom (« banque X », « banque Y ») repris partout à la place de A, B, C ; les scénarios
gardés restent en mémoire pour la visite suivante (même personne, même appareil) jusqu'à « 🗑️ Oublier les scénarios ».

Loi de finances (`ia_aissa/lecture_loi.py`) : chaque janvier, l'administrateur dépose la loi de finances en PDF ;
IA AISSA propose les taux et seuils qui ont changé, les déductions de l'IR (frais professionnels par tranche, plafond,
réduction pour charges de famille et son plafond) et le nouveau barème de l'IR s'il change (article et extrait à
l'appui) — un PDF scanné est lu par reconnaissance de caractères (Tesseract, installé par packages.txt) ; au-delà de
10 pages, une passe rapide en basse résolution ne retient que les pages qui parlent d'impôts —, appliqués
seulement après validation.

Voix : une réponse mixte (darija, français, anglais, espagnol…) est lue phrase par phrase, chacune avec la voix de sa
langue.

Orientation : une situation décrite dans le chat (« bghit nbi3 dar », « SARL ou auto-entrepreneur ? », « combien je
touche si je démissionne ? ») mène à la bonne simulation, avec un bouton pour l'ouvrir (même quand c'est le grand moteur qui répond). Les chiffres de la question
la préremplissent (profit foncier : prix de vente, prix et année d'acquisition ; capacité d'emprunt : revenu et durée ;
indemnité de licenciement : ancienneté ; amortissement : valeur et durée ; solde de tout compte : salaire, ancienneté et
motif ; remboursement anticipé : capital, taux, durée en mois et montant remboursé par avance ; seuil de rentabilité :
prix, coût variable et charges fixes ; TVA due : TVA collectée et déductible), en français comme en darija (« chritha b
600.000 f 2008 … nbi3ha b 1,2 million »). Le bulletin de paie, la TVA due, le seuil de rentabilité et l'amortissement ont
aussi leurs pistes (« bghit ndir lpaie dyal lkhdama », « chhal dyal tva khassni nkhelles », « mn chhal ghadi nrbe7 »,
« kifach namorti tomobil ») ; une demande d'explication (« c'est quoi le point mort ? ») reste aux fiches.

Définitions : « c'est quoi le seuil de rentabilité ? », « chno howa lbfr », « شنو هو الBFR » reçoivent une définition
courte (seuil de rentabilité, point mort, marge sur coût variable, amortissement, BFR, fonds de roulement, trésorerie
nette, CAF, VAN, TRI, CPC, bilan, d'après le CGNC), avec la formule et le bouton de la simulation qui fait le calcul. Pour
un autre terme, IA AISSA ne répond par son cerveau d'école que s'il est sûr à 80 % ; sinon il avoue et note la question.

## L'assistante conversationnelle (`ia_aissa/assistant.py`)

- Trois moteurs au choix dans la barre latérale, avec les mêmes connaissances, outils et mémoire :
  **Claude Opus 5.5** (par défaut ; réflexion adaptative et repli automatique `fallbacks: "default"`
  si une demande est refusée), **GPT-4o** (OpenAI) et **MiniMax-M3** (API compatible OpenAI,
  `https://api.minimax.io/v1`, raisonnement conservé d'un tour à l'autre). On peut changer de moteur
  en pleine conversation.
- Outils : calculs exacts (IR, IS, TVA, paie, VAN, seuil de rentabilité, droits de douane, quantité
  de Wilson, crédit, statistiques, BCG) et consultation des cerveaux d'école d'IA AISSA, qu'elle vérifie avant de répondre.
- Voix : la parole est transcrite par Whisper sur le serveur ; les réponses sont dites par des voix
  neuronales (dont marocaines `ar-MA`, via edge-tts) ou, à défaut, par les voix du navigateur.
  La voix se fabrique après l'affichage de la réponse : sous l'alien, « 🔊 La voix arrive… » le dit (avec le temps
  restant au plus, après 4 s), jusqu'à ce qu'elle soit lue ; au-delà de 12 s, la voix du navigateur prend le relais
  (ou tout de suite avec le bouton « ⏹ Ne pas attendre »).
  L'administration (Santé → Temps d'ouverture) montre, pour le jour, le temps moyen, médian et le pire cas jusqu'au
  premier son, et les voix manquées, pour régler ce délai d'après les vrais temps.
  Une réponse de plusieurs phrases commence par la première, fabriquée et lue seule pendant que la suite se
  fabrique ; dès qu'elle est prête, la suite est confiée à la file de sons de l'alien, qui l'enchaîne à la fin de la
  première phrase sans recharger son cadre (donc sans blanc entre les deux). Si la voix de la suite n'arrive pas à
  temps, c'est le texte de la suite seul que la voix du navigateur lit, sans redire la première phrase.

## Mémoire des conversations (`ia_aissa/memoire.py`)

- **Conversations** : chaque échange est enregistré ; la barre latérale de 💬 liste vos conversations
  pour les reprendre là où vous les avez laissées, ou les supprimer.
- **Souvenirs** : IA AISSA retient d'elle-même ce que vous lui apprenez de durable (métier, entreprise,
  niveau d'études, langue préférée…) et s'en sert dans toutes les conversations suivantes.
  Vous pouvez les consulter, en ajouter et les effacer (« 🧠 Ce dont IA AISSA se souvient »).
- Chaque utilisateur autorisé a sa propre mémoire, invisible des autres.

Sur Streamlit Cloud, le disque est effacé à chaque redémarrage : pour une mémoire durable, créez une
base PostgreSQL gratuite ([Neon](https://neon.tech) ou [Supabase](https://supabase.com)) et collez
son adresse **telle quelle** (`postgresql://…`) dans les secrets (`MEMOIRE_URL`, voir ci-dessous).
Les pages 👋 et 💬 indiquent l'état : 🟢 mémoire durable connectée, 🔴 adresse erronée (avec la cause),
⚠️ mémoire temporaire (avec la marche à suivre). Testé sur PostgreSQL 16 : tout revient après un
redémarrage, y compris les cerveaux révisés. Sans ce secret, la mémoire est un fichier SQLite local.
Base injoignable (quota Neon dépassé, panne) : les visiteurs voient une ligne discrète « 🟠 Mémoire temporaire… tes
conversations y seront recopiées à son retour, sauf si je redémarre d'ici là », et une nouvelle connexion est tentée
en arrière-plan au plus tous les quarts d'heure ; dès que la base répond, les conversations écrites pendant la panne
y sont recopiées (dates comprises, sans doublon) et IA AISSA la retrouve sans redémarrage. Chaque panne (début, fin,
cause, conversations recopiées) est notée dans la base à son retour ; l'administration en montre l'historique
(« 🔌 Pannes de la base » : nombre et durée sur 30 jours, dont celles dues au quota).

## Administration dans l'application (`ia_aissa/admin.py`)

Dans ⚙️ Réglages → 🛡️ Administration, sans passer par Streamlit Cloud :

1. **Créer l'administrateur** : votre prénom et un mot de passe (8 caractères au moins). Ce compte est à la fois
   votre compte de connexion et le compte administrateur : connecté avec lui, vous êtes administrateur d'office.
   L'appareil reste connecté (jeton dans le stockage local du navigateur) jusqu'à « Se déconnecter ».
   Un administrateur créé avant cette version est relié à votre compte à sa prochaine connexion.
2. **Clés API de l'application** (Claude, GPT-4o, MiniMax) : valables sur tous les appareils et pour le
   broutage autonome ; affichées masquées.
3. **Personnes autorisées** : prénom + mot de passe ; dès qu'une personne est ajoutée, l'accès est réservé
   (ajoutez-vous vous-même en premier).
4. **Broutage autonome** : marche/arrêt et nombre de repas par jour.

**Clé API personnelle** : une personne connectée qui coche « Ne jamais oublier ma clé » la retrouve sur tous
ses appareils et après chaque nouvelle session (gardée avec son compte dans la base de mémoire, et dans le
stockage local de l'appareil). Les cookies ne sont pas utilisés : Streamlit Cloud ne les transmet pas à l'application.

Les mots de passe ne sont jamais gardés en clair (empreintes PBKDF2). Les réglages sont dans la base de mémoire :
durables avec `MEMOIRE_URL`, effacés au redémarrage sinon. Les secrets de Streamlit Cloud restent prioritaires.

## Accès réservé et secrets

Sur Streamlit Cloud : *Settings → Secrets* (en local : `.streamlit/secrets.toml`, jamais commité) :

```toml
ANTHROPIC_API_KEY = "sk-ant-..."     # Claude
OPENAI_API_KEY = "sk-..."            # GPT-4o (facultatif)
MINIMAX_API_KEY = "..."              # MiniMax (facultatif)
MEMOIRE_URL = "postgresql://utilisateur:motdepasse@hote/base?sslmode=require"   # adresse copiée de Neon

[utilisateurs]          # seules ces personnes peuvent parler avec IA AISSA
Aissa = "mot-de-passe-d-aissa"
Karim = "mot-de-passe-de-karim"
```

La reconnaissance du visage (page 👋) se fait dans le navigateur et l'empreinte reste sur l'appareil.
Une photo pouvant tromper une caméra, c'est le mot de passe qui protège réellement l'accès.

## Base de connaissances marocaine

Les taux (IR, IS, TVA, CNSS/AMO, sociétés, auto-entrepreneur) ont été vérifiés le 29/10/2026 pour
l'exercice 2026 auprès de sources secondaires. **À confirmer avec le CGI (DGI) et la CNSS avant
tout usage réel, et à mettre à jour à chaque loi de finances** dans `ia_aissa/connaissances.py`.

---

# Contrôle de gestion IA

Un agent **« tabula rasa »** naît sans aucune connaissance en contrôle de gestion et apprend seul,
par essais, récompenses et pénalités, à surveiller les écarts budgétaires d'une entreprise.

> Moins d'espace, plus d'intelligence : un cerveau de quelques kilo-octets qui compense
> sa petite taille par une méthode d'apprentissage (mémoire profonde + renforcement).

## Fonctionnement

1. **Données** : vous importez un fichier CSV ou Excel (budget, réalisé, revenus par centre et par période).
2. **Perception** : chaque ligne devient 4 signaux : écart %, tendance de l'écart, marge %, ratio coûts/revenus.
3. **Décision** : l'agent choisit l'une de ces actions :
   - 🚨 **Alerte écart** : dérive grave (écart > 10 %, ou > 3 % et en forte hausse)
   - ✂️ **Optimiser coûts** : dérive modérée (écart entre 3 % et 10 %)
   - ✅ **Statu quo** : situation sous contrôle
4. **Apprentissage** : Deep Q-Network avec mémoire profonde (*replay memory*), réseau cible
   et exploration ε-greedy (la « curiosité »). L'agent démarre au hasard (~35 % de bonnes
   décisions) et atteint en général plus de 90 % après 30 générations.
5. **Tableau de bord** : indicateurs, courbes d'écarts par centre, courbe de croissance de
   l'intelligence, tableau des décisions avec niveau de confiance, export CSV, sauvegarde du modèle.

## Installation et lancement

```bash
pip install -r requirements.txt
streamlit run controle_gestion_ia.py
```

Sans fichier importé, l'application utilise des données d'exemple (4 centres × 36 mois).

## Montage à partir de données brutes, quelle que soit leur structure

Le module `montage.py` construit le contrôle de gestion à partir du fichier tel qu'il sort
de votre comptabilité ou de votre tableur :

| Structure reconnue | Exemple fourni |
|---|---|
| **Journal / grand livre** : date, compte, libellé, section analytique, débit/crédit ou montant | `exemples/journal_comptable.csv` |
| **Tableau mensuel** : mois en colonnes (Janv, Févr… / 2024-01… / M01…), une ligne par centre | `exemples/suivi_budgetaire_2024.xlsx` |
| **Tableau par indicateurs** : colonnes budget, réel, CA | `exemples/tableau_indicateurs.csv` |

Ce que le montage gère automatiquement :
- **lignes de titre** au-dessus du tableau, **lignes de total** (exclues), plusieurs **feuilles** Excel ;
- **noms de colonnes** variés, avec ou sans accents (`Budget prévu`, `Réalisé`, `CA`, `Section analytique`…) ;
- **montants** au format français (`1 234,56 €`, `(500)`), CSV séparés par `;` ou `,`, encodage Windows ;
- **scénario budget / réel** déduit d'une colonne « Type », du libellé des lignes, de l'en-tête des mois
  ou du **nom de la feuille** (« Budget 2024 », « Réalisé 2024 ») ;
- **plan comptable** : classe 6 = charges, classe 7 = produits, comptes de bilan ignorés ;
- **revenus sans centre** (ligne « Chiffre d'affaires ») répartis au prorata des charges ;
- **budget absent** : budget de référence reconstruit (même mois N-1, sinon moyenne des 3 mois précédents).

Dans l'application, un panneau **« Montage »** affiche la structure détectée, le rôle de chaque
colonne (modifiable), un rapport de montage et le tableau obtenu, téléchargeable en CSV.

Tests : `pip install pytest && pytest tests` (montage, connaissances, école, voix, mémoire, corrections).

## Limites à connaître

L'agent n'invente pas le contrôle de gestion : il **découvre par lui-même les règles de
récompense** définies dans `RECOMPENSES` et `classer_situation()` (seuils `SEUIL_ALERTE`,
`SEUIL_VIGILANCE`). Pour adapter l'IA à votre entreprise, c'est là qu'il faut ajuster les
seuils, les actions et les récompenses.

## Mise en ligne (Streamlit Community Cloud)

1. Se connecter sur https://share.streamlit.io avec son compte GitHub.
2. **Create app** → *Deploy a public app from GitHub*.
3. Dépôt `IDRISSIIYSA/ia_aissa_assistant`, branche `main`, fichier `controle_gestion_ia.py`.
4. **Deploy**. Le fichier `requirements.txt` installe la version CPU (légère) de PyTorch.
