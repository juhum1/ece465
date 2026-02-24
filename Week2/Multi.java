import java.util.*;
import java.util.concurrent.*;

public class Multi {
    public static long makeOrder(int time) {
        long total = 0;
        for (int i = 0; i < time; i++) {
            total += (long) i * i;
        }
        return total;
    }
    
    static class Worker implements Callable<String> {
        private int orderId;
        private String name;
        private int time;

        public Worker(int orderId, String name, int time) {
            this.orderId = orderId;
            this.name = name;
            this.time = time;
        }

        @Override
        public String call() {
            makeOrder(time);
            return "Order " + orderId + " for " + name + " finished";
        }
    }

    public static List<Worker> getOrders() {
        Scanner scanner = new Scanner(System.in);
        List<Worker> orders = new ArrayList<>();
        int orderId = 0;

        System.out.println("Enter orders. Type 'done' to finish.");

        while (true) {
            System.out.print("Customer name: ");
            String name = scanner.nextLine();
            if (name.equalsIgnoreCase("done")) {
                break;
            }

            System.out.print("Order size (small/medium/large): ");
            String size = scanner.nextLine().toLowerCase();

            int time;
            switch (size) {
                case "small":
                    time = 150000000;
                    break;
                case "medium":
                    time = 500000000;
                    break;
                case "large":
                    time = 1000000000;
                    break;
                default:
                    System.out.println("Invalid size");
                    continue;
            }

            orders.add(new Worker(orderId, name, time));
            orderId++;
        }

        return orders;
    }

    public static void main(String[] args) throws Exception {
        List<Worker> orders = getOrders();

        ExecutorService executor = Executors.newFixedThreadPool(3);
	CompletionService<String> completion = new ExecutorCompletionService<>(executor);

        for (Worker order : orders) {
            System.out.println("Started order " + order.orderId + " for " + order.name);
	    completion.submit(order);
        }

        for (int i = 0; i < orders.size(); i++) {
            Future<String> finished = completion.take(); 
            System.out.println(finished.get());
        }
        executor.shutdown();
    }
}
