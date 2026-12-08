
import socket

IP = "127.0.0.1"
PORT = 6767

# Creation du socket UDP
client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

# Construction du paquet DNS
header = bytes.fromhex("abcd01000001000000000000")
qname = bytes.fromhex("06676f6f676c6503636f6d00")
qtype = bytes.fromhex("0001")
qclass = bytes.fromhex("0001")

data = header + qname + qtype + qclass

print("Requete :", data.hex())
print("Taille :", len(data), "octets")

client.sendto(data, (IP, PORT))

print("Requete DNS envoyee")

# ETAPE 6 : Attente de la reponse
client.settimeout(5)

try:
    reponse, adresse = client.recvfrom(4096)

    print("\n----Reponse DNS----")
    print("Adresse du serveur :", adresse)
    print("Taille :", len(reponse), "octets")
    print("Hexadecimal :", reponse.hex())

except socket.timeout:
    print("Aucune reponse recue")

finally:
    client.close()
