"""Constantes globales de l'application (fenêtre, disposition, couleurs)."""

# Fenêtre
LARGEUR_FENETRE = 1280
HAUTEUR_FENETRE = 720
TITRE = "Simulateur de véhicule électrique"
IMAGES_PAR_SECONDE = 60

# Disposition de l'écran : (x, y, largeur, hauteur)
ZONE_BARRE = (0, 0, 1280, 44)           # boutons
ZONE_PALETTE = (0, 44, 130, 676)        # composants à glisser
ZONE_EDITEUR = (130, 44, 770, 416)      # plan de montage
ZONE_PANNEAU = (900, 44, 380, 416)      # propriétés et messages
ZONE_ROUTE = (130, 460, 770, 260)       # vue du véhicule sur la route
ZONE_GRAPHES = (900, 460, 380, 260)     # graphiques temps réel

# Couleurs (R, V, B)
COULEUR_FOND = (30, 32, 38)
COULEUR_ZONE = (40, 43, 51)
COULEUR_BORD = (70, 74, 86)
COULEUR_TEXTE = (220, 220, 220)
COULEUR_TEXTE_DISCRET = (140, 145, 155)
COULEUR_SELECTION = (255, 200, 60)
COULEUR_BORNE = (200, 200, 210)
COULEUR_BORNE_SURVOL = (255, 255, 255)
COULEUR_FIL = (150, 150, 160)
COULEUR_COURANT = (80, 200, 255)
COULEUR_ERREUR = (240, 90, 80)
COULEUR_AVERTISSEMENT = (240, 180, 70)
COULEUR_OK = (110, 200, 120)

COULEURS_COMPOSANTS = {
    "batterie": (90, 160, 90),
    "interrupteur": (130, 130, 150),
    "moteur": (80, 130, 200),
    "lampe": (200, 170, 60),
    "resistance": (170, 110, 80),
    "chassis": (110, 110, 120),
    "roue": (60, 60, 66),
    "capteur": (150, 100, 180),
    "controleur": (60, 150, 150),
}
