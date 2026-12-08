"""Régulateur PID discret, utilisé par le programme `programmes/regulateur_pid.py`.

    u = Kp·e + Ki·∫e dt − Kd·dm/dt          e = consigne − mesure, m = mesure

Choix classiques pour un régulateur embarqué :
  - **dérivée sur la mesure** (et non sur l'erreur) : pas de « coup de dérivée » quand
    la consigne change brutalement ;
  - **filtre passe-bas** sur la dérivée (constante de temps `tau_d`) : la mesure du
    capteur est quantifiée, sa dérivée brute serait très bruitée ;
  - **anti-emballement de l'intégrale** (anti-windup par intégration conditionnelle) :
    quand la sortie est saturée, on n'intègre pas l'erreur qui pousserait plus loin
    dans la saturation. Sans cela, l'intégrale grossit pendant une longue montée et
    provoque un fort dépassement ensuite.

La classe a une interface minimale (`calculer`, `reinitialiser`) : on peut la remplacer
par une autre implémentation (celle du projet 1, par exemple) sans toucher au reste.
Ce module ne dépend pas de pygame.
"""

from __future__ import annotations


class PID:
    def __init__(self, kp: float, ki: float = 0.0, kd: float = 0.0,
                 sortie_min: float = 0.0, sortie_max: float = 1.0, tau_d: float = 0.1) -> None:
        if sortie_min > sortie_max:
            raise ValueError("sortie_min doit être inférieure à sortie_max")
        self.kp, self.ki, self.kd = kp, ki, kd
        self.sortie_min, self.sortie_max = sortie_min, sortie_max
        self.tau_d = tau_d
        self.reinitialiser()

    def reinitialiser(self) -> None:
        self.integrale = 0.0
        self.derivee = 0.0
        self.mesure_precedente: float | None = None
        self.sortie = 0.0

    def calculer(self, consigne: float, mesure: float, dt: float) -> float:
        """Nouvelle commande, bornée dans [sortie_min, sortie_max]."""
        erreur = consigne - mesure

        # Dérivée de la mesure, filtrée (filtre du premier ordre discrétisé).
        if self.mesure_precedente is not None and dt > 0:
            brute = (mesure - self.mesure_precedente) / dt
            alpha = dt / (self.tau_d + dt)
            self.derivee += alpha * (brute - self.derivee)
        self.mesure_precedente = mesure

        proportionnel = self.kp * erreur
        derive = -self.kd * self.derivee

        # Intégration conditionnelle : on n'intègre que si cela ne pousse pas
        # davantage dans la saturation.
        integrale_essai = self.integrale + self.ki * erreur * dt
        sortie_essai = proportionnel + integrale_essai + derive
        sature_haut = sortie_essai > self.sortie_max and erreur > 0
        sature_bas = sortie_essai < self.sortie_min and erreur < 0
        if not (sature_haut or sature_bas):
            self.integrale = integrale_essai

        sortie = proportionnel + self.integrale + derive
        self.sortie = min(self.sortie_max, max(self.sortie_min, sortie))
        return self.sortie
