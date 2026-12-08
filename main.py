"""Point d'entrée : ouvre la fenêtre pygame et fait tourner la boucle principale."""

import pygame

from simulateur import config


def boucle_principale(nb_images_max: int | None = None) -> None:
    """Ouvre la fenêtre et tourne jusqu'à la fermeture.

    `nb_images_max` permet d'arrêter la boucle automatiquement (utile pour les tests).
    """
    pygame.init()
    ecran = pygame.display.set_mode((config.LARGEUR_FENETRE, config.HAUTEUR_FENETRE))
    pygame.display.set_caption(config.TITRE)
    horloge = pygame.time.Clock()
    police = pygame.font.Font(None, 28)

    en_cours = True
    nb_images = 0
    while en_cours:
        for evenement in pygame.event.get():
            if evenement.type == pygame.QUIT:
                en_cours = False
            elif evenement.type == pygame.KEYDOWN and evenement.key == pygame.K_ESCAPE:
                en_cours = False

        ecran.fill(config.COULEUR_FOND)
        texte = police.render(config.TITRE, True, config.COULEUR_TEXTE)
        ecran.blit(texte, (20, 20))
        pygame.display.flip()
        horloge.tick(config.IMAGES_PAR_SECONDE)

        nb_images += 1
        if nb_images_max is not None and nb_images >= nb_images_max:
            en_cours = False

    pygame.quit()


if __name__ == "__main__":
    boucle_principale()
