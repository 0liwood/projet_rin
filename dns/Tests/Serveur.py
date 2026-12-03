import socket

IP = "127.0.0.1"
PORT = 5353

serveur = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

serveur.bind((IP, PORT))

print("Serveur actif")

while True:
    data, adresse = serveur.recvfrom(4096)

    print("Message :", data.decode())
    print("Adresse :", adresse)

    serveur.sendto(b"Message recu", adresse)
