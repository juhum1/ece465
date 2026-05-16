import asyncio
import os
import socket
import logging


# Configuration & Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("BaristaWorker")

# Master host/port injected via Kubernetes environment variables;
# defaults allow local testing without a cluster
MASTER_HOST = os.environ.get("MASTER_HOST", "127.0.0.1")
MASTER_PORT = int(os.environ.get("MASTER_PORT", 6000))

# Use the pod's hostname as the unique worker ID (Kubernetes sets this to the pod name)
WORKER_ID = socket.gethostname()


# Helpers
async def log_to_master(writer, msg):
    """
    Log a message locally AND forward it to the master over TCP.
    The master will display it in the UI log console.
    Format: LOG <worker_id> <message>
    Silently ignores write errors (e.g., if the connection dropped).
    """
    logger.info(msg)
    if writer:
        try:
            header = f"LOG {WORKER_ID} {msg}\n"
            writer.write(header.encode('utf-8'))
            await writer.drain()
        except:
            pass  # Don't crash on a broken pipe; the outer loop will reconnect

def make_order(work_units: int) -> int:
    """
    CPU-bound 'brewing' simulation — intentionally heavy so orders take
    noticeable time and demonstrate distributed load across workers.
    Runs in a thread executor so it doesn't block the asyncio event loop.
    Returns the sum of squares up to work_units (the actual value is unused).
    """
    total = 0
    for i in range(work_units):
        total += i * i
    return total


# Main Worker Loop
async def worker_loop():
    """
    Persistent loop that connects to the master, registers, and processes orders.
    On any connection error it waits 5 s and reconnects — this makes the worker
    resilient to master restarts and transient network issues inside the cluster.

    Protocol flow:
      Worker → Master : REGISTER <worker_id>
      Master → Worker : ACK_REGISTER
      Master → Worker : MAKE_ORDER <id> <work_units> <name> <drink>
      Worker → Master : ORDER_STARTED <id>
      Worker → Master : LOG <worker_id> <msg>   (during processing)
      Worker → Master : ORDER_DONE <id>
    """
    logger.info(f"Barista {WORKER_ID} starting. Connecting to Master {MASTER_HOST}:{MASTER_PORT}")

    while True:  # Outer loop: reconnect on failure
        try:
            reader, writer = await asyncio.open_connection(MASTER_HOST, MASTER_PORT)
            logger.info("Connected to Master.")

            # --- Registration handshake ---
            writer.write(f"REGISTER {WORKER_ID}\n".encode('utf-8'))
            await writer.drain()

            ack = await reader.readline()
            if ack.decode('utf-8').strip() == "ACK_REGISTER":
                logger.info("Registered with Master.")
                await log_to_master(writer, "Registered and ready for orders.")

            # --- Order processing loop ---
            while True:
                line = await reader.readline()
                if not line:
                    # Master closed the connection
                    logger.warning("Connection closed by Master.")
                    break

                msg = line.decode('utf-8').strip()
                if not msg:
                    continue

                parts = msg.split()
                cmd = parts[0]

                if cmd == "MAKE_ORDER":
                    # Parse the order fields sent by the master
                    order_id   = parts[1]
                    work_units = int(parts[2])
                    name       = parts[3].replace("_", " ")   # underscores → spaces
                    drink      = parts[4].replace("_", " ") if len(parts) > 4 else "Coffee"

                    await log_to_master(writer, f"Starting order #{order_id}: {drink} for {name}")

                    # Tell the master we've picked up this order (triggers "preparing" status)
                    writer.write(f"ORDER_STARTED {order_id}\n".encode('utf-8'))
                    await writer.drain()

                    # Run the CPU-heavy work in a thread pool so the event loop stays free
                    # to handle incoming messages (e.g., a second MAKE_ORDER if overloaded)
                    loop = asyncio.get_event_loop()
                    await loop.run_in_executor(None, make_order, work_units)

                    await log_to_master(writer, f"Finished order #{order_id}: {drink} for {name} ✓")

                    # Notify the master the order is complete
                    writer.write(f"ORDER_DONE {order_id}\n".encode('utf-8'))
                    await writer.drain()

        except Exception as e:
            logger.error(f"Connection error: {e}")
            # Wait before retrying so we don't spam reconnect attempts
            await asyncio.sleep(5)


# Entry Point
if __name__ == '__main__':
    try:
        asyncio.run(worker_loop())
    except KeyboardInterrupt:
        logger.info("Barista shutting down.")
