from datetime import datetime
import math
from os import environ, replace
from tempfile import NamedTemporaryFile
from pathlib import Path
import re
from threading import Lock
from time import monotonic

from flask import Flask, jsonify, render_template, request, redirect, url_for, abort

app = Flask(__name__)
LISTE = Path(__file__).resolve().parent.parent / "dns" / "blacklist.txt"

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
VERROU_LISTE = Lock()

# Le tableau de bord est reserve au Pi et aux ordinateurs de test autorises.
CLIENTS_AUTORISES = {"127.0.0.1", "::1"} | {
    ip.strip() for ip in environ.get("RIN_CLIENTS_WEB", "192.168.50.2").split(",")
    if ip.strip()
}

@app.before_request
def verifier_acces():
    if request.remote_addr not in CLIENTS_AUTORISES:
        abort(403)
    if request.path == "/temperature" and request.remote_addr not in {"127.0.0.1", "::1"}:
        abort(403)
    if request.method == "POST":
        origine = request.headers.get("Origin")
        if origine and origine != request.host_url.rstrip("/"):
            abort(403)
        if request.headers.get("Sec-Fetch-Site") == "cross-site":
            abort(403)


def lire():
    try:
        return LISTE.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return []


def normaliser(domaine):
    return domaine.strip().lower().rstrip(".")


def domaines_actifs(lignes):
    return sorted({normaliser(d) for d in lignes
                   if d.strip() and not d.strip().startswith("#")})


def sauver(domaines):
    # Remplacement atomique : le DNS ne lit jamais un fichier a moitie ecrit.
    temporaire = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=LISTE.parent,
                                delete=False) as fichier:
            temporaire = Path(fichier.name)
            fichier.write("".join(d + "\n" for d in domaines))
        temporaire.chmod(LISTE.stat().st_mode & 0o777 if LISTE.exists() else 0o644)
        replace(temporaire, LISTE)
    finally:
        if temporaire is not None:
            temporaire.unlink(missing_ok=True)


@app.get("/")
def accueil():
    with VERROU_LISTE:
        domaines = domaines_actifs(lire())
    return render_template("index.html", domaines=domaines, seuil_cpu=SEUIL_CPU)


@app.post("/ajouter")
def ajouter():
    d = normaliser(request.form.get("domaine", ""))
    motif = r"[a-z0-9]+(?:[a-z0-9-]*[a-z0-9])?"
    if (len(d) > 253 or any(len(x) > 63 for x in d.split("."))
            or not re.fullmatch(motif + r"(?:\." + motif + r")+", d)):
        with VERROU_LISTE:
            domaines = domaines_actifs(lire())
        return render_template("index.html", domaines=domaines, seuil_cpu=SEUIL_CPU,
                               erreur="Entre un domaine valide, sans URL."), 400
    with VERROU_LISTE:
        lignes = lire()
        if d not in domaines_actifs(lignes):
            sauver(lignes + [d])
    return redirect(url_for("accueil"))


@app.post("/supprimer")
def supprimer():
    d = normaliser(request.form.get("domaine", ""))
    with VERROU_LISTE:
        sauver([x for x in lire() if normaliser(x) != d])
    return redirect(url_for("accueil"))


@app.get("/api/etat")
def etat():
    with VERROU_ETAT:
        donnees = {
            **ETAT_DOMOTIQUE,
            "heure": (
                ETAT_DOMOTIQUE["heure"][:5]
                if ETAT_DOMOTIQUE["heure"]
                else None
            ),
            "alertes": list(ETAT_DOMOTIQUE["alertes"]),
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
                ETAT_DOMOTIQUE["alertes"].append(alerte)
                alertes_connues.add(alerte["id"])
        ETAT_DOMOTIQUE["alertes"] = ETAT_DOMOTIQUE["alertes"][-50:]
        DERNIERE_RECEPTION = monotonic()

    return jsonify(ok=True)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)