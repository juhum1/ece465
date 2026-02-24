import socket
import sys

def make_order(time):
    total = 0
    for i in range(time):
        total += i * i
    return total

HOST = "127.0.0.1"
PORT = int(sys.argv[1])

server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
server.bind((HOST, PORT))
server.listen()

print(f"Worker running on port {PORT}")

while True:
    conn, addr = server.accept()

    data = conn.recv(1024).decode()
    print("Received job")

    order_id, name, time = data.split(",")

    make_order(int(time))

    message = f"Order {order_id} for {name} finished"
    conn.sendall(message.encode())

    conn.close()
