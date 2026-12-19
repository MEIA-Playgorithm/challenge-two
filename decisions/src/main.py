"""The decisions service app: wiring, the error handler and the server start. The routes sit in routes/."""

import argparse

import uvicorn
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from errors import BadRequestError
from routes import ahp, genetic_algorithm, linear_program, topsis
from settings import load_settings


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
    app.include_router(linear_program.router)
    app.include_router(ahp.router)
    app.include_router(topsis.router)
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
        uvicorn.run(app, host=settings.host, port=settings.port)


if __name__ == "__main__":
    main()
