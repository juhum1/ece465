from multiprocessing import Process, Pipe

def make_order(time):
    total = 0
    for i in range(time):
        total += i * i
    return total

def worker(conn):
    order_id, name, time = conn.recv()
    make_order(time)
    conn.send(f"Order {order_id} for {name} finished")
    conn.close()

def get_orders():
    orders = []
    order_id = 0

    print("Enter orders. Type 'done' to finish.")
    while True:
        name = input("Customer name: ")
        if name.lower() == "done":
            break

        size = input("Order size (small/medium/large): ").lower()
        if size == "small":
            time = 1500000
        elif size == "medium":
            time = 5000000
        elif size == "large":
            time = 10000000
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

    print("\n--- MULTIPROCESSING (MAX 3 WORKERS) ---")

    while index < len(orders) or active:
        while index < len(orders) and len(active) < MAX_WORKERS:
            parent_conn, child_conn = Pipe()
            p = Process(target = worker, args = (child_conn,))
            p.start()
            parent_conn.send(orders[index])
            active.append((p, parent_conn))
            print(f"Started order {orders[index][0]} for {orders[index][1]}")
            index += 1

        for p, conn in active[:]:
            if conn.poll():
                print(conn.recv())
                p.join()
                active.remove((p, conn))

if __name__ == "__main__":
    main()
