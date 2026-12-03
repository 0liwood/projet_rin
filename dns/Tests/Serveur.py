import socket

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

        except socket.timeout:
            continue

except KeyboardInterrupt:
    print("\nArret du serveur")

finally:
    serveur.close()