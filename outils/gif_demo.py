"""Génère docs/demo.gif : le véhicule d'exemple démarre, roule sur les bosses, puis
l'interrupteur est ouvert et le véhicule s'arrête.

Nécessite Pillow (pip install pillow). Usage : SDL_VIDEODRIVER=dummy python outils/gif_demo.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pygame  # noqa: E402
from PIL import Image  # noqa: E402

import main  # noqa: E402
from simulateur.composants import Interrupteur, Lampe  # noqa: E402

SORTIE = Path(__file__).resolve().parent.parent / "docs" / "demo.gif"
IMAGES_PAR_SECONDE_GIF = 12
ECHELLE = 0.5


def image(app) -> Image.Image:
    app.dessiner()
    brut = pygame.image.tobytes(app.ecran, "RGB")
    img = Image.frombytes("RGB", app.ecran.get_size(), brut)
    taille = (round(img.width * ECHELLE), round(img.height * ECHELLE))
    return img.resize(taille, Image.LANCZOS).quantize(colors=128, method=Image.Quantize.MEDIANCUT)


def generer() -> None:
    app = main.Application()
    app.charger(main.FICHIER_EXEMPLE)
    app.editeur.message = ""
    app.editeur.selection = app.montage.de_type(Lampe)[0]
    (inter,) = app.montage.de_type(Interrupteur)
    pas = 60 // IMAGES_PAR_SECONDE_GIF
    images = []

    def filmer(secondes: float) -> None:
        for _ in range(round(secondes * IMAGES_PAR_SECONDE_GIF)):
            for _ in range(pas):
                app.mettre_a_jour(1 / 60)
            images.append(image(app))

    filmer(1.0)                 # interrupteur ouvert : rien ne bouge
    inter.basculer()
    app.lancer()
    filmer(10.0)                # démarrage, bosses
    inter.basculer()
    filmer(5.0)                 # interrupteur ouvert : roue libre puis arrêt
    images[0].save(SORTIE, save_all=True, append_images=images[1:], optimize=True,
                   duration=round(1000 / IMAGES_PAR_SECONDE_GIF), loop=0)
    pygame.quit()
    print(f"→ {SORTIE} ({len(images)} images, {SORTIE.stat().st_size // 1024} ko)")


if __name__ == "__main__":
    generer()
