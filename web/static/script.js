const $ = id => document.getElementById(id);
const racine = document.documentElement;
let themeManuel = false;
try {
    const theme = localStorage.getItem("rin-theme");
    if (theme === "jour" || theme === "nuit") {
        themeManuel = true;
        appliquerTheme(theme);
    }
} catch (_) {}

function appliquerTheme(theme) {
    racine.dataset.theme = theme;
    $("btn-theme").textContent = theme === "nuit" ? "Mode clair" : "Mode sombre";
}
$("btn-theme").addEventListener("click", () => {
    const theme = racine.dataset.theme === "nuit" ? "jour" : "nuit";
    themeManuel = true;
    appliquerTheme(theme);
    try { localStorage.setItem("rin-theme", theme); } catch (_) {}
});
$("recherche").addEventListener("input", () => {
    const recherche = $("recherche").value.trim().toLowerCase();
    const lignes = [...document.querySelectorAll("#domaines [data-domaine]")];
    let visibles = 0;
    for (const ligne of lignes) {
        ligne.hidden = !ligne.dataset.domaine.toLowerCase().includes(recherche);
        if (!ligne.hidden) visibles++;
    }
    $("aucun-resultat").hidden = !recherche || visibles > 0 || lignes.length === 0;
});

function afficherConnexion(connecte, texte) {
    $("connexion").textContent = texte;
    $("connexion").className = "statut " + (connecte ? "en-ligne" : "hors-ligne");
}
function afficherDate(date) {
    if (!date) return "—";
    const [a, m, j] = date.split("-").map(Number);
    return new Date(a, m - 1, j).toLocaleDateString("fr-CA", {day:"numeric", month:"short", year:"numeric"});
}
let dernierJournal = null;
function afficherAlertes(alertes) {
    const cle = JSON.stringify(alertes);
    if (cle === dernierJournal) return;
    dernierJournal = cle;
    $("nb-alertes").textContent = alertes.length;
    $("blocages").textContent = alertes.filter(a => /^Site bloqu[ée]\s*:/i.test(a.message)).length;
    const liste = $("liste-alertes");
    liste.replaceChildren();
    if (!alertes.length) {
        const li = document.createElement("li");
        li.className = "vide"; li.textContent = "Aucune alerte pour le moment.";
        liste.append(li); return;
    }
    for (const alerte of [...alertes].reverse()) {
        const li = document.createElement("li");
        const point = document.createElement("span"); point.className = "indicateur";
        const details = document.createElement("div"); details.className = "details";
        const texte = document.createElement("span"); texte.className = "message"; texte.textContent = alerte.message;
        const heure = document.createElement("span"); heure.className = "heure-alerte";
        heure.textContent = `${afficherDate(alerte.date)} · ${alerte.heure || "—"}`;
        details.append(texte, heure); li.append(point, details); liste.append(li);
    }
}
function afficherEtat(d) {
    afficherConnexion(d.connecte, d.connecte ? "Domotique connectée" : "Domotique hors ligne");
    $("date").textContent = afficherDate(d.date);
    $("heure").textContent = d.heure || "—";
    $("mode-domotique").textContent = d.connecte && d.mode ? (d.mode === "nuit" ? "Nuit" : "Jour") : "—";
    if (!themeManuel && d.connecte && d.mode) appliquerTheme(d.mode);
    const cpuValide = d.connecte && typeof d.cpu === "number";
    $("cpu").textContent = cpuValide ? `${d.cpu.toFixed(1)} °C` : "— °C";
    $("etat-cpu").textContent = !cpuValide ? "En attente de mesure" : d.alerte_surchauffe ? "Seuil atteint" : `Normal · seuil ${d.seuil} °C`;
    $("bandeau-alerte").hidden = !cpuValide || !d.alerte_surchauffe;
    $("carte-cpu").classList.toggle("critique", cpuValide && d.alerte_surchauffe);
    afficherAlertes(d.alertes || []);
    $("synchro").textContent = "Dernière lecture : " + new Date().toLocaleTimeString("fr-CA");
}
async function chargerEtat() {
    try {
        const reponse = await fetch("/api/etat", {cache:"no-store", signal:AbortSignal.timeout(4000)});
        if (!reponse.ok) throw new Error(`HTTP ${reponse.status}`);
        afficherEtat(await reponse.json());
    } catch (_) {
        afficherConnexion(false, "Flask inaccessible");
        $("cpu").textContent = "— °C";
        $("etat-cpu").textContent = "Connexion interrompue";
        $("mode-domotique").textContent = "—";
        $("bandeau-alerte").hidden = true;
        $("carte-cpu").classList.remove("critique");
        $("synchro").textContent = "Reconnexion en cours…";
    } finally { setTimeout(chargerEtat, 1000); }
}
chargerEtat();