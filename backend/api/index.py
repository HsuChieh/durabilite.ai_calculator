"""Durabilité.ai Calculator API (FastAPI), deployable as a Vercel Python function.

Run locally from the backend folder:  uvicorn api.index:app --reload
"""

import os
import sys
from pathlib import Path
from typing import Literal

# Vercel runs this file as the function entry point: make the `calculator` package importable.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ecologits  # noqa: E402
from fastapi import FastAPI, HTTPException, Query  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from calculator import catalog, equivalents, impacts as calc  # noqa: E402

app = FastAPI(
    title="Durabilité.ai Calculator API",
    version="0.1.0",
    description="Environmental impacts of LLM usage for companies, computed with EcoLogits. "
                "Units: energy kWh, gwp kgCO2eq, adpe kgSbeq, pe MJ, wcf L.",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

# Comma-separated list of allowed frontend origins; "*" by default (public, read-only API without cookies).
_origins = [o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "*").split(",") if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=_origins, allow_methods=["GET", "POST"], allow_headers=["*"])


# ---------------------------------------------------------------------------- schemas

class RequestInput(BaseModel):
    provider: str = Field(examples=["openai"], description="EcoLogits provider id, as returned by /api/models.")
    model: str = Field(examples=["gpt-4o-mini"])
    output_tokens: int = Field(ge=1, le=1_000_000, examples=[400])
    zone: str | None = Field(None, description="Electricity mix zone (ISO 3166-1 alpha-3 or WOR). "
                                                "Defaults to the provider's data center location.")
    datacenter_pue: float | None = Field(None, ge=1, description="Defaults to the provider's PUE.")
    datacenter_wue: float | None = Field(None, ge=0, description="On-site WUE in L/kWh. Defaults to the provider's.")


class CompanyInput(RequestInput):
    employees: int = Field(ge=1, le=10_000_000, examples=[10])
    usage_percent: float = Field(gt=0, le=100, examples=[80], description="% of employees using LLMs daily.")
    requests_per_day: float = Field(gt=0, le=100_000, examples=[20], description="Requests per user per day.")


class ExpertInput(BaseModel):
    active_parameters_b: float = Field(gt=0, le=100_000, description="Active parameters, in billions.")
    total_parameters_b: float = Field(gt=0, le=100_000, description="Total parameters, in billions.")
    output_tokens: int = Field(ge=1, le=1_000_000)
    zone: str = Field("WOR", description="Electricity mix zone.")
    datacenter_pue: float = Field(1.2, ge=1)
    datacenter_wue: float = Field(0.5, ge=0)
    mix_gwp: float | None = Field(None, ge=0, description="Override, kgCO2eq/kWh.")
    mix_adpe: float | None = Field(None, ge=0, description="Override, kgSbeq/kWh.")
    mix_pe: float | None = Field(None, ge=0, description="Override, MJ/kWh.")
    mix_wue: float | None = Field(None, ge=0, description="Override, off-site L/kWh.")


# ---------------------------------------------------------------------------- helpers

def _compute(body: RequestInput):
    try:
        return calc.request_impacts(
            provider=body.provider, model_name=body.model, output_tokens=body.output_tokens,
            zone=body.zone, datacenter_pue=body.datacenter_pue, datacenter_wue=body.datacenter_wue,
        )
    except calc.ImpactError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e


def _means(serialized: dict) -> tuple[float, float, float]:
    t = serialized["total"]
    return t["energy"]["mean"], t["gwp"]["mean"], t["wcf"]["mean"]


# ---------------------------------------------------------------------------- routes

@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "ecologits_version": ecologits.__version__}


@app.get("/api/models")
def models(all: bool = Query(False, description="List every EcoLogits model instead of the curated list.")) -> list[dict]:
    return catalog.list_models(include_all=all)


@app.get("/api/prompts")
def prompts() -> list[dict]:
    return catalog.PROMPTS


@app.get("/api/providers/{provider}")
def provider_defaults(provider: str) -> dict:
    """Default data center location, PUE and WUE (midpoint when EcoLogits gives a range)."""
    return calc.provider_defaults(provider)


@app.get("/api/electricity-mixes")
def electricity_mixes() -> list[dict]:
    return calc.list_electricity_mixes()


@app.post("/api/impacts")
def request_impacts(body: RequestInput) -> dict:
    """Impacts of a single request, plus the "1% of the world, every day for a year" scenario."""
    impacts = _compute(body)
    result = calc.serialize(impacts)
    scale = equivalents.ONE_PERCENT_WORLD_POPULATION * equivalents.DAYS_PER_YEAR
    return {
        "impacts": result,
        "equivalents": equivalents.daily_equivalents(*_means(result)),
        "world_scenario": {
            "multiplier": scale,
            "equivalents": equivalents.yearly_equivalents(*(v * scale for v in _means(result))),
        },
        "warnings": [w.code for w in impacts.warnings or []],
    }


@app.post("/api/company")
def company_impacts(body: CompanyInput) -> dict:
    """Daily and yearly impacts of a company's LLM usage."""
    impacts = _compute(body)
    requests_per_day = body.employees * body.usage_percent / 100 * body.requests_per_day
    workdays = equivalents.WORKDAYS_PER_YEAR_FRANCE
    per_request = calc.serialize(impacts)
    daily = calc.serialize(impacts, requests_per_day)
    yearly = calc.serialize(impacts, requests_per_day * workdays)
    return {
        "requests_per_day": requests_per_day,
        "workdays_per_year": workdays,
        "per_request": per_request,
        "daily": {"impacts": daily, "equivalents": equivalents.daily_equivalents(*_means(daily))},
        "yearly": {"impacts": yearly, "equivalents": equivalents.yearly_equivalents(*_means(yearly))},
        "warnings": [w.code for w in impacts.warnings or []],
    }


@app.post("/api/expert")
def expert_impacts(body: ExpertInput) -> dict:
    """Impacts for a custom model size, electricity mix and data center."""
    try:
        impacts, factors = calc.expert_impacts(
            active_parameters_b=body.active_parameters_b,
            total_parameters_b=body.total_parameters_b,
            output_tokens=body.output_tokens,
            zone=body.zone,
            datacenter_pue=body.datacenter_pue,
            datacenter_wue=body.datacenter_wue,
            mix_overrides={"gwp": body.mix_gwp, "adpe": body.mix_adpe, "pe": body.mix_pe, "wue": body.mix_wue},
        )
    except calc.ImpactError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    return {"impacts": calc.serialize(impacts), "electricity_mix": factors}
