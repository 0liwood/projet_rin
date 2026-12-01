from time import localtime, sleep  # Fonctions pour lire l'heure et faire une pause.
from subprocess import getoutput  # Récupère le résultat d'une commande système.

# Module qui permet de contrôler les broches avec des fonctions.
import RPi.GPIO as GPIO


LED = 17  # Numéro GPIO (BCM) : GPIO 17 = broche physique 11.
alertes = 0  # Nombre d'alertes reçues depuis le démarrage du programme.
# None signifie qu'aucune heure n'a encore été enregistrée.
heure = None
minute = None

# Utilise les numéros GPIO (BCM) pour identifier les broches.
GPIO.setmode(GPIO.BCM)
# Configure la broche en sortie et commence avec la LED éteinte.
GPIO.setup(LED, GPIO.OUT, initial=GPIO.LOW)


def traiter_alerte_adblocker():
    """À appeler chaque fois qu'une alerte de l'adblocker est reçue."""
    # Permet de modifier les variables définies en dehors de cette fonction.
    global alertes, heure, minute

    alertes += 1  # Ajoute 1 au nombre d'alertes.
    # Lit l'heure une seule fois pour que l'heure et la minute correspondent.
    # localtime() fournit les valeurs dans cet ordre :
    # année, mois, jour, heure, minute, seconde, puis d'autres informations.
    maintenant = localtime()
    # Les positions commencent à 0 : l'heure est à la position 3.
    heure = maintenant[3]  # Conserve l'heure, de 0 à 23.
    minute = maintenant[4]  # Conserve la minute, de 0 à 59.

    try:
        GPIO.output(LED, GPIO.HIGH)  # Allume la LED.
        sleep(0.2)  # Attend 0,2 seconde avant de l'éteindre.
    finally:
        # Ce bloc s'exécute même si une erreur interrompt la pause.
        GPIO.output(LED, GPIO.LOW)  # Éteint la LED.

    # Affiche le compteur et l'heure de l'alerte dans la console.
    # :02d affiche un entier sur au moins deux chiffres : 7 devient 07.
    print(f"Alerte n°{alertes} reçue à {heure:02d}:{minute:02d}")


# Définir la fonction ne l'exécute pas : il faut l'appeler pour traiter une alerte.
# Quand la réception des alertes sera prête, elle devra appeler :
# traiter_alerte_adblocker()


def lire_temperature_cpu():
    """Retourne la température du processeur en degrés Celsius."""
    # Sur le Raspberry Pi, cette commande renvoie par exemple : temp=48.2'C
    mesure = getoutput("vcgencmd measure_temp")
    # [5:-2] retire « temp= » au début et « 'C » à la fin.
    # float transforme le texte restant en nombre décimal.
    return float(mesure[5:-2])


# Lance la surveillance seulement quand ce fichier est exécuté directement.
if __name__ == "__main__":
    try:
        # Répète la lecture jusqu'à l'arrêt du programme avec Ctrl+C.
        while True:
            temperature = lire_temperature_cpu()
            # :.1f affiche un chiffre après la virgule.
            print(f"Température du CPU : {temperature:.1f} °C")
            sleep(5)  # Attend 5 secondes avant de lire à nouveau la température.
    except KeyboardInterrupt:
        print("Arrêt de la surveillance.")
    finally:
        # Libère les broches GPIO à l'arrêt, même en cas d'erreur.
        GPIO.cleanup()
##################################################
