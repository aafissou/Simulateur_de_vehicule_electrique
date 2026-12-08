# Cahier des charges : Simulateur de véhicule électrique « bac à sable »

## 1. Objectif
Créer un simulateur 2D où l'on assemble un véhicule à partir de composants électriques et mécaniques reliés par des fils, puis où l'on lance la simulation pour voir le véhicule rouler et réagir. Le comportement du véhicule doit découler du circuit : si un fil est coupé ou mal branché, le véhicule ne se comporte pas pareil.

## 2. Contexte et intérêt portfolio
Montre : simulation de circuits électriques, physique, programmation d'une application interactive, architecture logicielle, tests, et lien direct avec l'embarqué et l'automobile. Le résultat se présente très bien en vidéo.

## 3. Périmètre
Inclus : éditeur de composants et de fils, calcul du circuit, physique du véhicule, affichage en temps réel, sauvegarde et chargement d'un véhicule, graphiques de mesure.
Exclus : 3D, multijoueur, vrai matériel, circuits alternatifs (on reste en courant continu).

## 4. Technologies
Python 3.10+, numpy (calcul du circuit), pygame (fenêtre et interface), pymunk (physique 2D) ou physique écrite à la main, pytest, Git/GitHub.
Piste d'extension : version JavaScript dans le navigateur, pour l'héberger dans le portfolio.

## 5. Exigences fonctionnelles

### Éditeur
- F1. Palette de composants : batterie, interrupteur, moteur DC, lampe (résistance), résistance, châssis, roues.
- F2. Poser un composant par glisser-déposer, le déplacer, le supprimer.
- F3. Relier deux bornes par un fil (clic sur une borne, puis sur l'autre). Supprimer un fil.
- F4. Sauvegarde et chargement d'un véhicule dans un fichier JSON.

### Calcul du circuit
- F5. Construire le circuit à partir des fils et composants, et calculer tensions et courants par la méthode des nœuds (analyse nodale modifiée) avec numpy.
- F6. Composants modélisés : source de tension avec résistance interne, interrupteur (ouvert ou fermé), résistance, lampe, moteur DC (résistance d'induit et force contre-électromotrice proportionnelle à la vitesse).
- F7. Détection des erreurs : circuit ouvert, court-circuit, borne non connectée. Affichage d'un message clair à l'utilisateur.

### Physique du véhicule
- F8. Couple du moteur proportionnel au courant, transmis aux roues. Le véhicule avance avec masse, frottement de roulement et traînée.
- F9. Terrain simple : route plate, pente réglable, quelques bosses.
- F10. Le moteur renvoie sa vitesse au calcul électrique (force contre-électromotrice), donc le courant diminue quand le véhicule accélère.

### Simulation et affichage
- F11. Boutons Lancer, Pause, Réinitialiser.
- F12. Mise en évidence des fils parcourus par un courant (couleur ou épaisseur selon l'intensité), lampe qui s'allume.
- F13. Graphiques en temps réel : vitesse, courant de la batterie, tension, charge restante de la batterie.
- F14. Batterie à capacité limitée : le véhicule s'arrête quand elle est vide.

### Étape suivante (une fois le noyau terminé)
- F15. Capteur de vitesse et microcontrôleur simple, programmable dans un petit langage ou en Python, pour piloter le moteur.
- F16. Régulateur de vitesse PID réutilisant le travail du projet 1.

## 6. Exigences non fonctionnelles
- Architecture en modules séparés : `circuit.py` (calcul électrique), `composants.py`, `physique.py`, `editeur.py`, `affichage.py`, `main.py`. Le calcul du circuit ne dépend pas de l'interface.
- Tests automatiques du calcul du circuit contre des résultats connus (voir section 9).
- Fluidité : au moins 30 images par seconde avec un véhicule de 15 composants.
- Code commenté en français, README clair avec captures et une vidéo.

## 7. Livrables
Dépôt GitHub avec le code et les tests, un exemple de véhicule enregistré, un GIF ou une vidéo de démonstration, et un README avec l'architecture et les équations utilisées.

## 8. Étapes
1. Structure du projet et fenêtre pygame vide.
2. Composants et fils (sans calcul), éditeur avec glisser-déposer.
3. Calcul du circuit sur des cas simples (batterie + résistance), avec tests.
4. Ajout de l'interrupteur, de la lampe et du moteur DC (circuit complet).
5. Physique du véhicule et lien avec le moteur.
6. Affichage du courant, graphiques, batterie limitée.
7. Sauvegarde JSON, gestion des erreurs, README et vidéo.
8. Extensions F15 et F16.

## 9. Critères de réussite
- Les tests du calcul de circuit passent. Exemples : une batterie de 12 V sur une résistance de 6 Ω donne 2 A ; deux résistances en série ou en parallèle donnent les valeurs théoriques ; un circuit ouvert donne un courant nul.
- Un véhicule composé de batterie, interrupteur, moteur et roues avance quand l'interrupteur est fermé et s'arrête quand on l'ouvre.
- Le courant du moteur diminue quand la vitesse augmente.
- Un court-circuit ou une borne libre produit un message d'erreur et pas un plantage.
- Un véhicule sauvegardé se recharge à l'identique.

## 10. Pistes d'extension
Panneau solaire, deuxième moteur et direction, capteur de distance, niveaux avec défis (monter une pente, parcourir une distance avec une batterie donnée), version web.
