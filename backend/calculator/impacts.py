"""Impact computation on top of EcoLogits, returned as plain numbers.

Units: energy in kWh, gwp in kgCO2eq, adpe in kgSbeq, pe in MJ, wcf in L.
"""

import warnings

from ecologits.electricity_mix_repository import electricity_mixes
from ecologits.impacts.llm import compute_llm_impacts
from ecologits.tracers.utils import PROVIDER_CONFIG_MAP, llm_impacts
from ecologits.utils.range_value import RangeValue

CRITERIA = ("energy", "gwp", "adpe", "pe", "wcf")
UNITS = {"energy": "kWh", "gwp": "kgCO2eq", "adpe": "kgSbeq", "pe": "MJ", "wcf": "L"}


class ImpactError(ValueError):
    """EcoLogits could not compute the impacts (unknown model, zone...)."""


def bounds(value) -> tuple[float, float]:
    if isinstance(value, RangeValue):
        return float(value.min), float(value.max)
    return float(value), float(value)


def value_dict(value, unit: str, factor: float = 1.0) -> dict:
    lo, hi = bounds(value)
    lo, hi = lo * factor, hi * factor
    mean = (lo + hi) / 2
    return {
        "min": lo,
        "max": hi,
        "mean": mean,
        "unit": unit,
        # Half the min-max gap as a percentage of the mean (the "error range" shown in the UI).
        "error_percent": (hi - lo) / (2 * mean) * 100 if mean else 0.0,
    }


def serialize(impacts, factor: float = 1.0) -> dict:
    """Totals, usage and embodied phases of an EcoLogits Impacts object, multiplied by factor."""
    totals = {c: value_dict(getattr(impacts, c).value, UNITS[c], factor) for c in CRITERIA}
    usage = {c: value_dict(getattr(impacts.usage, c).value, UNITS[c], factor) for c in CRITERIA}
    # Water is usage-only in EcoLogits: there is no embodied water.
    embodied = {c: value_dict(getattr(impacts.embodied, c).value, UNITS[c], factor) for c in ("gwp", "adpe", "pe")}
    return {"total": totals, "usage": usage, "embodied": embodied}


def request_impacts(
    provider: str,
    model_name: str,
    output_tokens: int,
    zone: str | None = None,
    datacenter_pue: float | None = None,
    datacenter_wue: float | None = None,
):
    """Impacts of one request. Raises ImpactError when EcoLogits reports an error."""
    # llm_impacts is deprecated for ecologits.estimations.text_impacts, which does not support
    # Hugging Face models yet, so we keep it for every provider until it does.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        impacts = llm_impacts(
            provider=provider,
            model_name=model_name,
            output_token_count=output_tokens,
            request_latency=None,
            electricity_mix_zone=zone,
            datacenter_pue=datacenter_pue,
            datacenter_wue=datacenter_wue,
        )
    if impacts.has_errors:
        raise ImpactError("; ".join(e.message for e in impacts.errors))
    return impacts


def provider_defaults(provider: str) -> dict:
    config = PROVIDER_CONFIG_MAP.get(provider)
    if config is None:
        return {"location": "WOR", "pue": None, "wue": None}

    def mean(v):
        lo, hi = bounds(v)
        return (lo + hi) / 2

    return {"location": config.datacenter_location, "pue": mean(config.datacenter_pue),
            "wue": mean(config.datacenter_wue)}


def expert_impacts(
    active_parameters_b: float,
    total_parameters_b: float,
    output_tokens: int,
    zone: str,
    datacenter_pue: float,
    datacenter_wue: float,
    mix_overrides: dict | None = None,
):
    """Impacts for a custom model and data center (expert mode)."""
    mix = electricity_mixes.find_electricity_mix(zone=zone)
    if mix is None:
        raise ImpactError(f"Could not find electricity mix for `{zone}` zone.")
    factors = {"gwp": mix.gwp, "adpe": mix.adpe, "pe": mix.pe, "wue": mix.wue}
    factors.update({k: v for k, v in (mix_overrides or {}).items() if v is not None})
    return compute_llm_impacts(
        model_active_parameter_count=active_parameters_b,
        model_total_parameter_count=total_parameters_b,
        output_token_count=output_tokens,
        if_electricity_mix_gwp=factors["gwp"],
        if_electricity_mix_adpe=factors["adpe"],
        if_electricity_mix_pe=factors["pe"],
        if_electricity_mix_wue=factors["wue"],
        datacenter_pue=datacenter_pue,
        datacenter_wue=datacenter_wue,
    ), factors


def list_electricity_mixes() -> list[dict]:
    return [
        {"zone": m.zone, "gwp": m.gwp, "adpe": m.adpe, "pe": m.pe, "wue": m.wue,
         "warnings": [w.code for w in m.warnings]}
        for m in electricity_mixes.list_electricity_mixes()
    ]
