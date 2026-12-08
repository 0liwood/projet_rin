
import socket
import struct
from pathlib import Path  # ETAPE 7


# CONFIGURATION
IP = "127.0.0.1"
PORT = 6767

DNS_IP = "1.1.1.1"
DNS_PORT = 53

# ETAPE 7 : Emplacement de la blacklist
BLACKLIST = Path(__file__).resolve().parent / "blacklist.txt"


# ETAPE 5 : Extraction du domaine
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

    domaine = ".".join(segments)

    return domaine, position


# ETAPE 6 : Redirection DNS
def rediriger_requete(data):
    with socket.socket(
        socket.AF_INET,
        socket.SOCK_DGRAM
    ) as dns_externe:

        dns_externe.settimeout(3)

        dns_externe.sendto(data, (DNS_IP, DNS_PORT))

        reponse, adresse_dns = dns_externe.recvfrom(4096)

        return reponse


# ETAPE 7 : Chargement de la blacklist
def charger_blacklist():
    domaines = set()

    with BLACKLIST.open("r", encoding="utf-8") as fichier:
        for ligne in fichier:
            domaine = ligne.strip().lower()

            if domaine and not domaine.startswith("#"):
                domaines.add(domaine.rstrip("."))

    return domaines


# ETAPE 7 : Verification du domaine
def domaine_bloque(domaine, blacklist):
    segments = domaine.lower().rstrip(".").split(".")

    for i in range(len(segments)):
        suffixe = ".".join(segments[i:])

        if suffixe in blacklist:
            return True

    return False


# ETAPE 7 : Charger la blacklist au demarrage
try:
    blacklist = charger_blacklist()

except OSError as erreur:
    print("Impossible de charger la blacklist :", erreur)
    raise SystemExit(1)

print("Domaines charges :", len(blacklist))


# CREATION DU SERVEUR UDP
serveur = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

serveur.bind((IP, PORT))
serveur.settimeout(1)

print("Serveur actif sur", serveur.getsockname())


# BOUCLE PRINCIPALE
try:
    while True:
        try:
            data, adresse = serveur.recvfrom(4096)

            print("\nDonnees brutes :", data)
            print("Hexadecimal :", data.hex())
            print("Taille :", len(data), "octets")
            print("Adresse :", adresse)

            # ETAPE 4 : Validation du paquet
            if len(data) < 12:
                print("Paquet trop court")
                continue

            # ETAPE 4 : Decodage du header
            header = data[:12]

            (
                identifiant,
                flags,
                qdcount,
                ancount,
                nscount,
                arcount
            ) = struct.unpack("!6H", header)

            print("\n----Header DNS----")
            print("Identifiant :", f"0x{identifiant:04X}")
            print("Flags :", f"0x{flags:04X}")
            print("Questions :", qdcount)
            print("Reponses :", ancount)
            print("Autorites :", nscount)
            print("Additionnelles :", arcount)

            # ETAPE 4 : Decodage des flags
            qr = (flags >> 15) & 0x01
            opcode = (flags >> 11) & 0x0F
            rd = (flags >> 8) & 0x01
            ra = (flags >> 7) & 0x01
            rcode = flags & 0x0F

            print("\n----Configuration----")
            print("QR :", qr)
            print("OPCODE :", opcode)
            print("RD :", rd)
            print("RA :", ra)
            print("Rcode :", rcode)

            # ETAPE 5 : Validation de la question
            if qdcount != 1:
                print("Nombre de questions non supporte")
                continue

            # ETAPE 5 : Extraction du domaine
            domaine, position = extraire_domaine(data)

            if position + 4 > len(data):
                print("Question DNS incomplete")
                continue

            # ETAPE 5 : QTYPE et QCLASS
            qtype, qclass = struct.unpack(
                "!2H", data[position:position + 4]
            )

            print("\n----Question DNS----")
            print("Domaine :", domaine)
            print("QTYPE :", qtype)
            print("QCLASS :", qclass)

            # ETAPE 7 : Filtrage DNS
            print("\n----Filtrage DNS----")

            if domaine_bloque(domaine, blacklist):
                print("[BLOQUE]", domaine)
                continue

            print("[AUTORISE]", domaine)

            # ETAPE 6 : Redirection DNS
            print("\n----Redirection DNS----")

            try:
                reponse = rediriger_requete(data)

                print("Taille de la reponse :", len(reponse))
                print("Reponse HEX :", reponse.hex())

                serveur.sendto(reponse, adresse)

                print("Reponse envoyee au client")

            except socket.timeout:
                print("Le DNS externe ne repond pas")

            except OSError as erreur:
                print("Erreur de redirection :", erreur)

        except socket.timeout:
            continue

        except ValueError as erreur:
            print("Erreur DNS :", erreur)

except KeyboardInterrupt:
    print("\nArret du serveur")

finally:
    serveur.close()
