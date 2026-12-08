from flask import Flask, jsonify, render_template, request, redirect, url_for, jsonify
from pathlib import Path
import random
import re

app = Flask(__name__)
LISTE = Path(__file__).with_name("test_blacklist.txt")

SEUIL_CPU = 75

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

ALERTES_TEST = [
    "Domaine bloqué détecté",
    "Connexion DNS perdue",
    "Tentative d'accès suspecte",
]

@app.get("/api/etat")
def etat():
    cpu = round(random.uniform(40, 90), 1)

    alerte = None
    if random.random() < 0.25:
        alerte = random.choice(ALERTES_TEST)

    return jsonify(cpu=cpu, seuil=SEUIL_CPU, alerte=alerte)

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000)