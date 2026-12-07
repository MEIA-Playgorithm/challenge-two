"""The providers of the routes. Each one reads an object that create_app keeps on the app state."""

from typing import Annotated

from fastapi import Depends, Request

from settings import Settings
from store import Store


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


SettingsDep = Annotated[Settings, Depends(get_settings)]


def get_store(request: Request) -> Store:
    return request.app.state.store


StoreDep = Annotated[Store, Depends(get_store)]
