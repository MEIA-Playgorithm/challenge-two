"""The decisions service app: wiring, the error handler and the server start. The routes sit in routes/."""

import argparse

import uvicorn
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from errors import BadRequestError
from routes import genetic_algorithm, mdp
from settings import load_settings

# A search keeps 1 processor busy, so each process answers 1 search at a time. The service keeps no state.
WORKERS = 4


def handle_bad_request(_request: Request, error: Exception) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": str(error)})


def handle_validation_error(_request: Request, error: Exception) -> JSONResponse:
    # The default answer repeats the bad input, and JSON cannot hold NaN or infinity.
    if not isinstance(error, RequestValidationError):
        raise error
    details = [{"type": e["type"], "loc": e["loc"], "msg": e["msg"]} for e in error.errors()]
    return JSONResponse(status_code=422, content={"detail": details})


def create_app() -> FastAPI:
    app = FastAPI(title="Playgorithm decisions service")
    app.add_exception_handler(BadRequestError, handle_bad_request)
    app.add_exception_handler(RequestValidationError, handle_validation_error)

    app.include_router(genetic_algorithm.router)
    app.include_router(mdp.router)
    return app


settings = load_settings()
app = create_app()


def main() -> None:
    parser = argparse.ArgumentParser(description="Start the decisions service.")
    parser.add_argument("--dev", action="store_true", help="Reload when the code changes.")
    args = parser.parse_args()

    if args.dev:
        # Uvicorn reloads only an app it can import again by name.
        uvicorn.run("main:app", host=settings.host, port=settings.port, reload=True)
    else:
        # Uvicorn starts more processes only for an app it can import by name.
        uvicorn.run("main:app", host=settings.host, port=settings.port, workers=WORKERS)


if __name__ == "__main__":
    main()
