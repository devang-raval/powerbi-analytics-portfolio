"""Paths and business rules for the Olist e-commerce operations project."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
CHARTS = ROOT / "images" / "analysis"

RAW_FILES = {
    "orders": "olist_orders_dataset.csv",
    "items": "olist_order_items_dataset.csv",
    "payments": "olist_order_payments_dataset.csv",
    "reviews": "olist_order_reviews_dataset.csv",
    "products": "olist_products_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "geolocation": "olist_geolocation_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
}

# 2016 has 329 orders and a missing November. From 22 Aug 2018 daily orders fall
# from ~250 to single digits: the extract was taken before late orders were loaded.
# Analysis and forecasting use the complete stretch in between.
WINDOW_START, WINDOW_END = "2017-01-01", "2018-08-19"

# Orders still "shipped"/"processing" when the data was extracted. Almost all are
# past their promised date, so they count as failures, not as missing data.
DATA_EXTRACT_DATE = "2018-09-01"

# Rough Brazil bounding box for cleaning geolocation points
BRAZIL_BOX = {"lat": (-34.0, 5.5), "lng": (-74.0, -34.0)}

REGION = {  # IBGE macro-regions
    "AC": "North", "AM": "North", "AP": "North", "PA": "North", "RO": "North", "RR": "North", "TO": "North",
    "AL": "Northeast", "BA": "Northeast", "CE": "Northeast", "MA": "Northeast", "PB": "Northeast",
    "PE": "Northeast", "PI": "Northeast", "RN": "Northeast", "SE": "Northeast",
    "DF": "Center-West", "GO": "Center-West", "MS": "Center-West", "MT": "Center-West",
    "ES": "Southeast", "MG": "Southeast", "RJ": "Southeast", "SP": "Southeast",
    "PR": "South", "RS": "South", "SC": "South",
}
STATE_NAME = {
    "AC": "Acre", "AL": "Alagoas", "AP": "Amapá", "AM": "Amazonas", "BA": "Bahia", "CE": "Ceará",
    "DF": "Distrito Federal", "ES": "Espírito Santo", "GO": "Goiás", "MA": "Maranhão", "MT": "Mato Grosso",
    "MS": "Mato Grosso do Sul", "MG": "Minas Gerais", "PA": "Pará", "PB": "Paraíba", "PR": "Paraná",
    "PE": "Pernambuco", "PI": "Piauí", "RJ": "Rio de Janeiro", "RN": "Rio Grande do Norte",
    "RS": "Rio Grande do Sul", "RO": "Rondônia", "RR": "Roraima", "SC": "Santa Catarina", "SP": "São Paulo",
    "SE": "Sergipe", "TO": "Tocantins",
}

# Two categories are missing from Olist's own translation file
EXTRA_TRANSLATIONS = {
    "pc_gamer": "pc_gamer",
    "portateis_cozinha_e_preparadores_de_alimentos": "kitchen_portables_and_food_preparers",
}

# Forecast settings (weekly orders)
TOP_CATEGORIES = 8
BACKTEST_WEEKS = 8
FORECAST_WEEKS = 12

# Late-risk model: train on orders bought before this date, test on later ones
RISK_SPLIT_DATE = "2018-04-01"
RISK_TIERS = [(0.10, "High"), (0.30, "Medium")]   # top 10% High, next 20% Medium, rest Low
