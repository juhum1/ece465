import java.util.*;

public class Serial {
    public static long makeOrder(int time) {
        long total = 0;
        for (int i = 0; i < time; i++) {
            total += i;
        }
        return total;
    }

    public static List<Order> getOrders() {
        Scanner scanner = new Scanner(System.in);
        List<Order> orders = new ArrayList<>();
        int orderId = 0;

        System.out.println("Enter orders. Enter “done” if finished.");

        while (true) {
            System.out.print("Customer name: ");
            String name = scanner.nextLine();

            if (name.equalsIgnoreCase("done")) {
                break;
            }

            System.out.print("Order size (small/medium/large): ");
            String size = scanner.nextLine().toLowerCase();

            int time;
            if (size.equals("small")) {
                time = 2500;
            } else if (size.equals("medium")) {
                time = 5000;
            } else if (size.equals("large")) {
                time = 10000;
            } else {
                System.out.println("Invalid size");
                continue;
            }

            orders.add(new Order(orderId, name, time));
            orderId++;
        }

        return orders;
    }

    static class Order {
        int orderId;
        String name;
        int time;

        Order(int orderId, String name, int time) {
            this.orderId = orderId;
            this.name = name;
            this.time = time;
        }
    }

    public static void main(String[] args) {
        List<Order> orders = getOrders();

        for (Order order : orders) {
            System.out.println("Starting order " + order.orderId + " for " + order.name);
            makeOrder(order.time);
            System.out.println("Order " + order.orderId + " for " + order.name + " finished\n");
        }
    }
}

