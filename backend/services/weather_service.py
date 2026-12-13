"""
CropPulse – Automatic Location-Based Live Weather Service
Uses Open-Meteo (free, keyless) Geocoding & Forecast APIs to retrieve live
temperature, relative humidity, rainfall, and calendar month for a GPS
coordinate pair or place name (district/city/village).
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
import httpx
from loguru import logger

OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
BIGDATACLOUD_REVERSE_URL = "https://api.bigdatacloud.net/data/reverse-geocode-client"
IPWHOIS_URL = "https://ipwho.is/"
IPAPI_URL = "https://ipapi.co/"

WMO_WEATHER_LABELS: Dict[int, str] = {
    0: "Clear Sky",
    1: "Mainly Clear",
    2: "Partly Cloudy",
    3: "Overcast",
    45: "Foggy",
    48: "Depositing Rime Fog",
    51: "Light Drizzle",
    53: "Moderate Drizzle",
    55: "Dense Drizzle",
    56: "Freezing Drizzle",
    57: "Heavy Freezing Drizzle",
    61: "Light Rain",
    63: "Moderate Rain",
    65: "Heavy Rain",
    66: "Light Freezing Rain",
    67: "Heavy Freezing Rain",
    71: "Light Snow",
    73: "Moderate Snow",
    75: "Heavy Snow",
    77: "Snow Grains",
    80: "Light Rain Showers",
    81: "Moderate Rain Showers",
    82: "Heavy Rain Showers",
    85: "Light Snow Showers",
    86: "Heavy Snow Showers",
    95: "Thunderstorm",
    96: "Thunderstorm with Hail",
    99: "Severe Thunderstorm with Hail",
}


class WeatherLookupError(Exception):
    """Domain error raised when live weather or location lookup fails."""

    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def describe_weather_code(code: Optional[int]) -> str:
    if code is None:
        return "Live Weather"
    return WMO_WEATHER_LABELS.get(int(code), "Changing Weather")


def _build_place_label(parts: List[Optional[str]]) -> str:
    seen = set()
    cleaned: List[str] = []
    for part in parts:
        text = (part or "").strip()
        if text and text.lower() not in seen:
            seen.add(text.lower())
            cleaned.append(text)
    return ", ".join(cleaned)


async def _reverse_geocode_best_effort(
    client: httpx.AsyncClient, lat: float, lon: float
) -> Optional[str]:
    """Best-effort reverse geocoding for friendly district/city display from GPS."""
    try:
        resp = await client.get(
            BIGDATACLOUD_REVERSE_URL,
            params={"latitude": lat, "longitude": lon, "localityLanguage": "en"},
            timeout=2.5,
        )
        if resp.status_code != 200:
            return None
        data = resp.json() or {}
        label = _build_place_label(
            [
                data.get("city") or data.get("locality"),
                data.get("principalSubdivision"),
                data.get("countryName"),
            ]
        )
        return label or None
    except Exception:
        return None


def _is_public_ip(ip: Optional[str]) -> bool:
    if not ip:
        return False
    val = ip.strip()
    if not val or val in {"127.0.0.1", "::1", "localhost", "testclient"}:
        return False
    if val.startswith(("10.", "192.168.", "172.16.", "172.17.", "172.18.", "172.19.", "172.2", "172.3")):
        return False
    return True


async def _geolocate_by_ip(
    client: httpx.AsyncClient,
    client_ip: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Resolve approximate city and coordinates from client public IP when GPS/profile are absent."""
    ip_suffix = client_ip.strip() if _is_public_ip(client_ip) else ""

    try:
        resp = await client.get(f"{IPWHOIS_URL}{ip_suffix}", timeout=4.0)
        if resp.status_code == 200:
            data = resp.json() or {}
            if data.get("success", True) and data.get("latitude") is not None and data.get("longitude") is not None:
                label = _build_place_label(
                    [data.get("city"), data.get("region"), data.get("country")]
                )
                return {
                    "latitude": float(data["latitude"]),
                    "longitude": float(data["longitude"]),
                    "location_name": label or "Detected Region",
                }
    except Exception:
        pass

    try:
        fallback_url = f"{IPAPI_URL}{ip_suffix}/json/" if ip_suffix else f"{IPAPI_URL}json/"
        resp = await client.get(fallback_url, timeout=4.0)
        if resp.status_code == 200:
            data = resp.json() or {}
            if data.get("latitude") is not None and data.get("longitude") is not None:
                label = _build_place_label(
                    [data.get("city"), data.get("region"), data.get("country_name")]
                )
                return {
                    "latitude": float(data["latitude"]),
                    "longitude": float(data["longitude"]),
                    "location_name": label or "Detected Region",
                }
    except Exception:
        pass

    return None


async def _geocode_location(client: httpx.AsyncClient, query: str) -> Dict[str, Any]:
    raw_query = (query or "").strip()
    if not raw_query:
        raise WeatherLookupError(400, "Please enter a village, town, or district name.")

    tokens = [t.strip() for t in raw_query.split(",") if t.strip()]
    candidates: List[str] = [raw_query]
    if len(tokens) > 1:
        candidates.extend(tokens)

    region_hints = {t.lower() for t in tokens[1:]} if len(tokens) > 1 else set()

    for candidate in candidates:
        resp = await client.get(
            OPEN_METEO_GEOCODING_URL,
            params={"name": candidate, "count": 5, "language": "en", "format": "json"},
        )
        resp.raise_for_status()
        payload = resp.json() or {}
        results = payload.get("results") or []
        if not results:
            continue

        chosen = results[0]
        if region_hints:
            for item in results:
                admin = str(item.get("admin1") or "").lower()
                country = str(item.get("country") or "").lower()
                if any(hint in admin or hint in country for hint in region_hints):
                    chosen = item
                    break

        display_name = _build_place_label(
            [chosen.get("name"), chosen.get("admin1"), chosen.get("country")]
        )
        return {
            "latitude": float(chosen["latitude"]),
            "longitude": float(chosen["longitude"]),
            "location_name": display_name or candidate,
        }

    raise WeatherLookupError(
        404,
        f"Could not find location '{raw_query}'. Try entering a nearby city, district, or village name.",
    )


async def _fetch_open_meteo_forecast(
    client: httpx.AsyncClient,
    lat: float,
    lon: float,
) -> Dict[str, Any]:
    resp = await client.get(
        OPEN_METEO_FORECAST_URL,
        params={
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,relative_humidity_2m,precipitation,rain,weather_code",
            "daily": "precipitation_sum",
            "timezone": "auto",
            "forecast_days": 1,
        },
    )
    resp.raise_for_status()
    data = resp.json() or {}
    current = data.get("current") or {}
    if "temperature_2m" not in current or "relative_humidity_2m" not in current:
        raise WeatherLookupError(
            502,
            "Weather provider returned incomplete readings for this location.",
        )

    temp = max(-20.0, min(60.0, round(float(current["temperature_2m"]), 1)))
    humidity = max(0.0, min(100.0, round(float(current["relative_humidity_2m"]), 1)))

    daily = data.get("daily") or {}
    daily_precip_list = daily.get("precipitation_sum") or []
    daily_precip = float(daily_precip_list[0]) if daily_precip_list and daily_precip_list[0] is not None else 0.0
    current_precip = float(current.get("precipitation") or current.get("rain") or 0.0)
    rainfall = max(0.0, min(500.0, round(max(daily_precip, current_precip), 1)))

    observed_at = str(current.get("time") or "")
    month = datetime.now().month
    if observed_at:
        try:
            month = datetime.fromisoformat(observed_at).month
        except ValueError:
            pass

    weather_code = int(current.get("weather_code") or 0)
    return {
        "latitude": round(float(data.get("latitude", lat)), 4),
        "longitude": round(float(data.get("longitude", lon)), 4),
        "temperature": temp,
        "humidity": humidity,
        "rainfall": rainfall,
        "month": month,
        "weather_code": weather_code,
        "weather_label": describe_weather_code(weather_code),
        "observed_at": observed_at or datetime.now().isoformat(timespec="minutes"),
        "timezone": str(data.get("timezone") or ""),
        "source": "Open-Meteo",
    }


async def get_live_weather(
    *,
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    location: Optional[str] = None,
    default_location: Optional[str] = None,
    auto_detect: bool = False,
    client_ip: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Resolve live weather either from explicit GPS coordinates (lat, lon),
    from a place name (location or user profile default_location), or via
    automatic client IP geolocation when auto_detect=True.
    """
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            if lat is not None and lon is not None:
                forecast = await _fetch_open_meteo_forecast(client, lat, lon)
                label = (location or "").strip()
                if not label:
                    label = await _reverse_geocode_best_effort(client, lat, lon) or ""
                if not label:
                    label = (default_location or "").strip()
                if not label:
                    tz = forecast.get("timezone") or f"{lat:.2f}, {lon:.2f}"
                    label = f"Current GPS Location ({tz})"
                forecast["location_name"] = label
                return forecast

            target_query = (location or "").strip() or (default_location or "").strip()
            if not target_query and auto_detect:
                ip_geo = await _geolocate_by_ip(client, client_ip)
                if ip_geo is not None:
                    forecast = await _fetch_open_meteo_forecast(
                        client, ip_geo["latitude"], ip_geo["longitude"]
                    )
                    forecast["location_name"] = ip_geo["location_name"]
                    return forecast

            if not target_query:
                raise WeatherLookupError(
                    400,
                    "Please allow GPS access or enter a village, town, or district name to fetch weather.",
                )

            geo = await _geocode_location(client, target_query)
            forecast = await _fetch_open_meteo_forecast(client, geo["latitude"], geo["longitude"])
            forecast["location_name"] = geo["location_name"]
            return forecast

    except WeatherLookupError:
        raise
    except httpx.TimeoutException:
        logger.warning("Live weather lookup timed out.")
        raise WeatherLookupError(
            504,
            "Weather lookup timed out. Please try again or adjust the sliders manually.",
        )
    except httpx.HTTPError as exc:
        logger.warning(f"Live weather HTTP failure: {exc}")
        raise WeatherLookupError(
            502,
            "Could not reach the live weather service right now. You can still use the sliders below.",
        )
