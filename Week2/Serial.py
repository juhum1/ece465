def make_order(time):
    total = 0
    for i in range(time):
        total += i
    return total

def get_orders():
    orders = []
    order_id = 0

    print("You may order now.")
    while True:
        name = input("Customer name: ")
        if name.lower() == "done":
            break
       
        size = input("Order size (small/medium/large): ").lower()
        if size == "small":
            time = 2500
        elif size == "medium":
            time = 5000
        elif size == "large":
            time = 10000
        else:
            print("Invalid size")
            continue
       
        orders.append((order_id, name, time))
        order_id += 1

    return orders

orders = get_orders()

for order_id, name, time in orders:
    print(f"Starting order {order_id} for {name}")
    make_order(time)
    print(f"Order {order_id} for {name} finished\n")

