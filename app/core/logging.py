import logging
import time
import uuid

from fastapi import Request


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


async def request_logging_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    start = time.perf_counter()

    logger = logging.getLogger("atoma.api")
    adapter = logging.LoggerAdapter(logger, {"request_id": request_id})

    response = await call_next(request)

    duration_ms = round((time.perf_counter() - start) * 1000, 2)
    adapter.info(
        f"request_id={request_id} {request.method} {request.url.path} status={response.status_code} duration_ms={duration_ms}"
    )
    response.headers["X-Request-ID"] = request_id
    return response
