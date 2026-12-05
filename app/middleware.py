import logging
import os
import time
import uuid

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.errors import error_response

load_dotenv()

logger = logging.getLogger("uvicorn.error")  # prints in the terminal that runs uvicorn


def cors_origins() -> list[str]:
    """The browser origins allowed to call the API, from CORS_ORIGINS in .env."""
    raw = os.getenv("CORS_ORIGINS", "")
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


def register_middleware(app: FastAPI) -> None:
    # The LAST middleware added is the OUTERMOST: it sees the request first
    # and the response last. So add the inner one first and CORS at the end.

    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        request_id = uuid.uuid4().hex[:8]
        request.state.request_id = request_id
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception as exc:
            # A crash would skip the code below and, further out, reach the browser
            # without CORS headers, which it reports as a CORS error. Turn it into a
            # normal 500 here, inside CORS, so the browser can read it.
            logger.error(
                "Unhandled error on %s %s [%s]",
                request.method,
                request.url.path,
                request_id,
                exc_info=exc,
            )
            response = error_response(500, "internal_error", "Something went wrong on our side")
        elapsed_ms = (time.perf_counter() - started) * 1000
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Process-Time"] = f"{elapsed_ms:.1f}ms"
        logger.info(
            "%s %s -> %s in %.1f ms [%s]",
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
            request_id,
        )
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins(),
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["X-Request-ID", "X-Process-Time"],
    )
