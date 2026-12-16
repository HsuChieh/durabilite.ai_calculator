"""Everyday equivalents of impacts (same sources and values as the Streamlit app's Methodology tab).

Inputs are mean impacts in base units: energy kWh, gwp kgCO2eq, wcf L.
"""

KJ_PER_KWH = 3600

RUNNING_KJ_PER_KM = 294          # runningtools.com, 70 kg at 10 km/h
WALKING_KJ_PER_KM = 196          # runningtools.com, 70 kg at 3 km/h
EV_KWH_PER_KM = 0.17             # selectra.info / tesla.com
STREAMING_H_PER_KGCO2EQ = 15.6   # impactco2.fr
BOTTLE_L = 0.75

YEARLY_NUCLEAR_PLANT_KWH = 6e9   # 900 MW plant, 6 TWh/year (edf.fr)
YEARLY_WIND_TURBINE_KWH = 4.2e6  # 2 MW turbine, 4.2 GWh/year (ecologie.gouv.fr)
YEARLY_IRELAND_KWH = 33e9        # 33 TWh/year (wikipedia.org)
PARIS_NYC_FLIGHT_KGCO2EQ = 177_000  # 1.77 t per passenger round trip x 100 passengers (impactco2.fr)
OLYMPIC_POOL_L = 2.5e6           # 50 x 25 x 2 m

WORKDAYS_PER_YEAR_FRANCE = 251
ONE_PERCENT_WORLD_POPULATION = 80_000_000
DAYS_PER_YEAR = 365


def daily_equivalents(energy_kwh: float, gwp_kg: float, wcf_l: float) -> dict:
    energy_kj = energy_kwh * KJ_PER_KWH
    return {
        "walking_km": energy_kj / WALKING_KJ_PER_KM,
        "running_km": energy_kj / RUNNING_KJ_PER_KM,
        "electric_vehicle_km": energy_kwh / EV_KWH_PER_KM,
        "streaming_hours": gwp_kg * STREAMING_H_PER_KGCO2EQ,
        "water_bottles": wcf_l / BOTTLE_L,
    }


def yearly_equivalents(energy_kwh: float, gwp_kg: float, wcf_l: float) -> dict:
    return {
        "nuclear_plants": energy_kwh / YEARLY_NUCLEAR_PLANT_KWH,
        "wind_turbines": energy_kwh / YEARLY_WIND_TURBINE_KWH,
        "ireland_electricity_share": energy_kwh / YEARLY_IRELAND_KWH,
        "paris_nyc_flights": gwp_kg / PARIS_NYC_FLIGHT_KGCO2EQ,
        "olympic_pools": wcf_l / OLYMPIC_POOL_L,
    }
