
import json
import socket
from datetime import datetime
from uuid import uuid4

from os import environ
from subprocess import getoutput
from time import localtime, monotonic, sleep
from urllib.request import Request, urlopen

from gpiozero import LED, PWMLED


# ==================================================
# CONSTANTES
# ==================================================

GPIO_LED = 17
GPIO_LED_VENTILATEUR = 27

INTERVALLE_MESURE = 3

HEURE_DEBUT_JOUR = 7
HEURE_DEBUT_NUIT = 15

INTENSITE_LED_JOUR = 1.0
INTENSITE_LED_NUIT = 0.2

DUREE_LED_JOUR = 0.2
DUREE_LED_NUIT = 0.1


# ==================================================
# VARIABLES GLOBALES
# ==================================================

alertes = 0
alertes_en_attente = []

# None signifie qu'aucune alerte n'a encore été reçue.
annee = None
mois = None
jour = None
heure = None
minute = None
seconde = None


# ==================================================
# MODE JOUR ET NUIT
# ==================================================

def est_mode_nuit():
    """Retourne True si le système est en mode nuit."""

    heure_actuelle = localtime()[3]

    # Si l'heure est entre 20 h et minuit
    # OU entre minuit et 7 h.
    if heure_actuelle >= HEURE_DEBUT_NUIT or heure_actuelle < HEURE_DEBUT_JOUR:
        return True
    else:
        return False


# ==================================================
# TRAITEMENT DES ALERTES DE L'ADBLOCKER
# ==================================================

def traiter_alerte_adblocker(led):

    global alertes, annee, mois, jour
    global heure, minute, seconde

    # Incrémente le compteur d'alertes.
    alertes += 1

    # Récupère la date et l'heure de l'alerte.
    maintenant = localtime()

    annee = maintenant[0]
    mois = maintenant[1]
    jour = maintenant[2]
    heure = maintenant[3]
    minute = maintenant[4]
    seconde = maintenant[5]
    alertes_en_attente.append({
        "id": uuid4().hex,
        "message": "Alerte reçue de l'adblocker",
        "date": f"{annee:04d}-{mois:02d}-{jour:02d}",
        "heure": f"{heure:02d}:{minute:02d}:{seconde:02d}"
    })

    try:

        # Si le système est en mode nuit.
        if est_mode_nuit():

            # Allume la LED à 20 % de son intensité.
            led.value = INTENSITE_LED_NUIT

            sleep(DUREE_LED_NUIT)

        # Sinon, le système est en mode jour.
        else:

            # Allume la LED à 100 % de son intensité.
            led.value = INTENSITE_LED_JOUR

            sleep(DUREE_LED_JOUR)

    finally:

        # Éteint la LED dans tous les cas.
        led.off()

    # Affiche les informations de l'alerte.
    print(f"Alerte n°{alertes}")
    print(f"Date : {jour:02d}/{mois:02d}/{annee}")
    print(f"Heure : {heure:02d}:{minute:02d}:{seconde:02d}")


# ==================================================
# MESURE DE LA TEMPÉRATURE DU CPU
# ==================================================

def lire_temperature_cpu():

    # Exécute la commande de mesure de température.
    mesure = getoutput("vcgencmd measure_temp")

    # Exemple de résultat : temp=48.2'C
    # Retire les caractères inutiles.
    temperature = float(mesure[5:-2])

    return temperature


# ==================================================
# TRANSMISSION DES DONNÉES AU SERVEUR
# ==================================================

def envoyer_mesure(
    url_serveur,
    temperature,
    alerte_surchauffe,
    mode_nuit,
    alertes_a_transmettre
):
    maintenant = datetime.now().astimezone()

    # Prépare les données au format JSON.
    donnees = json.dumps({
        "temperature_c": temperature,
        "alerte_surchauffe": alerte_surchauffe,
        "date": maintenant.strftime("%Y-%m-%d"),
        "heure": maintenant.strftime("%H:%M:%S"),
        "mode": "nuit" if mode_nuit else "jour",
        "alertes": alertes_a_transmettre
    }).encode("utf-8")

    # Prépare la requête HTTP.
    requete = Request(
        url_serveur,
        data=donnees,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    # Envoie les données au serveur.
    with urlopen(requete, timeout=2):
        pass


# ==================================================
# SURVEILLANCE PRINCIPALE
# ==================================================

def surveiller(led, led_ventilateur, reception, url_serveur, seuil):

    prochaine_mesure = monotonic()

    # Évite de créer plusieurs événements pendant la même surchauffe.
    surchauffe_signalee = False

    # Permet de détecter un changement de mode.
    ancien_mode_nuit = None

    while True:

        # ==========================================
        # VÉRIFICATION DU MODE JOUR ET NUIT
        # ==========================================

        mode_nuit = est_mode_nuit()

        # Si le mode a changé depuis la dernière vérification.
        if mode_nuit != ancien_mode_nuit:

            if mode_nuit:
                print("Activation du mode nuit.")

            else:
                print("Activation du mode jour.")

            ancien_mode_nuit = mode_nuit

        # ==========================================
        # RÉCEPTION DES ALERTES DE L'ADBLOCKER
        # ==========================================

        attente = prochaine_mesure - monotonic()

        if attente > 0:

            reception.settimeout(attente)

            try:

                # Attend un message provenant de l'adblocker.
                message = reception.recv(1024)

            except TimeoutError:

                continue

            # Si une alerte est reçue.
            if message == b"ALERTE":

                traiter_alerte_adblocker(led)

            continue

        # ==========================================
        # MESURE DE LA TEMPÉRATURE
        # ==========================================

        # Planifie la prochaine mesure dans trois secondes.
        prochaine_mesure = monotonic() + INTERVALLE_MESURE

        try:

            temperature = lire_temperature_cpu()

        except ValueError:

            print("Impossible de lire la température du CPU.")

            continue

        print(f"Température du CPU : {temperature:.1f} °C")

        # ==========================================
        # CONTRÔLE DE LA LED QUI REPRÉSENTE LE VENTILATEUR
        # ==========================================

        if temperature >= seuil:

            led_ventilateur.on()

            surchauffe = True

        else:

            led_ventilateur.off()

            surchauffe = False

            # Autorise une nouvelle alerte de surchauffe.
            surchauffe_signalee = False

        # ==========================================
        # GESTION DE L'ALERTE DE SURCHAUFFE
        # ==========================================

        if surchauffe and not surchauffe_signalee:
            maintenant = datetime.now().astimezone()
            alertes_en_attente.append({
                "id": uuid4().hex,
                "message": f"Surchauffe CPU ({temperature:.1f} °C)",
                "date": maintenant.strftime("%Y-%m-%d"),
                "heure": maintenant.strftime("%H:%M:%S")
            })
            surchauffe_signalee = True

        # ==========================================
        # ENVOI DES DONNÉES AU SERVEUR
        # ==========================================

        try:

            envoyer_mesure(
                url_serveur,
                temperature,
                surchauffe,
                mode_nuit,
                alertes_en_attente
            )

        except (OSError, ValueError) as erreur:

            print(f"Échec de l'envoi au serveur : {erreur}")

        else:

            alertes_en_attente.clear()


# ==================================================
# FONCTION PRINCIPALE
# ==================================================

def main():

    # Adresse du serveur.
    url_serveur = environ.get(
        "DOMOTIQUE_URL_SERVEUR",
        "http://127.0.0.1:5000/temperature"
    )

    # Seuil de température du CPU.
    seuil = float(environ.get("DOMOTIQUE_SEUIL_C", "49"))

    # Port de réception des alertes.
    port = int(environ.get("DOMOTIQUE_PORT_ALERTES", "6767"))

    try:

        # Création du socket UDP.
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as reception:

            reception.bind(("127.0.0.1", port))

            # La LED sur GPIO27 représente le ventilateur.
            with PWMLED(GPIO_LED) as led, LED(GPIO_LED_VENTILATEUR) as led_ventilateur:

                print("Démarrage du service de domotique.")

                surveiller(
                    led,
                    led_ventilateur,
                    reception,
                    url_serveur,
                    seuil
                )

    except KeyboardInterrupt:

        print("Arrêt de la surveillance.")


if __name__ == "__main__":

    main()
