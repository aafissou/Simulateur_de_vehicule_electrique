"""Régulateur de vitesse PID (extension F16).

Maintient la vitesse mesurée par le capteur à la consigne du contrôleur, y compris en
côte (l'action intégrale compense la pente). Les gains Kp, Ki, Kd se règlent dans le
panneau des propriétés du contrôleur, pendant la simulation.
"""

from simulateur.regulateur import PID


def commande(entrees, memoire):
    vitesse = entrees["vitesse"]
    if vitesse is None:
        return 0.0                    # pas de capteur : par sécurité, on n'accélère pas

    gains = (entrees["kp"], entrees["ki"], entrees["kd"])
    pid = memoire.get("pid")
    if pid is None:
        pid = memoire["pid"] = PID(*gains)
    pid.kp, pid.ki, pid.kd = gains    # réglage à chaud depuis le panneau
    return pid.calculer(entrees["consigne"], vitesse, entrees["dt"])
