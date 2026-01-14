import httpx
from fastapi import FastAPI, Request
from itertools import cycle

app = FastAPI()

BACKENDS = [
    "http://127.0.0.1:8001",
    "http://127.0.0.1:8002",
    "http://127.0.0.1:8003",
]

backend_pool = cycle(BACKENDS)

@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
async def proxy(request: Request, path: str):
    backend = next(backend_pool)
    url = f"{backend}/{path}"

    async with httpx.AsyncClient() as client:
        resp = await client.request(
            request.method,
            url,
            headers=dict(request.headers),
            content=await request.body(),
        )

    return resp.text
