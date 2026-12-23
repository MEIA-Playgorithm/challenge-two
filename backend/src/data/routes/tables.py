"""The routes of the Data page: browse the raw, processed and feature tables."""

from typing import Annotated

from fastapi import APIRouter, Query

from data.injury_audit import InjuryAuditSeason
from data.table_view import (
    CatalogueSource,
    PreparedTable,
    PreparedTableSummary,
    RawTable,
    RawTableSummary,
    TablePage,
)
from dependencies import InjuryAuditServiceDep, TableServiceDep

router = APIRouter(tags=["Data"])


@router.get("/data/catalogue")
def get_catalogue(service: TableServiceDep) -> list[CatalogueSource]:
    return service.catalogue()


@router.get("/data/injury-audit")
def get_injury_audit(service: InjuryAuditServiceDep) -> list[InjuryAuditSeason]:
    return service.injury_audit()


@router.get("/data/raw")
def get_raw_tables(service: TableServiceDep) -> list[RawTable]:
    return service.list_raw_tables()


@router.get("/data/raw/{name}/summary")
def get_raw_summary(name: str, service: TableServiceDep) -> RawTableSummary:
    return service.raw_summary(name)


@router.get("/data/raw/{name}/rows")
def get_raw_rows(
    name: str,
    service: TableServiceDep,
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TablePage:
    return service.raw_rows(name, limit, offset)


@router.get("/data/processed")
def get_processed_tables(service: TableServiceDep) -> list[PreparedTable]:
    return service.list_tables("processed")


@router.get("/data/processed/{name}/summary")
def get_processed_summary(name: str, service: TableServiceDep) -> PreparedTableSummary:
    return service.summary("processed", name)


@router.get("/data/processed/{name}/rows")
def get_processed_rows(
    name: str,
    service: TableServiceDep,
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TablePage:
    return service.rows("processed", name, limit, offset)


@router.get("/data/features")
def get_feature_tables(service: TableServiceDep) -> list[PreparedTable]:
    return service.list_tables("features")


@router.get("/data/features/{name}/summary")
def get_feature_summary(name: str, service: TableServiceDep) -> PreparedTableSummary:
    return service.summary("features", name)


@router.get("/data/features/{name}/rows")
def get_feature_rows(
    name: str,
    service: TableServiceDep,
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TablePage:
    return service.rows("features", name, limit, offset)
