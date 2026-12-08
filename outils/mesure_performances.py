"""Mesure du nombre d'images par seconde avec un véhicule de 15 composants.

Exigence du cahier des charges : au moins 30 images par seconde.
Usage : python outils/mesure_performances.py
(sans écran : SDL_VIDEODRIVER=dummy python outils/mesure_performances.py)
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import main  # noqa: E402
from simulateur.composants import (  # noqa: E402
    Batterie, Borne, Chassis, Interrupteur, Lampe, Montage, MoteurDC, Resistance, Roue,
)


def vehicule_15_composants() -> Montage:
    """Deux batteries en série, deux moteurs, trois lampes, résistances, interrupteurs..."""
    m = Montage()
    b1 = m.ajouter(Batterie(x=200, y=100))
    b2 = m.ajouter(Batterie(x=200, y=200))
    i1 = m.ajouter(Interrupteur(x=350, y=100, ferme=True))
    i2 = m.ajouter(Interrupteur(x=350, y=200, ferme=True))
    m1 = m.ajouter(MoteurDC(x=500, y=300))
    m2 = m.ajouter(MoteurDC(x=700, y=300))
    lampes = [m.ajouter(Lampe(x=500 + 120 * k, y=100)) for k in range(3)]
    r1 = m.ajouter(Resistance(x=500, y=200, resistance=4.0))
    r2 = m.ajouter(Resistance(x=650, y=200, resistance=4.0))
    m.ajouter(Chassis(x=600, y=400))
    m.ajouter(Roue(x=560, y=320))
    m.ajouter(Roue(x=760, y=320))
    m.ajouter(Resistance(x=820, y=200, resistance=8.0))
    B = Borne
    m.relier(B(b1.id, "-"), B(b2.id, "+"))                # 24 V en série
    m.relier(B(b1.id, "+"), B(i1.id, "a"))
    for lampe in lampes:
        m.relier(B(i1.id, "b"), B(lampe.id, "a"))
        m.relier(B(lampe.id, "b"), B(b2.id, "-"))
    m.relier(B(b1.id, "+"), B(i2.id, "a"))
    m.relier(B(i2.id, "b"), B(r1.id, "a"))
    m.relier(B(r1.id, "b"), B(m1.id, "+"))
    m.relier(B(i2.id, "b"), B(r2.id, "a"))
    m.relier(B(r2.id, "b"), B(m2.id, "+"))
    m.relier(B(m1.id, "-"), B(b2.id, "-"))
    m.relier(B(m2.id, "-"), B(b2.id, "-"))
    return m


def mesurer(nb_images: int = 300) -> float:
    """Images par seconde (calcul + dessin), sans limitation de cadence."""
    app = main.Application(vehicule_15_composants())
    app.basculer_bosses()
    app.lancer()
    debut = time.perf_counter()
    for _ in range(nb_images):
        app.mettre_a_jour(1 / 60)
        app.dessiner()
    duree = time.perf_counter() - debut
    return nb_images / duree


if __name__ == "__main__":
    ips = mesurer()
    print(f"{len(vehicule_15_composants().composants)} composants : {ips:.0f} images par seconde "
          f"({1000 / ips:.1f} ms par image) — exigence : 30")
