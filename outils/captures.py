"""Génère les captures d'écran du README dans docs/ (fonctionne sans écran).

Usage : SDL_VIDEODRIVER=dummy python outils/captures.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pygame  # noqa: E402

import main  # noqa: E402
from simulateur.composants import Batterie, Borne, Controleur, Interrupteur  # noqa: E402

DOCS = Path(__file__).resolve().parent.parent / "docs"


def capture(app, nom: str) -> None:
    app.dessiner()
    pygame.image.save(app.ecran, str(DOCS / nom))
    print("→", DOCS / nom)


def simuler(app, secondes: float) -> None:
    for _ in range(round(secondes * 60)):
        app.mettre_a_jour(1 / 60)


def main_captures() -> None:
    DOCS.mkdir(exist_ok=True)
    app = main.Application()
    app.charger(main.FICHIER_EXEMPLE)
    app.editeur.message = ""

    # 1. Éditeur, interrupteur ouvert
    simuler(app, 0.1)
    capture(app, "capture_editeur.png")

    # 2. En route : interrupteur fermé, batterie sélectionnée
    (inter,) = app.montage.de_type(Interrupteur)
    inter.basculer()
    app.editeur.selection = app.montage.de_type(Batterie)[0]
    app.lancer()
    simuler(app, 18.0)
    capture(app, "capture_simulation.png")

    # 3. Court-circuit
    app.reinitialiser()
    bat = app.montage.de_type(Batterie)[0]
    app.montage.relier(Borne(bat.id, "+"), Borne(bat.id, "-"))
    app.editeur.structure_modifiee = True
    app.editeur.selection = None
    simuler(app, 0.1)
    capture(app, "capture_court_circuit.png")

    # 4. Régulateur PID
    app.charger(main.DOSSIER_VEHICULES / "regulateur_pid.json")
    app.editeur.message = ""
    (inter,) = app.montage.de_type(Interrupteur)
    inter.basculer()
    app.editeur.selection = app.montage.de_type(Controleur)[0]
    app.lancer()
    simuler(app, 25.0)
    capture(app, "capture_pid.png")
    pygame.quit()


if __name__ == "__main__":
    main_captures()
