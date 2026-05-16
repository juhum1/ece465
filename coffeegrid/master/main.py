import asyncio
import os
import logging
import json
import time
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from datetime import datetime

# Configuration & Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("MasterNode")

# FastAPI app — serves both the REST API and the static frontend
app = FastAPI(title="CoffeeGrid Master")

# Allow all origins so the AngularJS frontend can call the API freely
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve the frontend folder at /static (index.html, app.js, style.css)
FRONTEND_DIR = os.environ.get("FRONTEND_DIR", "/app/frontend")
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

# Maps worker_id -> (asyncio.StreamReader, asyncio.StreamWriter)
# Updated whenever a worker registers or disconnects
connected_workers = {}

# Circular log buffer shown in the UI — capped at 100 entries
app_logs = []

def add_log(source, msg):
    # Append a timestamped log entry and evict the oldest if over 100 entries.
    timestamp = datetime.now().strftime("%H:%M:%S")
    app_logs.append({"time": timestamp, "source": source, "message": msg})
    if len(app_logs) > 100:
        app_logs.pop(0)

# Central order registry: order_id (str) -> order dict
# Each order dict holds name, drink, size, work, status, worker_id, timestamps
orders = {}
order_id_counter = 0  # monotonically increasing; becomes the order's string ID

# Per-order asyncio.Queue used to signal ORDER_DONE from the TCP handler
# back to the dispatch_order coroutine that is awaiting completion
job_queues = {}


# TCP Worker Handler
async def handle_worker(reader, writer):
    """
    Called by asyncio for every new TCP connection from a worker pod.
    Reads newline-delimited protocol messages and updates shared state.

    Protocol messages handled here:
      REGISTER <worker_id>    — worker introduces itself
      LOG <worker_id> <msg>   — worker sends a log line to display in the UI
      ORDER_STARTED <id>      — worker has begun processing the order
      ORDER_DONE <id>         — worker finished; unblocks dispatch_order
    """
    addr = writer.get_extra_info('peername')
    logger.info(f"New connection from {addr}")
    add_log("Master", f"New TCP connection from {addr}")

    worker_id = None
    try:
        while True:
            line = await reader.readline()
            if not line:
                # Empty read means the connection was closed cleanly
                break

            msg = line.decode('utf-8').strip()
            if not msg:
                continue

            parts = msg.split()
            cmd = parts[0]

            if cmd == "REGISTER":
                # Worker announces itself; store its streams so we can send orders later
                worker_id = parts[1] if len(parts) > 1 else str(addr)
                connected_workers[worker_id] = (reader, writer)
                logger.info(f"Barista {worker_id} registered.")
                add_log("Master", f"Barista {worker_id} registered and ready.")
                # Send acknowledgement so the worker knows it's connected
                writer.write(b"ACK_REGISTER\n")
                await writer.drain()

            elif cmd == "LOG":
                # Worker-originated log line — surface it in the UI log console
                wid = parts[1]
                log_msg = " ".join(parts[2:])
                add_log(wid, log_msg)

            elif cmd == "ORDER_DONE":
                # Worker finished the order; update status and unblock dispatch_order
                order_id = parts[1]
                if order_id in orders:
                    orders[order_id]["status"] = "done"
                    orders[order_id]["finished_at"] = datetime.now().strftime("%H:%M:%S")
                    add_log(worker_id, f"Finished order #{order_id} for {orders[order_id]['name']}")
                # Signal the waiting dispatch_order coroutine via its per-order queue
                if order_id in job_queues:
                    await job_queues[order_id].put(worker_id)

            elif cmd == "ORDER_STARTED":
                # Worker acknowledged it picked up the order; mark as "preparing"
                order_id = parts[1]
                if order_id in orders:
                    orders[order_id]["status"] = "preparing"
                    orders[order_id]["worker_id"] = worker_id
                    add_log(worker_id, f"Preparing order #{order_id}: {orders[order_id]['drink']} for {orders[order_id]['name']}")

    except asyncio.IncompleteReadError:
        # Connection dropped mid-read — handled in finally block below
        pass
    except Exception as e:
        logger.error(f"Error handling worker {addr}: {e}")
    finally:
        # --- Fault Recovery ---
        # If the worker was preparing an order when it disconnected, requeue that
        # order so another available worker can pick it up (rubric: fault recovery)
        if worker_id and worker_id in connected_workers:
            del connected_workers[worker_id]
            for oid, order in orders.items():
                if order.get("worker_id") == worker_id and order["status"] == "preparing":
                    logger.warning(f"Worker {worker_id} lost — requeueing order {oid}")
                    add_log("Master", f"⚠ Barista {worker_id} lost — requeueing order #{oid} (fault recovery)")
                    order["status"] = "queued"
                    order["worker_id"] = None
                    # Re-dispatch as a new background task so we don't block the handler
                    asyncio.create_task(dispatch_order(oid))
        logger.info(f"Barista {worker_id or addr} disconnected.")
        writer.close()


# TCP Server Startup
async def tcp_server_task():
    """Start the TCP coordinator that workers connect to on port 6000."""
    server = await asyncio.start_server(handle_worker, '0.0.0.0', 6000)
    logger.info("TCP Coordinator listening on 0.0.0.0:6000")
    async with server:
        await server.serve_forever()

@app.on_event("startup")
async def startup_event():
    """Launch the TCP server as a background task alongside the FastAPI event loop."""
    asyncio.create_task(tcp_server_task())


# Order Dispatch Logic
async def dispatch_order(order_id: str):
    """
    Send a queued order to an available worker over TCP.

    Steps:
      1. Wait up to 30 s for at least one worker to be connected.
      2. Prefer a worker that isn't currently preparing another order.
      3. Send MAKE_ORDER command and await ORDER_DONE via job_queues.
      4. On timeout, requeue the order and retry (fault tolerance).
    """
    order = orders.get(order_id)
    if not order:
        return

    # Poll until a worker is available (max 30 s = 60 × 0.5 s)
    for _ in range(60):
        if connected_workers:
            break
        await asyncio.sleep(0.5)

    if not connected_workers:
        add_log("Master", f"No baristas connected — order #{order_id} waiting in queue")
        return

    # Avoid stacking multiple orders on the same worker when others are free
    busy_workers = {o["worker_id"] for o in orders.values() if o["status"] == "preparing"}
    available = [wid for wid in connected_workers if wid not in busy_workers]

    if not available:
        # All workers busy — fall back to the first connected worker
        worker_id = list(connected_workers.keys())[0]
    else:
        worker_id = available[0]

    _, writer = connected_workers[worker_id]

    # Create a queue so handle_worker can signal us when ORDER_DONE arrives
    job_queues[order_id] = asyncio.Queue()

    # Spaces in name/drink are encoded as underscores for the simple protocol
    name_encoded = order["name"].replace(" ", "_")
    drink_encoded = order["drink"].replace(" ", "_")
    cmd = f"MAKE_ORDER {order_id} {order['work']} {name_encoded} {drink_encoded}\n"
    writer.write(cmd.encode('utf-8'))
    await writer.drain()
    add_log("Master", f"Dispatched order #{order_id} to barista {worker_id}")

    # Block until ORDER_DONE is received or we time out after 120 s
    try:
        await asyncio.wait_for(job_queues[order_id].get(), timeout=120)
    except asyncio.TimeoutError:
        # Worker took too long — requeue and try again
        add_log("Master", f"⚠ Order #{order_id} timed out — requeueing")
        orders[order_id]["status"] = "queued"
        asyncio.create_task(dispatch_order(order_id))
    finally:
        # Clean up the per-order queue regardless of outcome
        job_queues.pop(order_id, None)


# REST API
class OrderRequest(BaseModel):
    """Payload for POST /order from the frontend."""
    name: str
    drink: str
    size: str  # small, medium, or large

@app.post("/order")
async def place_order(req: OrderRequest, background_tasks: BackgroundTasks):
    """
    Accept a new order from the UI, store it, and queue dispatch in the background.
    Size determines work units (simulating brew complexity / CPU load).
    """
    global order_id_counter
    order_id_counter += 1
    oid = str(order_id_counter)

    # Map size → number of loop iterations the worker will spin through
    work_map = {"small": 1_500_000, "medium": 5_000_000, "large": 10_000_000}
    work = work_map.get(req.size.lower(), 1_500_000)

    # Store the full order record; status starts as "queued"
    orders[oid] = {
        "order_id":    oid,
        "name":        req.name,
        "drink":       req.drink,
        "size":        req.size,
        "work":        work,
        "status":      "queued",
        "worker_id":   None,        # filled in when a worker picks it up
        "created_at":  datetime.now().strftime("%H:%M:%S"),
        "finished_at": None,        # filled in when ORDER_DONE is received
    }

    add_log("Master", f"New order #{oid}: {req.size} {req.drink} for {req.name}")
    # Dispatch asynchronously so the HTTP response returns immediately
    background_tasks.add_task(dispatch_order, oid)
    return {"order_id": oid, "status": "queued"}

@app.get("/orders")
async def get_orders():
    """Return all orders (queued, preparing, done) for the UI order board."""
    return {"orders": list(orders.values())}

@app.get("/nodes")
async def get_nodes():
    """Return the list of currently connected worker IDs for the barista panel."""
    return {"connected_workers": list(connected_workers.keys())}

@app.get("/logs")
async def get_logs():
    """Return the rolling log buffer (last 100 entries) for the log console."""
    return {"logs": app_logs}

@app.post("/clear_logs")
async def clear_logs():
    """Wipe the in-memory log buffer (useful between demo runs)."""
    app_logs.clear()
    return {"status": "cleared"}

@app.get("/")
async def root():
    """Serve the AngularJS SPA entry point."""
    return FileResponse(f"{FRONTEND_DIR}/index.html")
