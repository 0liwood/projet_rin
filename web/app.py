from datetime import datetime
import math
from os import environ
from pathlib import Path
import re
from threading import Lock
from time import monotonic

from flask import Flask, jsonify, render_template, request, redirect, url_for

app = Flask(__name__)
LISTE = Path(__file__).with_name("test_blacklist.txt")

SEUIL_CPU = float(environ.get("DOMOTIQUE_SEUIL_C", "49"))
ETAT_DOMOTIQUE = {
    "temperature_c": None,
    "alerte_surchauffe": False,
    "date": None,
    "heure": None,
    "mode": None,
    "alertes": []
}
VERROU_ETAT = Lock()
DERNIERE_RECEPTION = None

def lire():
    if not LISTE.exists():
        return []
    return LISTE.read_text(encoding='utf-8').splitlines()

def sauver(domaines):
    LISTE.write_text("".join(d + "\n" for d in domaines), encoding='utf-8')
 
@app.get("/")
def accueil():
    return render_template("index.html", domaines=lire(), simulation=request.args.get("sim") == "1", seuil_cpu=SEUIL_CPU)

@app.post("/ajouter")
def ajouter():
    d = request.form.get("domaine", "").strip().lower().rstrip(".")
    motif = r"[a-z0-9]+(?:[a-z0-9-]*[a-z0-9])?"
    if not re.fullmatch(motif + r"(?:\." + motif + r")+", d):
        return "Entrer un domaine valide, sans URL.", 400
    domaines = lire()
    if d not in domaines:
        sauver(domaines + [d])
    return redirect(url_for("accueil"))

@app.post("/supprimer")
def supprimer():
    d = request.form.get("domaine", "")
    sauver([x for x in lire() if x != d])
    return redirect(url_for("accueil"))

@app.post("/simuler")
def simuler():
    return redirect(url_for("accueil", sim=1))

@app.get("/api/etat")
def etat():
    with VERROU_ETAT:
        alertes = [
            {**alerte, "heure": alerte["heure"][:5]}
            for alerte in ETAT_DOMOTIQUE["alertes"]
        ]
        donnees = {
            **ETAT_DOMOTIQUE,
            "heure": (
                ETAT_DOMOTIQUE["heure"][:5]
                if ETAT_DOMOTIQUE["heure"]
                else None
            ),
            "alertes": alertes,
            "cpu": ETAT_DOMOTIQUE["temperature_c"],
            "seuil": SEUIL_CPU,
            "connecte": (
                DERNIERE_RECEPTION is not None
                and monotonic() - DERNIERE_RECEPTION <= 15
            )
        }

    return jsonify(donnees)


@app.post("/temperature")
def recevoir_mesure():
    global DERNIERE_RECEPTION

    donnees = request.get_json(silent=True)
    if not isinstance(donnees, dict):
        return jsonify(erreur="Le corps doit contenir un objet JSON."), 400

    temperature = donnees.get("temperature_c")
    date = donnees.get("date")
    heure = donnees.get("heure")
    mode = donnees.get("mode")
    surchauffe = donnees.get("alerte_surchauffe")
    alertes = donnees.get("alertes")

    if (
        isinstance(temperature, bool)
        or not isinstance(temperature, (int, float))
        or temperature < 0
        or temperature > 150
        or not math.isfinite(temperature)
        or not isinstance(date, str)
        or not isinstance(heure, str)
        or not isinstance(mode, str)
        or mode not in ("jour", "nuit")
        or not isinstance(surchauffe, bool)
        or not isinstance(alertes, list)
    ):
        return jsonify(erreur="Les données de domotique sont invalides."), 400

    try:
        datetime.strptime(f"{date} {heure}", "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return jsonify(erreur="La date ou l'heure est invalide."), 400

    for alerte in alertes:
        if (
            not isinstance(alerte, dict)
            or not isinstance(alerte.get("id"), str)
            or not isinstance(alerte.get("message"), str)
            or not isinstance(alerte.get("date"), str)
            or not isinstance(alerte.get("heure"), str)
        ):
            return jsonify(erreur="Le journal d'alertes est invalide."), 400

    with VERROU_ETAT:
        ETAT_DOMOTIQUE.update({
            "temperature_c": round(temperature, 1),
            "alerte_surchauffe": surchauffe,
            "date": date,
            "heure": heure,
            "mode": mode
        })
        alertes_connues = {alerte["id"] for alerte in ETAT_DOMOTIQUE["alertes"]}
        for alerte in alertes:
            if alerte["id"] not in alertes_connues:
                ETAT_DOMOTIQUE["alertes"].append({
                    **alerte,
                    "heure": alerte["heure"][:5]
                })
                alertes_connues.add(alerte["id"])
        ETAT_DOMOTIQUE["alertes"] = ETAT_DOMOTIQUE["alertes"][-50:]
        DERNIERE_RECEPTION = monotonic()

    return jsonify(ok=True)

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000)