import socket

WORKERS = [
    ("127.0.0.1", 5000),
    ("127.0.0.1", 5001),
    ("127.0.0.1", 5002)
]

def make_order_request(worker, order):
    host, port = worker
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.connect((host, port))

    order_id, name, time = order
    msg = f"{order_id},{name},{time}"
    s.sendall(msg.encode())
    s.shutdown(socket.SHUT_WR)   

    return s

def get_orders():
    orders = []
    order_id = 1

    print("Enter orders. Type 'done' to finish.")
    while True:
        name = input("Customer name: ")
        if name.lower() == "done":
            break

        size = input("Order size (small/medium/large): ").lower()
        if size == "small":
            time = 1_500_000
        elif size == "medium":
            time = 5_000_000
        elif size == "large":
            time = 10_000_000
        else:
            print("Invalid size")
            continue

        orders.append((order_id, name, time))
        order_id += 1

    return orders

def main():
    orders = get_orders()

    MAX_WORKERS = 3
    active = []
    index = 0

    while index < len(orders) or active:

        while index < len(orders) and len(active) < MAX_WORKERS:
            worker = WORKERS[index % 3]
            s = make_order_request(worker, orders[index])
            active.append(s)

            print(f"Started order {orders[index][0]} for {orders[index][1]}")
            index += 1

        for s in active[:]:
            s.setblocking(False)
            try:
                data = s.recv(1024)
                if data:
                    print(data.decode())
                    s.close()
                    active.remove(s)
            except BlockingIOError:
                pass

if __name__ == "__main__":
    main()
