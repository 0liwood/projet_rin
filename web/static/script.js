function majHorloge() {
    const maintenant = new Date();
    document.getElementById("date").textContent = maintenant.toLocaleDateString("fr-CA", { weekday: "long", year: "numeric", month: "long", day: "numeric" });
    document.getElementById("heure").textContent = maintenant.toLocaleTimeString("fr-CA", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}
majHorloge();
setInterval(majHorloge, 1000);

const racine = document.documentElement;
const boutonTheme = document.getElementById("btn-theme");

function majBoutonTheme() {
    const nuit = racine.getAttribute("data-theme") === "nuit";
    boutonTheme.textContent = nuit ? "Mode jour" : "Mode nuit";
}

boutonTheme.addEventListener("click", () => {
    const nuit = racine.getAttribute("data-theme") === "nuit";
    if (nuit) {
        racine.removeAttribute("data-theme");
    } else {
        racine.setAttribute("data-theme", "nuit");
    }
    try {
        localStorage.setItem("theme", nuit ? "jour" : "nuit");
    } catch (e) {}
    majBoutonTheme();
});
majBoutonTheme();

const seuil = Number(document.body.dataset.seuil);
const carteCpu = document.getElementById("carte-cpu");
const valeurCpu = document.getElementById("cpu");
const etatCpu = document.getElementById("etat-cpu");
const bandeau = document.getElementById("bandeau-alerte");
const listeAlertes = document.getElementById("liste-alertes");

let cpuEnSurchauffe = false;

function ajouterAlerte(message, estCpu) {
    const vide = listeAlertes.querySelector(".vide");
    if (vide) vide.remove();

    const li = document.createElement("li");
    if (estCpu) li.classList.add("cpu"); 
    
    const heure = document.createElement("span");
    heure.className = "heure-alerte";
    heure.textContent = new Date().toLocaleTimeString("fr-CA", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    
    const texte = document.createElement("span");
    texte.className = "message";
    texte.textContent = message;

    li.append(heure, texte);
    listeAlertes.prepend(li);

    while (listeAlertes.children.length > 50){
        listeAlertes.lastChild.remove();
    }
}

function majCpu(temp) {
    valeurCpu.textContent =temp.toFixed(1) + " °C";
    carteCpu.classList.remove("normal", "chaud", "critique");

    if (temp >= seuil) {
        carteCpu.classList.add("critique");
        etatCpu.textContent = "Surchauffe !";
        bandeau.hidden = false;

        if(!cpuEnSurchauffe) {
            ajouterAlerte("CPU en surchauffe (" + temp.toFixed(1) + " °C)", true);
            cpuEnSurchauffe = true;
        }
    } else {
        carteCpu.classList.add(temp >= seuil - 10 ? "chaud" : "normal");
        etatCpu.textContent = temp >= seuil - 10 ? "Température élevée" : "Normal";
        bandeau.hidden = true;
        cpuEnSurchauffe = false;
    }
}

async function majEtat() {
    try{
        const reponse = await fetch("/api/etat");
        const donnees = await reponse.json();
        majCpu(donnees.cpu);
        if (donnees.alerte) {
            ajouterAlerte(donnees.alerte, false);
        }
    } catch (e) {
        etatCpu.textContent = "Serveur inaccessible";
    }
}

majEtat();
setInterval(majEtat, 3000);