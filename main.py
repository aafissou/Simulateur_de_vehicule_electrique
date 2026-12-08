"""Point d'entrée : fenêtre pygame et boucle principale de l'application.

Lancement : `python main.py [fichier.json]` (charge un véhicule sauvegardé).

Organisation de l'écran (voir `config.py`) :
  - barre d'outils en haut : Lancer / Pause / Réinitialiser, pente, bosses ;
  - à gauche la palette, au centre le plan de montage, à droite les propriétés ;
  - en bas la vue de la route et les graphiques.
"""

import sys
from pathlib import Path

import pygame

from simulateur import affichage, config
from simulateur.circuit import courants_fils, luminosite
from simulateur.composants import Batterie, Lampe, Montage
from simulateur.editeur import Editeur, PanneauProprietes
from simulateur.physique import Terrain
from simulateur.sauvegarde import ErreurSauvegarde, charger, sauvegarder
from simulateur.simulation import Historique, Simulation

PENTE_MAX = 15.0   # degrés
DOSSIER_VEHICULES = Path(__file__).parent / "vehicules"
FICHIER_SAUVEGARDE = DOSSIER_VEHICULES / "mon_vehicule.json"
FICHIER_EXEMPLE = DOSSIER_VEHICULES / "exemple.json"


class Application:
    def __init__(self, montage: Montage | None = None, terrain: Terrain | None = None) -> None:
        pygame.init()
        self.ecran = pygame.display.set_mode((config.LARGEUR_FENETRE, config.HAUTEUR_FENETRE))
        pygame.display.set_caption(config.TITRE)
        self.horloge = pygame.time.Clock()
        self.montage = montage or Montage()
        self.simulation = Simulation(self.montage, terrain or Terrain())
        self.editeur = Editeur(self.montage)
        self.panneau = PanneauProprietes(self.editeur)
        self.historique = Historique(duree=30.0)
        self.en_marche = False
        self.en_cours = True
        self.souris = (0, 0)
        self.index_exemple = 0
        self.boutons = self._creer_boutons()

    # ---- Barre d'outils --------------------------------------------------------------

    def _creer_boutons(self) -> list[affichage.Bouton]:
        y, h = 7, 30
        boutons = []
        x = 10

        def ajouter(libelle, action, largeur=110, actif=lambda: True):
            nonlocal x
            boutons.append(affichage.Bouton((x, y, largeur, h), libelle, action, actif))
            x += largeur + 8

        ajouter("Lancer", self.lancer, actif=lambda: not self.en_marche)
        ajouter("Pause", self.pause, actif=lambda: self.en_marche)
        ajouter("Réinitialiser", self.reinitialiser, largeur=130)
        x += 20
        ajouter("Pente −", lambda: self.changer_pente(-1.0), largeur=90)
        ajouter("Pente +", lambda: self.changer_pente(+1.0), largeur=90)
        ajouter("Bosses", self.basculer_bosses, largeur=90)
        x += 20
        ajouter("Sauvegarder", self.sauvegarder, largeur=120)
        ajouter("Charger", lambda: self.charger(FICHIER_SAUVEGARDE), largeur=90)
        ajouter("Exemple", self.exemple_suivant, largeur=90)
        return boutons

    def lancer(self) -> None:
        self.en_marche = True

    def pause(self) -> None:
        self.en_marche = False

    def reinitialiser(self) -> None:
        self.en_marche = False
        self.simulation.reinitialiser()
        self.historique.vider()

    def changer_pente(self, delta: float) -> None:
        terrain = self.simulation.terrain
        terrain.pente_deg = max(-PENTE_MAX, min(PENTE_MAX, terrain.pente_deg + delta))

    def basculer_bosses(self) -> None:
        terrain = self.simulation.terrain
        terrain.bosses = [] if terrain.bosses else Terrain.bosses_par_defaut()

    # ---- Fichiers --------------------------------------------------------------------

    def sauvegarder(self, chemin: Path = FICHIER_SAUVEGARDE) -> None:
        try:
            sauvegarder(chemin, self.montage, self.simulation.terrain)
            self.editeur.afficher_message(f"Véhicule sauvegardé dans {chemin.name}.")
        except OSError as erreur:
            self.editeur.afficher_message(f"Sauvegarde impossible : {erreur.strerror}.")

    def exemple_suivant(self) -> None:
        """Charge à tour de rôle les véhicules d'exemple du dossier `vehicules/`."""
        exemples = sorted(p for p in DOSSIER_VEHICULES.glob("*.json") if p != FICHIER_SAUVEGARDE)
        if not exemples:
            self.editeur.afficher_message("Aucun véhicule d'exemple dans vehicules/.")
            return
        self.charger(exemples[self.index_exemple % len(exemples)])
        self.index_exemple += 1

    def charger(self, chemin: Path) -> bool:
        """Remplace le véhicule par celui du fichier. Renvoie False (avec message) en cas d'échec."""
        try:
            montage, terrain = charger(chemin)
        except ErreurSauvegarde as erreur:
            self.editeur.afficher_message(str(erreur))
            return False
        self.montage = montage
        self.simulation = Simulation(montage, terrain)
        self.editeur.changer_montage(montage)
        self.historique.vider()
        self.en_marche = False
        self.editeur.afficher_message(f"Véhicule chargé : {Path(chemin).name}.")
        return True

    # ---- Boucle ----------------------------------------------------------------------

    def gerer_evenement(self, ev: pygame.event.Event) -> None:
        if ev.type == pygame.QUIT:
            self.en_cours = False
            return
        if ev.type == pygame.MOUSEMOTION:
            self.souris = ev.pos
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            for bouton in self.boutons:
                if bouton.contient(ev.pos):
                    bouton.cliquer()
                    return
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_SPACE:
            self.en_marche = not self.en_marche
            return
        if self.panneau.gerer_evenement(ev):
            return
        self.editeur.gerer_evenement(ev)

    def mettre_a_jour(self, dt: float) -> None:
        if self.editeur.structure_modifiee:
            self.editeur.structure_modifiee = False
            self.simulation.relire_montage()
        if self.en_marche:
            self.simulation.avancer(dt)
            self.historique.ajouter(self.simulation.temps, self.simulation.mesures())
        else:
            # À l'arrêt, on garde le circuit à jour (interrupteur basculé, etc.).
            self.simulation.actualiser_circuit()

    def dessiner(self) -> None:
        self.ecran.fill(config.COULEUR_FOND)
        for bouton in self.boutons:
            bouton.dessiner(self.ecran, bouton.contient(self.souris))
        etat = "EN MARCHE" if self.en_marche else "ARRÊT"
        affichage.texte(self.ecran, etat, (config.LARGEUR_FENETRE - 120, 14),
                        config.COULEUR_OK if self.en_marche else config.COULEUR_TEXTE_DISCRET, 22)
        resultat = self.simulation.resultat
        luminosites = {l.id: luminosite(l, resultat) for l in self.montage.de_type(Lampe)}
        charges = {b.id: self.simulation.charge(b) for b in self.montage.de_type(Batterie)}
        self.editeur.dessiner(self.ecran, luminosites, courants_fils(self.montage, resultat), charges)
        self.panneau.dessiner(self.ecran, self.simulation)
        affichage.dessiner_route(self.ecran, config.ZONE_ROUTE, self.simulation)
        affichage.dessiner_graphiques(self.ecran, config.ZONE_GRAPHES, self.historique)
        pygame.display.flip()

    def executer(self, nb_images_max: int | None = None) -> None:
        """Boucle principale. `nb_images_max` arrête la boucle (utile pour les tests)."""
        nb_images = 0
        while self.en_cours:
            for ev in pygame.event.get():
                self.gerer_evenement(ev)
            self.mettre_a_jour(1.0 / config.IMAGES_PAR_SECONDE)
            self.dessiner()
            self.horloge.tick(config.IMAGES_PAR_SECONDE)
            nb_images += 1
            if nb_images_max is not None and nb_images >= nb_images_max:
                self.en_cours = False
        pygame.quit()


def boucle_principale(nb_images_max: int | None = None, fichier: str | None = None) -> None:
    application = Application()
    if fichier:
        application.charger(Path(fichier))
    application.executer(nb_images_max)


if __name__ == "__main__":
    boucle_principale(fichier=sys.argv[1] if len(sys.argv) > 1 else None)
