"""Endpoints of the Results and Comparison pages (/api/results)."""

from typing import Annotated

from fastapi import APIRouter, Path, Request

from robodocs.server.results import bundles, final_runs, schemas
from robodocs.server.results import compare as compare_modes
from robodocs.server.results import service as summary
from robodocs.server.site.router import _view

router = APIRouter(prefix="/api/results", tags=["results"])


@router.get("/steps", response_model=schemas.StepComparison)
def get_step_comparison(request: Request):
    return _view(request).step_comparison()


@router.get("/bundles", response_model=schemas.BundleList)
def list_bundles():
    return {"split": "all", "bundles": final_runs.listed() + bundles.listed()}


@router.get("/bundles/{name}", response_model=schemas.Bundle)
def get_bundle(name: Annotated[str, Path(pattern=r"^[A-Za-z0-9_.-]+$")]):
    return final_runs.detail(name) or bundles.detail(name)


@router.get("/paired", response_model=schemas.PairedRows)
def get_paired():
    return {"split": "all", "rows": bundles.paired() + final_runs.paired()}


@router.get("/summary", response_model=schemas.ResultsSummary)
def get_results_summary():
    return summary.build()


@router.get("/modes-comparison", response_model=schemas.ModesComparison)
def get_modes_comparison():
    return compare_modes.build()
