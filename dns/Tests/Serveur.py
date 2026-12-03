import socket
import struct

IP = "127.0.0.1"
PORT = 6767

serveur = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

serveur.bind((IP, PORT))
serveur.settimeout(1)

print("Serveur actif sur", serveur.getsockname())

try:
    while True:
        try:
            data, adresse = serveur.recvfrom(4096)

            print("Donnees brutes :", data)
            print("Hexadecimal :", data.hex())
            print("Taille :", len(data), "octets")
            print("Adresse :", adresse)

            if len(data) < 12:
                print("Paquet trop court")
                continue

            header = data[:12]

            (identification, flags, qdcount, ancount, nscount, arcount) = struct.unpack("!6H", header)

            print("\n----Header DNS----")
            print("Identifiant :", f"0x{identification:04X}")
            print("Flags :", f"0x{flags:04X}")
            print("Questions :", qdcount)
            print("Reponses :", ancount)
            print("Autorites :", nscount)
            print("Additionnelles :", arcount)

            #Flags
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

        except socket.timeout:
            continue

except KeyboardInterrupt:
    print("\nArret du serveur")

finally:
    serveur.close()