"""The ML service app: wiring, the error handlers and the server start. The routes sit in routes/."""

import argparse

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from errors import BadRequestError, NotFoundError
from routes import models, training
from settings import Settings, load_settings
from store import Store


def handle_not_found(_request: Request, error: Exception) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": str(error)})


def handle_bad_request(_request: Request, error: Exception) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": str(error)})


def create_app(settings: Settings) -> FastAPI:
    app = FastAPI(title="Playgorithm ML service")
    app.add_exception_handler(NotFoundError, handle_not_found)
    app.add_exception_handler(BadRequestError, handle_bad_request)

    app.state.settings = settings
    app.state.store = Store(settings.models_dir)
    app.include_router(training.router)
    app.include_router(models.router)
    return app


settings = load_settings()
app = create_app(settings)


def main() -> None:
    parser = argparse.ArgumentParser(description="Start the ML service.")
    parser.add_argument("--dev", action="store_true", help="Reload when the code changes.")
    args = parser.parse_args()

    if args.dev:
        # Uvicorn reloads only an app it can import again by name.
        uvicorn.run("main:app", host=settings.host, port=settings.port, reload=True)
    else:
        uvicorn.run(app, host=settings.host, port=settings.port)


if __name__ == "__main__":
    main()
