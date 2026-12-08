from pathlib import Path
import socket
import struct

IP = "127.0.0.1"
PORT = 6767

# ETAPE 6 : Configuration du DNS externe
DNS_IP = "1.1.1.1"
DNS_PORT = 53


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


# ETAPE 6 : Redirection vers le DNS externe
def rediriger_requete(data):
    with socket.socket(
        socket.AF_INET,
        socket.SOCK_DGRAM
    ) as dns_externe:

        dns_externe.settimeout(3)

        dns_externe.sendto(data, (DNS_IP, DNS_PORT))

        reponse, adresse_dns = dns_externe.recvfrom(4096)

        return reponse


# Creation du serveur UDP
serveur = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

serveur.bind((IP, PORT))
serveur.settimeout(1)

print("Serveur actif sur", serveur.getsockname())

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

            qtype, qclass = struct.unpack(
                "!2H", data[position:position + 4]
            )

            print("\n----Question DNS----")
            print("Domaine :", domaine)
            print("QTYPE :", qtype)
            print("QCLASS :", qclass)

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
