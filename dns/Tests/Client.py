import socket

IP = "127.0.0.1"
PORT = 6767

client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
client.settimeout(3)

client.sendto(b"Bonjour", (IP, PORT))

data, adresse = client.recvfrom(4096)

print(data.decode())

client.close()
