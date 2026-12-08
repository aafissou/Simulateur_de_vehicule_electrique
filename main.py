"""Point d'entrée : fenêtre pygame et boucle principale de l'application."""

import pygame

from simulateur import config
from simulateur.composants import Montage
from simulateur.editeur import Editeur


class Application:
    def __init__(self) -> None:
        pygame.init()
        self.ecran = pygame.display.set_mode((config.LARGEUR_FENETRE, config.HAUTEUR_FENETRE))
        pygame.display.set_caption(config.TITRE)
        self.horloge = pygame.time.Clock()
        self.montage = Montage()
        self.editeur = Editeur(self.montage)
        self.en_cours = True

    def gerer_evenements(self) -> None:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                self.en_cours = False
            else:
                self.editeur.gerer_evenement(ev)

    def dessiner(self) -> None:
        self.ecran.fill(config.COULEUR_FOND)
        self.editeur.dessiner(self.ecran)
        pygame.display.flip()

    def executer(self, nb_images_max: int | None = None) -> None:
        """Boucle principale. `nb_images_max` arrête la boucle (utile pour les tests)."""
        nb_images = 0
        while self.en_cours:
            self.gerer_evenements()
            self.dessiner()
            self.horloge.tick(config.IMAGES_PAR_SECONDE)
            nb_images += 1
            if nb_images_max is not None and nb_images >= nb_images_max:
                self.en_cours = False
        pygame.quit()


def boucle_principale(nb_images_max: int | None = None) -> None:
    Application().executer(nb_images_max)


if __name__ == "__main__":
    boucle_principale()
