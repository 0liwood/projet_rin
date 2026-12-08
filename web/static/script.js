const racine = document.documentElement;
const boutonTheme = document.getElementById("btn-theme");
let dernierModeDomotique = null;

function majBoutonTheme() {
    const nuit = racine.getAttribute("data-theme") === "nuit";
    boutonTheme.textContent = nuit ? "Mode jour" : "Mode nuit";
}

function appliquerTheme(nuit) {
    if (nuit) {
        racine.setAttribute("data-theme", "nuit");
    } else {
        racine.removeAttribute("data-theme");
    }
    majBoutonTheme();
}

try {
    if (localStorage.getItem("theme") === "nuit") {
        appliquerTheme(true);
    }
} catch (erreur) {
    console.warn("Le thème ne peut pas être enregistré.", erreur);
}

boutonTheme.addEventListener("click", () => {
    const nuit = racine.getAttribute("data-theme") === "nuit";
    appliquerTheme(!nuit);
    try {
        localStorage.setItem("theme", nuit ? "jour" : "nuit");
    } catch (erreur) {
        console.warn("Le thème ne peut pas être enregistré.", erreur);
    }
});
majBoutonTheme();

const seuil = Number(document.body.dataset.seuil);
const carteCpu = document.getElementById("carte-cpu");
const valeurCpu = document.getElementById("cpu");
const etatCpu = document.getElementById("etat-cpu");
const valeurDate = document.getElementById("date");
const valeurHeure = document.getElementById("heure");
const valeurMode = document.getElementById("mode-domotique");
const bandeau = document.getElementById("bandeau-alerte");
const listeAlertes = document.getElementById("liste-alertes");

function afficherDate(date) {
    if (!date) return "--";
    const [annee, mois, jour] = date.split("-").map(Number);
    return new Date(annee, mois - 1, jour).toLocaleDateString("fr-CA", {
        weekday: "long",
        year: "numeric",
        month: "long",
        day: "numeric"
    });
}

function afficherHeure(heure) {
    if (!heure) return "--:--";
    const correspondance = heure.match(/^(\d{1,2}:\d{2})/);
    return correspondance ? correspondance[1] : "--:--";
}

function afficherHeureAlerte(heure) {
    return heure || "--:--:--";
}

function majAlertes(alertes) {
    listeAlertes.replaceChildren();
    if (!alertes.length) {
        const vide = document.createElement("li");
        vide.className = "vide";
        vide.textContent = "Aucune alerte à afficher.";
        listeAlertes.append(vide);
        return;
    }

    for (const alerte of [...alertes].reverse()) {
        const li = document.createElement("li");
        if (alerte.message.startsWith("Surchauffe CPU")) li.classList.add("cpu");

        const heure = document.createElement("span");
        heure.className = "heure-alerte";
        heure.textContent = afficherHeureAlerte(alerte.heure);

        const texte = document.createElement("span");
        texte.className = "message";
        texte.textContent = alerte.message;

        li.append(heure, texte);
        listeAlertes.append(li);
    }
}

function majEtat(donnees) {
    valeurDate.textContent = afficherDate(donnees.date);
    valeurHeure.textContent = afficherHeure(donnees.heure);
    if (
        (donnees.mode === "jour" || donnees.mode === "nuit")
        && donnees.mode !== dernierModeDomotique
    ) {
        appliquerTheme(donnees.mode === "nuit");
        try {
            localStorage.setItem("theme", donnees.mode);
        } catch (erreur) {
            console.warn("Le thème ne peut pas être enregistré.", erreur);
        }
        dernierModeDomotique = donnees.mode;
    }
    valeurMode.textContent = donnees.mode
        ? `Mode ${donnees.mode}`
        : "En attente...";
    bandeau.hidden = !donnees.connecte || !donnees.alerte_surchauffe;

    carteCpu.classList.remove("normal", "chaud", "critique");
    if (!donnees.connecte || donnees.cpu === null) {
        valeurCpu.textContent = "-- °C";
        etatCpu.textContent = "Domotique inaccessible";
    } else {
        valeurCpu.textContent = `${Number(donnees.cpu).toFixed(1)} °C`;
        if (donnees.alerte_surchauffe) {
            carteCpu.classList.add("critique");
            etatCpu.textContent = "Surchauffe !";
        } else if (donnees.cpu >= seuil - 10) {
            carteCpu.classList.add("chaud");
            etatCpu.textContent = "Température élevée";
        } else {
            carteCpu.classList.add("normal");
            etatCpu.textContent = "Normal";
        }
    }

    majAlertes(donnees.alertes || []);
}

async function chargerEtat() {
    try {
        const reponse = await fetch("/api/etat", { cache: "no-store" });
        if (!reponse.ok) throw new Error(`Réponse HTTP ${reponse.status}`);
        majEtat(await reponse.json());
    } catch (erreur) {
        etatCpu.textContent = "Serveur inaccessible";
        valeurMode.textContent = "Indisponible";
        console.error("Impossible de récupérer l'état domotique.", erreur);
    }
}

chargerEtat();
setInterval(chargerEtat, 1000);
