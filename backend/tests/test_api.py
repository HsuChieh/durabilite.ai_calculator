import pytest
from fastapi.testclient import TestClient

from api.index import app
from calculator import catalog, equivalents

client = TestClient(app)


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["ecologits_version"].startswith("0.12")


def test_curated_models_all_exist():
    listed = {(m["provider"], m["name"]) for m in client.get("/api/models").json()}
    expected = {(p, n) for p, names in catalog.MAIN_MODELS.items() for n in names}
    assert listed == expected


def test_all_models_is_larger():
    assert len(client.get("/api/models", params={"all": True}).json()) > len(client.get("/api/models").json())


@pytest.mark.parametrize("model", catalog.list_models())
def test_every_curated_model_computes(model):
    r = client.post("/api/impacts", json={"provider": model["provider"], "model": model["name"], "output_tokens": 400})
    assert r.status_code == 200, r.text
    total = r.json()["impacts"]["total"]
    for criterion in ("energy", "gwp", "adpe", "pe", "wcf"):
        v = total[criterion]
        assert 0 < v["min"] <= v["mean"] <= v["max"]


def test_embodied_has_no_water():
    r = client.post("/api/impacts", json={"provider": "openai", "model": "gpt-4o-mini", "output_tokens": 400})
    assert "wcf" not in r.json()["impacts"]["embodied"]
    assert "wcf" in r.json()["impacts"]["usage"]


def test_company_scaling():
    body = {"provider": "anthropic", "model": "claude-sonnet-4-5-20250929", "output_tokens": 170,
            "employees": 50, "usage_percent": 40, "requests_per_day": 10}
    data = client.post("/api/company", json=body).json()
    assert data["requests_per_day"] == pytest.approx(200)
    per_request = data["per_request"]["total"]["energy"]["mean"]
    daily = data["daily"]["impacts"]["total"]["energy"]["mean"]
    yearly = data["yearly"]["impacts"]["total"]["energy"]["mean"]
    assert daily == pytest.approx(per_request * 200)
    assert yearly == pytest.approx(daily * equivalents.WORKDAYS_PER_YEAR_FRANCE)
    assert data["daily"]["equivalents"]["water_bottles"] == pytest.approx(
        data["daily"]["impacts"]["total"]["wcf"]["mean"] / 0.75)


def test_zone_and_datacenter_overrides_change_results():
    base = {"provider": "openai", "model": "gpt-4o-mini", "output_tokens": 400}
    usa = client.post("/api/impacts", json=base).json()["impacts"]["total"]
    fra = client.post("/api/impacts", json={**base, "zone": "FRA"}).json()["impacts"]["total"]
    assert fra["gwp"]["mean"] < usa["gwp"]["mean"]  # French electricity is low-carbon
    dry = client.post("/api/impacts", json={**base, "datacenter_wue": 0}).json()["impacts"]["total"]
    assert dry["wcf"]["mean"] < usa["wcf"]["mean"]


def test_unknown_model_is_404():
    r = client.post("/api/impacts", json={"provider": "openai", "model": "nope", "output_tokens": 10})
    assert r.status_code == 404
    assert "nope" in r.json()["detail"]


def test_unknown_zone_is_404():
    r = client.post("/api/impacts", json={"provider": "openai", "model": "gpt-4o-mini", "output_tokens": 10,
                                          "zone": "XXX"})
    assert r.status_code == 404


@pytest.mark.parametrize("body", [
    {"provider": "openai", "model": "gpt-4o-mini", "output_tokens": 0},
    {"provider": "openai", "model": "gpt-4o-mini", "output_tokens": 10, "datacenter_pue": 0.5},
])
def test_invalid_input_is_422(body):
    assert client.post("/api/impacts", json=body).status_code == 422


def test_expert_mode_and_overrides():
    body = {"active_parameters_b": 70, "total_parameters_b": 70, "output_tokens": 400, "zone": "FRA",
            "datacenter_pue": 1.2, "datacenter_wue": 0.5}
    base = client.post("/api/expert", json=body).json()
    assert base["electricity_mix"]["gwp"] == pytest.approx(0.04144)
    dirty = client.post("/api/expert", json={**body, "mix_gwp": 1.0}).json()
    assert dirty["impacts"]["total"]["gwp"]["mean"] > base["impacts"]["total"]["gwp"]["mean"]


def test_provider_defaults_and_mixes():
    d = client.get("/api/providers/mistralai").json()
    assert d == {"location": "SWE", "pue": pytest.approx(1.16), "wue": pytest.approx(0.09)}
    zones = {m["zone"] for m in client.get("/api/electricity-mixes").json()}
    assert {"WOR", "FRA", "USA"} <= zones
