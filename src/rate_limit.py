import time
from collections import Counter

from fastapi import HTTPException, Request, status


class RateLimiter:
    """Límite de peticiones por IP en ventanas de tiempo fijas.

    El recuento vive en memoria: cada proceso lleva el suyo y se pierde al reiniciar.
    """

    def __init__(self, max_requests: int, window_seconds: int):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.window_start = time.monotonic()
        self.hits: Counter[str] = Counter()

    async def __call__(self, request: Request) -> None:
        now = time.monotonic()
        if now - self.window_start >= self.window_seconds:
            self.window_start = now
            self.hits.clear()

        client_ip = request.client.host if request.client else "desconocida"
        self.hits[client_ip] += 1
        if self.hits[client_ip] > self.max_requests:
            retry_after = int(self.window_start + self.window_seconds - now) + 1
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Demasiados intentos. Espera un momento y vuelve a probar.",
                headers={"Retry-After": str(retry_after)},
            )
