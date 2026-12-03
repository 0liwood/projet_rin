import socket

IP = "127.0.0.1"
PORT = 6767

client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

header = bytes.fromhex("abcd01000001000000000000") # DNS header qui demande une question et n'a pas de reponse. flag 0x0100 = standard query, recursion desired
qname = bytes.fromhex("06676f6f676c6503636f6d00") # google.com, 06 = longueur du label "google", 03 = longueur du label "com", 00 = fin de la sequence de labels
qtype = bytes.fromhex("0001") # type A = adresse IPv4
qclass = bytes.fromhex("0001") # Classe IN = Internet

data = header + qname + qtype + qclass # assemble le message DNS complet

print("Requete :", data.hex())
print("Taille :", len(data), "octets")

client.sendto(data, (IP, PORT))

print("Requete DNS envoyee")

client.close()