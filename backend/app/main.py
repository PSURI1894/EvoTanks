import asyncio, json, uuid, time
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, BackgroundTasks
from pydantic import BaseModel
from typing import Dict
import numpy as np
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # OK for demo. Use specific origins in production.
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# In-memory starter backend for EvoTanks
app = FastAPI(title="EvoTanks Backend (Starter)")

JOBS: Dict[str, Dict] = {}
GENOMES: Dict[str, Dict] = {}
WS_CONNECTIONS: Dict[str, list] = {}

# ---------- Models ----------
class TrainRequest(BaseModel):
    pop_size: int = 28
    gens: int = 60
    mutation_rate: float = 0.06
    mutation_scale: float = 0.4
    eval_time: float = 8.0

# ---------- Utilities & small net ----------
INP, HID, OUT = 6, 8, 3
WEIGHT_COUNT = INP*HID + HID*OUT + HID + OUT

def genome_to_net(genome: np.ndarray):
    idx = 0
    W1 = genome[idx: idx+INP*HID].reshape((HID, INP)); idx += INP*HID
    W2 = genome[idx: idx+HID*OUT].reshape((OUT, HID)); idx += HID*OUT
    b1 = genome[idx: idx+HID]; idx += HID
    b2 = genome[idx: idx+OUT]; idx += OUT
    return W1, W2, b1, b2

def activate_net(net, x):
    W1, W2, b1, b2 = net
    h = np.tanh(W1.dot(x) + b1)
    out = np.tanh(W2.dot(h) + b2)
    return out

# Simple deterministic-ish evaluation (fast)
def eval_genome(genome: np.ndarray, eval_time: float = 8.0):
    net = genome_to_net(genome)
    # Use genome-sum seed to create repeatable pseudo-random environment
    seed = int(abs(float(np.sum(genome))) * 1e6) % (2**31-1)
    rng = np.random.RandomState(seed)
    total = 0.0
    t = 0.0
    dt = 0.1
    while t < eval_time:
        inp = rng.rand(INP)
        out = activate_net(net, inp)
        fitness_step = float(out[1]) * 1.0 - abs(float(out[0]))*0.1 + rng.rand()*0.1
        total += fitness_step
        t += dt
    return float(total)

# GA helpers
def init_population(pop_size):
    return [np.random.normal(0,1,WEIGHT_COUNT).astype(np.float32) for _ in range(pop_size)]

def tournament_select(pop, fits, k=3):
    i = np.random.randint(len(pop))
    best = i
    for _ in range(k-1):
        j = np.random.randint(len(pop))
        if fits[j] > fits[best]:
            best = j
    return pop[best].copy()

def crossover(a,b):
    alpha = np.random.rand(len(a)).astype(np.float32)
    child = a*alpha + b*(1-alpha)
    return child

def mutate(gen, mutation_rate, mutation_scale):
    for i in range(len(gen)):
        if np.random.rand() < mutation_rate:
            gen[i] += np.random.normal(0, mutation_scale)
    return gen

async def broadcast(job_id: str, payload: dict):
    conns = WS_CONNECTIONS.get(job_id, [])
    for ws in conns[:]:
        try:
            await ws.send_json(payload)
        except Exception:
            try:
                await ws.close()
            except:
                pass
            conns.remove(ws)
    WS_CONNECTIONS[job_id] = conns

async def run_training_job(job_id: str):
    job = JOBS[job_id]
    params = job["params"]
    pop_size = int(params["pop_size"])
    gens = int(params["gens"])
    mut_rate = float(params["mutation_rate"])
    mut_scale = float(params["mutation_scale"])
    eval_time = float(params["eval_time"])
    pop = init_population(pop_size)
    best_genome = None
    best_fit = -1e9
    job["status"] = "running"
    await broadcast(job_id, {"type":"status","status":"running"})
    for g in range(1, gens+1):
        fits = []
        for i, genome in enumerate(pop):
            f = eval_genome(genome, eval_time)
            fits.append(f)
            if i % max(1, pop_size//6) == 0:
                await broadcast(job_id, {"type":"progress","gen":g,"eval":i+1,"pop":pop_size,"current_best": max(fits)})
            await asyncio.sleep(0)
        avg = float(np.mean(fits))
        gen_best = float(np.max(fits))
        gen_best_idx = int(np.argmax(fits))
        if gen_best > best_fit:
            best_fit = gen_best
            best_genome = pop[gen_best_idx].copy()
        await broadcast(job_id, {"type":"generation","gen":g,"best":gen_best,"avg":avg,"global_best":best_fit})
        newpop = [pop[gen_best_idx].copy()]
        while len(newpop) < pop_size:
            a = tournament_select(pop, fits, k=3)
            b = tournament_select(pop, fits, k=3)
            child = crossover(a,b)
            child = mutate(child, mut_rate, mut_scale)
            newpop.append(child)
        pop = newpop
    JOBS[job_id]["status"] = "finished"
    JOBS[job_id]["best_fitness"] = float(best_fit)
    gid = str(uuid.uuid4())
    GENOMES[gid] = {"id": gid, "genome": best_genome.tolist(), "fitness": float(best_fit), "created_at": time.time()}
    JOBS[job_id]["best_genome_id"] = gid
    await broadcast(job_id, {"type":"finished", "best_fitness": best_fit, "genome_id": gid})

# REST endpoints
@app.post("/api/train")
async def start_train(req: TrainRequest, background_tasks: BackgroundTasks):
    job_id = str(uuid.uuid4())
    JOBS[job_id] = {"id": job_id, "status": "queued", "params": req.dict(), "created_at": time.time()}
    background_tasks.add_task(run_training_job, job_id)
    return {"job_id": job_id}

@app.get("/api/job/{job_id}")
async def get_job(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        return {"error": "not found"}
    return job

@app.get("/api/genomes")
async def list_genomes():
    return list(GENOMES.values())

@app.get("/api/genome/{gid}")
async def get_genome(gid: str):
    g = GENOMES.get(gid)
    if not g:
        return {"error":"not found"}
    return g

# WebSocket for updates
@app.websocket("/ws/jobs/{job_id}")
async def ws_job(websocket: WebSocket, job_id: str):
    await websocket.accept()
    conns = WS_CONNECTIONS.get(job_id, [])
    conns.append(websocket)
    WS_CONNECTIONS[job_id] = conns
    try:
        while True:
            msg = await websocket.receive_text()
            await asyncio.sleep(0.01)
    except WebSocketDisconnect:
        conns = WS_CONNECTIONS.get(job_id, [])
        if websocket in conns:
            conns.remove(websocket)
        WS_CONNECTIONS[job_id] = conns
