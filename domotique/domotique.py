
import json
import socket

from datetime import datetime
from uuid import uuid4
from os import environ
from subprocess import getoutput
from time import localtime, monotonic
from threading import Thread, Lock, Event
from urllib.request import Request, urlopen
from gpiozero import LED, PWMLED


# ==================================================
# CONSTANTES
# ==================================================

GPIO_LED = 17
GPIO_LED_VENTILATEUR = 27

INTERVALLE_MESURE = 3
INTERVALLE_LED = 0.01

HEURE_DEBUT_JOUR = 7
HEURE_DEBUT_NUIT = 20

INTENSITE_LED_JOUR = 1.0
INTENSITE_LED_NUIT = 0.2

DUREE_LED_JOUR = 0.2
DUREE_LED_NUIT = 0.1


# ==================================================
# VARIABLES GLOBALES
# ==================================================

alertes = 0
alertes_en_attente = []

verrou = Lock()
arret = Event()


# ==================================================
# MODE JOUR ET NUIT
# ==================================================

def est_mode_nuit():
    heure_actuelle = localtime()[3]

    return (
        heure_actuelle >= HEURE_DEBUT_NUIT
        or heure_actuelle < HEURE_DEBUT_JOUR
    )


# ==================================================
# ENREGISTREMENT DES ALERTES
# ==================================================

def ajouter_alerte(message):
    maintenant = datetime.now().astimezone()

    with verrou:
        alertes_en_attente.append({
            "id": uuid4().hex,
            "message": message,
            "date": maintenant.strftime("%Y-%m-%d"),
            "heure": maintenant.strftime("%H:%M:%S")
        })


def traiter_alerte_adblocker(led):
    global alertes

    alertes += 1

    ajouter_alerte("Alerte reçue de l'adblocker")

    if est_mode_nuit():
        led.value = INTENSITE_LED_NUIT
        duree = DUREE_LED_NUIT
    else:
        led.value = INTENSITE_LED_JOUR
        duree = DUREE_LED_JOUR

    heure = datetime.now().strftime("%H:%M:%S")

    print(f"[{heure}] Alerte DNS n°{alertes}")

    return monotonic() + duree


# ==================================================
# THREAD 1 : RECEPTION UDP ET LED
# ==================================================

def surveiller_alertes(led, reception):

    extinction_led = 0
    reception.settimeout(INTERVALLE_LED)

    try:
        while not arret.is_set():

            try:
                message = reception.recv(1024)

                if message == b"ALERTE":
                    extinction_led = traiter_alerte_adblocker(led)

            except socket.timeout:
                pass

            except OSError as erreur:
                print(f"Erreur UDP : {erreur}")
                arret.set()
                break

            # Extinction sans sleep bloquant.
            if extinction_led and monotonic() >= extinction_led:
                led.off()
                extinction_led = 0

    finally:
        led.off()


# ==================================================
# MESURE DE LA TEMPERATURE DU CPU
# ==================================================

def lire_temperature_cpu():

    mesure = getoutput("vcgencmd measure_temp")

    return float(mesure[5:-2])


# ==================================================
# TRANSMISSION HTTP VERS FLASK
# ==================================================

def envoyer_mesure(
    url_serveur,
    temperature,
    alerte_surchauffe,
    mode_nuit,
    alertes_a_transmettre
):
    maintenant = datetime.now().astimezone()

    donnees = json.dumps({
        "temperature_c": temperature,
        "alerte_surchauffe": alerte_surchauffe,
        "date": maintenant.strftime("%Y-%m-%d"),
        "heure": maintenant.strftime("%H:%M:%S"),
        "mode": "nuit" if mode_nuit else "jour",
        "alertes": alertes_a_transmettre
    }).encode("utf-8")

    requete = Request(
        url_serveur,
        data=donnees,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    with urlopen(requete, timeout=2):
        pass


# ==================================================
# THREAD 2 : TEMPERATURE ET FLASK
# ==================================================

def surveiller_temperature(
    led_ventilateur,
    url_serveur,
    seuil
):
    surchauffe_signalee = False
    ancien_mode_nuit = None

    while not arret.is_set():

        debut = monotonic()
        mode_nuit = est_mode_nuit()

        # Detection du changement de mode.
        if mode_nuit != ancien_mode_nuit:

            mode = "nuit" if mode_nuit else "jour"
            print(f"Activation du mode {mode}.")

            ancien_mode_nuit = mode_nuit

        # Lecture de la temperature.
        try:
            temperature = lire_temperature_cpu()

        except ValueError:
            print("Impossible de lire la temperature.")
            arret.wait(INTERVALLE_MESURE)
            continue

        print(f"Temperature CPU : {temperature:.1f} °C")

        # Controle de la LED ventilateur.
        surchauffe = temperature >= seuil

        if surchauffe:
            led_ventilateur.on()
        else:
            led_ventilateur.off()
            surchauffe_signalee = False

        # Alerte de surchauffe.
        if surchauffe and not surchauffe_signalee:

            ajouter_alerte(
                f"Surchauffe CPU ({temperature:.1f} °C)"
            )

            surchauffe_signalee = True

        # Copie securisee des alertes.
        with verrou:
            alertes_a_envoyer = alertes_en_attente.copy()

        # Communication avec Flask.
        try:
            envoyer_mesure(
                url_serveur,
                temperature,
                surchauffe,
                mode_nuit,
                alertes_a_envoyer
            )

        except (OSError, ValueError) as erreur:
            print(f"Erreur Flask : {erreur}")

        else:
            # Supprime uniquement les alertes transmises.
            # Les nouvelles alertes sont conservees.
            with verrou:
                del alertes_en_attente[:len(alertes_a_envoyer)]

        # Respect de l'intervalle de mesure.
        attente = INTERVALLE_MESURE - (monotonic() - debut)

        arret.wait(max(0, attente))


# ==================================================
# FONCTION PRINCIPALE
# ==================================================

def main():

    url_serveur = environ.get(
        "DOMOTIQUE_URL_SERVEUR",
        "http://127.0.0.1:5000/temperature"
    )

    seuil = float(
        environ.get("DOMOTIQUE_SEUIL_C", "49")
    )

    port = int(
        environ.get("DOMOTIQUE_PORT_ALERTES", "6767")
    )

    arret.clear()

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as reception:

        reception.bind(("127.0.0.1", port))

        with PWMLED(GPIO_LED) as led, LED(GPIO_LED_VENTILATEUR) as led_ventilateur:

            print("====== PROJET RIN - DOMOTIQUE ======")
            print(f"Reception UDP : 127.0.0.1:{port}")
            print(f"Serveur Flask : {url_serveur}")
            print(f"Seuil CPU : {seuil} °C")
            print("Mode multithread actif")
            print("====================================")

            thread_alertes = Thread(
                target=surveiller_alertes,
                args=(led, reception)
            )

            thread_temperature = Thread(
                target=surveiller_temperature,
                args=(led_ventilateur, url_serveur, seuil)
            )

            thread_alertes.start()
            thread_temperature.start()

            try:
                while not arret.wait(0.5):
                    pass

            except KeyboardInterrupt:
                print("\nArret de la domotique.")

            finally:
                arret.set()

                thread_alertes.join()
                thread_temperature.join()

                led.off()
                led_ventilateur.off()


if __name__ == "__main__":
    main()
