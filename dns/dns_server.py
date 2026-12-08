
import socket
import struct
from pathlib import Path
from datetime import datetime


# ========== CONFIGURATION ==========

IP = "192.168.50.1"
PORT = 53

DNS_IP = "1.1.1.1"
DNS_PORT = 53

DOMOTIQUE_IP = "127.0.0.1"
DOMOTIQUE_PORT = 6767

BLACKLIST = Path(__file__).resolve().parent / "blacklist.txt"

TYPES_DNS = {
    1: "A",
    2: "NS",
    5: "CNAME",
    12: "PTR",
    15: "MX",
    16: "TXT",
    28: "AAAA",
    33: "SRV",
    65: "HTTPS"
}


# ========== AFFICHAGE ==========

def log(statut, message):
    heure = datetime.now().strftime("%H:%M:%S")

    couleurs = {
        "AUTORISE": "\033[92m",
        "BLOQUE": "\033[91m",
        "ERREUR": "\033[93m"
    }

    couleur = couleurs.get(statut, "")
    reset = "\033[0m"

    print(f"{couleur}[{heure}] [{statut}] {message}{reset}")


# ========== EXTRACTION DNS ==========

def extraire_domaine(data):
    position = 12
    segments = []

    while True:
        if position >= len(data):
            raise ValueError("QNAME incomplet")

        longueur = data[position]
        position += 1

        if longueur == 0:
            break

        if longueur > 63:
            raise ValueError("Segment DNS non supporte")

        if position + longueur > len(data):
            raise ValueError("Segment incomplet")

        segment = data[position:position + longueur]
        segments.append(segment.decode("ascii"))

        position += longueur

    return ".".join(segments), position


# ========== REDIRECTION DNS ==========

def rediriger_requete(data):
    with socket.socket(
        socket.AF_INET, socket.SOCK_DGRAM
    ) as dns_externe:

        dns_externe.settimeout(3)
        dns_externe.sendto(data, (DNS_IP, DNS_PORT))

        reponse, _ = dns_externe.recvfrom(4096)

        return reponse


# ========== BLACKLIST ==========

def charger_blacklist():
    domaines = set()

    with BLACKLIST.open("r", encoding="utf-8") as fichier:
        for ligne in fichier:
            domaine = ligne.strip().lower()

            if domaine and not domaine.startswith("#"):
                domaines.add(domaine.rstrip("."))

    return domaines


def signature_blacklist():
    info = BLACKLIST.stat()
    return (info.st_ino, info.st_mtime_ns, info.st_size)


def actualiser_blacklist(blacklist, signature):
    try:
        nouvelle_signature = signature_blacklist()
        if nouvelle_signature != signature:
            nouvelle_liste = charger_blacklist()
            log("INFO", f"Blacklist actualisee : {len(nouvelle_liste)} domaines")
            return nouvelle_liste, nouvelle_signature
    except (OSError, UnicodeError) as erreur:
        log("ERREUR", f"Blacklist : {erreur}")
    # Conserve la derniere liste valide si la lecture echoue.
    return blacklist, signature


def domaine_bloque(domaine, blacklist):
    segments = domaine.lower().rstrip(".").split(".")

    for i in range(len(segments)):
        suffixe = ".".join(segments[i:])

        if suffixe in blacklist:
            return True

    return False


# ========== REPONSE NXDOMAIN ==========

def creer_reponse_blocage(data, identifiant, flags, position):
    qr = 1 << 15
    ra = 1 << 7
    rd = flags & 0x0100
    cd = flags & 0x0010
    rcode = 3

    flags_reponse = qr | ra | rd | cd | rcode

    header = struct.pack(
        "!6H", identifiant, flags_reponse, 1, 0, 0, 0
    )

    question = data[12:position + 4]

    return header + question


# ========== COMMUNICATION DOMOTIQUE ==========

def notifier_domotique(domaine):
    try:
        with socket.socket(
            socket.AF_INET, socket.SOCK_DGRAM
        ) as notification:

            message = f"ALERTE:{domaine}".encode("utf-8")

            notification.sendto(
                message,
                (DOMOTIQUE_IP, DOMOTIQUE_PORT)
            )

    except OSError as erreur:
        log("ERREUR", f"Domotique : {erreur}")


# ========== DEMARRAGE ==========

try:
    signature = signature_blacklist()
    blacklist = charger_blacklist()

except (OSError, UnicodeError) as erreur:
    log("ERREUR", erreur)
    raise SystemExit(1)


serveur = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
serveur.bind((IP, PORT))
serveur.settimeout(1)

print("========== PROJET RIN - DNS ==========")
print(f"Serveur : {IP}:{PORT}")
print(f"DNS externe : {DNS_IP}:{DNS_PORT}")
print(f"Domaines bloques : {len(blacklist)}")
print(f"Domotique : {DOMOTIQUE_IP}:{DOMOTIQUE_PORT}")
print("======================================")


# ========== BOUCLE PRINCIPALE ==========

try:
    while True:
        try:
            data, adresse = serveur.recvfrom(4096)

            if len(data) < 12:
                raise ValueError("Paquet trop court")

            identifiant, flags, qdcount, _, _, _ = struct.unpack(
                "!6H", data[:12]
            )

            qr = (flags >> 15) & 0x01
            opcode = (flags >> 11) & 0x0F

            if qr != 0 or opcode != 0 or qdcount != 1:
                raise ValueError("Requete DNS non supportee")

            domaine, position = extraire_domaine(data)

            if position + 4 > len(data):
                raise ValueError("Question DNS incomplete")

            qtype, qclass = struct.unpack(
                "!2H", data[position:position + 4]
            )

            type_dns = TYPES_DNS.get(qtype, str(qtype))
            message = f"{domaine} ({type_dns})"

            # Recharge uniquement si le fichier a change.
            blacklist, signature = actualiser_blacklist(blacklist, signature)

            # Filtrage DNS

            if domaine_bloque(domaine, blacklist):

                reponse = creer_reponse_blocage(
                    data, identifiant, flags, position
                )

                statut = "BLOQUE"

            else:
                try:
                    reponse = rediriger_requete(data)

                except socket.timeout:
                    log("ERREUR", f"Timeout DNS : {domaine}")
                    continue

                statut = "AUTORISE"

            # Envoi de la reponse DNS

            serveur.sendto(reponse, adresse)

            log(statut, message)

            # Transmission du domaine bloque

            if statut == "BLOQUE":
                notifier_domotique(domaine)

        except socket.timeout:
            continue

        except (ValueError, OSError) as erreur:
            log("ERREUR", erreur)

except KeyboardInterrupt:
    print("\nArret du serveur DNS")

finally:
    serveur.close()