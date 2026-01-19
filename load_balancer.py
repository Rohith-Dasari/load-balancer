import asyncio
import httpx
from fastapi import FastAPI, Request, Response
from typing import List
from contextlib import asynccontextmanager

BACKENDS = [
    "http://127.0.0.1:8001",
    "http://127.0.0.1:8002",
    "http://127.0.0.1:8003",
]


class BackendPool:
    def __init__(self, backends: List[str]):
        self.backends = backends
        self.index = 0
        self.lock = asyncio.Lock()

    async def get_next(self) -> str:
        async with self.lock:
            if not self.backends:
                raise Exception("service unavailable")
            backend = self.backends[self.index]
            self.index = (self.index + 1) % len(self.backends)
            return backend

    async def set_backends(self, new_list):
        async with self.lock:
            self.backends = new_list
            self.index = 0


async def is_healthy(url: str) -> bool:
    try:
        async with httpx.AsyncClient() as client:
            r = await client.get(url + "/health")
            return r.status_code == 200
    except:
        return False


async def health_checker(backend_pool):
    while True:
        healthy = []
        for backend in BACKENDS:
            if await is_healthy(backend):
                print("{backend} healthy")
                healthy.append(backend)
            else:
                print("{backend} down")
        await backend_pool.set_backends(healthy)
        await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.backend_pool = BackendPool(BACKENDS.copy())
    task = asyncio.create_task(health_checker(app.state.backend_pool))
    yield
    task.cancel()


app = FastAPI(lifespan=lifespan)


@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def proxy(request: Request, path: str):
    pool = request.app.state.backend_pool
    try:
        backend = await pool.get_next()
    except Exception:
        return Response("no healthy backends", status_code=503)
    url = f"{backend}/{path}"
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.request(
            method=request.method,
            url=url,
            headers=dict(request.headers),
            content=await request.body(),
            params=dict(request.query_params),
        )
    return Response(
        content=resp.content,
        status_code=resp.status_code,
        headers=dict(resp.headers),
    )
