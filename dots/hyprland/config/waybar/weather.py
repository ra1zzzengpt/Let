#!/usr/bin/env python3
"""One bounded request per Waybar interval; output Waybar JSON even offline."""
import html
import json
import math
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen


def weather(details=False):
    location = json.loads(Path(__file__).with_name("weather.json").read_text())
    latitude, longitude = float(location["latitude"]), float(location["longitude"])
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("Invalid coordinates")
    params = urlencode({
        "latitude": latitude, "longitude": longitude,
        "current": "temperature_2m,apparent_temperature,wind_speed_10m,relative_humidity_2m,weather_code,is_day",
        "hourly": "temperature_2m,weather_code,is_day,precipitation_probability",
        "daily": "temperature_2m_max,temperature_2m_min", "forecast_days": 2,
        "wind_speed_unit": "ms", "timezone": "auto",
    })
    with urlopen("https://api.open-meteo.com/v1/forecast?" + params, timeout=10) as response:
        data = json.load(response)
    current = data["current"]
    temperature = float(current["temperature_2m"])
    apparent = float(current["apparent_temperature"])
    wind = float(current["wind_speed_10m"])
    if not all(math.isfinite(value) for value in (temperature, apparent, wind)):
        raise ValueError("Invalid weather data")
    tooltip = (f'{location["city"]}: {temperature:+.1f} °C\n'
               f'Feels like: {apparent:+.1f} °C · Wind: {wind:.1f} m/s\n'
               f'{current["time"]} ({data["timezone"]})\nOpen-Meteo')
    if details:
        daily = data.get("daily", {})
        def daily_value(key):
            values = daily.get(key) or []
            value = values[0] if values else None
            return value if isinstance(value, (int, float)) and math.isfinite(value) else None
        hourly = data.get('hourly', {})
        forecast = []
        for i, stamp in enumerate(hourly.get('time', [])):
            if stamp <= current['time']:
                continue
            try:
                temp = float(hourly['temperature_2m'][i])
                if not math.isfinite(temp): continue
                forecast.append({'time': stamp, 'temperature': temp,
                                 'code': hourly['weather_code'][i], 'day': hourly['is_day'][i] == 1})
            except (KeyError, IndexError, TypeError, ValueError):
                continue
            if len(forecast) == 5: break
        humidity = current.get('relative_humidity_2m')
        if not isinstance(humidity, (int, float)) or not 0 <= humidity <= 100: humidity = None
        return {"apparent": apparent, "wind": wind, "humidity": humidity, "hourly": forecast,
                "temperature": temperature, "city": str(location["city"]),
                "code": current.get("weather_code"), "day": current.get("is_day", 1) == 1,
                "high": daily_value("temperature_2m_max"),
                "low": daily_value("temperature_2m_min")}
    code = current.get('weather_code')
    glyph = ('󰖙' if current.get('is_day', 1) else '󰖔') if code == 0 else '󰖐' if code in (1, 2, 3) else '󰖑' if code in (45, 48) else '󰼶' if code in (71, 73, 75, 77, 85, 86) else '󰖓' if code in (95, 96, 99) else '󰖗' if code is not None else '󰖐'
    return {"text": f"{glyph}  {temperature:+.0f}°C", "tooltip": html.escape(tooltip)}


if __name__ == "__main__":
    try:
        result = weather()
    except (OSError, ValueError, KeyError, TypeError):
        result = {"text": "--°C", "tooltip": "Weather unavailable. Check your connection and waybar/weather.json"}
    print(json.dumps(result, ensure_ascii=False))
