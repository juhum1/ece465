# CoffeeGrid — ECE 465 Final Project

A distributed Starbucks-style order processing system built on Kubernetes.  
**Intro:** orders flow in through a web UI, get dispatched over TCP to 3 barista worker pods, and results stream back live 

---

## Architecture

```
Browser (UI)
    │  HTTP REST
    ▼
Master Pod (FastAPI :8000)
    │  TCP :6000 (custom protocol)
    ├─► Worker Pod 1 (barista)
    ├─► Worker Pod 2 (barista)
    └─► Worker Pod 3 (barista)
```

### Protocol 

| Direction | Message | Meaning |
|---|---|---|
| Worker → Master | `REGISTER <worker_id>`                  | Worker connects |
| Master → Worker | `ACK_REGISTER`                          | Acknowledge |
| Master → Worker | `MAKE_ORDER <id> <work> <name> <drink>` | Dispatch order |
| Worker → Master | `ORDER_STARTED <id>`                    | Worker picked it up |
| Worker → Master | `LOG <worker_id> <msg>`                 | Distributed log |
| Worker → Master | `ORDER_DONE <id>`                       | Order complete |

---

## Files

```
coffeegrid/
├── master/
│   ├── main.py              # FastAPI master — TCP server + REST API
│   ├── requirements.txt
│   ├── Dockerfile
│   └── frontend/
│       ├── index.html       # AngularJS order board UI
│       ├── app.js           # AngularJS controller
│       └── style.css        # Glassmorphism green theme
├── worker/
│   ├── worker.py            # Async TCP worker — connects, registers, processes orders
│   ├── requirements.txt
│   └── Dockerfile
└── helm/coffeegrid/
    ├── Chart.yaml
    ├── values.yaml
    └── templates/
        ├── _helpers.tpl
        ├── master-deployment.yaml
        ├── master-service.yaml
        └── worker-deployment.yaml
```
---

## Running Locally (Minikube)
Link to download minikub: https://minikube.sigs.k8s.io/docs/start/
```bash
# 1. Start minikube
minikube start

# 2. Point Docker to minikube's daemon
eval $(minikube docker-env)

# 3. Build images
docker build -t coffeegrid-master:latest ./master
docker build -t coffeegrid-worker:latest ./worker

# 4. Deploy with Helm
helm install coffeegrid ./helm/coffeegrid

# 5. Watch pods come up
kubectl get pods -w

# 6. Open the UI
minikube service coffeegrid-master-svc --url
# Visit the returned URL in your browser
```

## Simulating a Failure (for demo)

```bash
# Kill one worker pod mid-order to trigger fault recovery
kubectl delete pod <worker-pod-name>

# Watch master detect disconnect and requeue the order in the logs
kubectl logs -l app.kubernetes.io/name=coffeegrid-master -f
```
