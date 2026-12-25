#!/usr/bin/env python3
"""Open-Meteo readings for widgets and the Waybar JSON stream."""
import html
from http.client import HTTPException
import json
import math
from pathlib import Path
import sys
import time
from urllib.parse import urlencode
from urllib.request import urlopen

ERRORS = (OSError, HTTPException, ValueError, KeyError, TypeError)


def retry_delay(previous):
    # The panel and widgets can start before DNS or Wi-Fi is ready.
    return min(60, max(5, previous * 2))


def weather(details=False):
    location = json.loads(Path(__file__).with_name("weather.json").read_text())
    latitude, longitude = float(location["latitude"]), float(location["longitude"])
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("Invalid coordinates")
    params = urlencode({
        "latitude": latitude, "longitude": longitude,
        "current": "temperature_2m,apparent_temperature,wind_speed_10m,relative_humidity_2m,surface_pressure,cloud_cover,weather_code,is_day",
        "hourly": "temperature_2m,weather_code,is_day,precipitation_probability,wind_speed_10m,relative_humidity_2m",
        "daily": "temperature_2m_max,temperature_2m_min,apparent_temperature_max,apparent_temperature_min,weather_code,sunrise,sunset,precipitation_probability_max,wind_speed_10m_max,uv_index_max",
        "forecast_days": 7,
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
        hourly = data.get("hourly", {})

        def daily_value(key, idx=0):
            values = daily.get(key) or []
            value = values[idx] if idx < len(values) else None
            return value if isinstance(value, (int, float)) and math.isfinite(value) else None

        def daily_str(key, idx=0):
            values = daily.get(key) or []
            return str(values[idx]) if idx < len(values) and values[idx] is not None else None

        # Group all hourly samples by YYYY-MM-DD for 7-day orbital day browsing
        by_day = {}
        forecast = []
        h_times = hourly.get("time") or []
        h_temps = hourly.get("temperature_2m") or []
        h_codes = hourly.get("weather_code") or []
        h_days = hourly.get("is_day") or []
        h_rains = hourly.get("precipitation_probability") or []
        h_winds = hourly.get("wind_speed_10m") or []
        h_hums = hourly.get("relative_humidity_2m") or []

        for i, stamp in enumerate(h_times):
            try:
                temp = float(h_temps[i])
                if not math.isfinite(temp):
                    continue
                code_i = h_codes[i]
                day_i = h_days[i] == 1 if i < len(h_days) else True
                rain_i = h_rains[i] if i < len(h_rains) else None
                if not isinstance(rain_i, (int, float)) or not 0 <= rain_i <= 100:
                    rain_i = None
                wind_i = h_winds[i] if i < len(h_winds) else None
                if not isinstance(wind_i, (int, float)) or not math.isfinite(wind_i):
                    wind_i = None
                hum_i = h_hums[i] if i < len(h_hums) else None
                if not isinstance(hum_i, (int, float)) or not 0 <= hum_i <= 100:
                    hum_i = None
                entry = {
                    "time": str(stamp), "temperature": temp, "rain": rain_i,
                    "code": code_i, "day": day_i, "wind": wind_i, "humidity": hum_i,
                }
            except (KeyError, IndexError, TypeError, ValueError):
                continue
            day_key = str(stamp)[:10]
            by_day.setdefault(day_key, []).append(entry)
            if stamp > current["time"] and len(forecast) < 6:
                forecast.append({
                    "time": entry["time"], "temperature": entry["temperature"],
                    "rain": entry["rain"], "code": entry["code"], "day": entry["day"],
                })

        daily_rows = []
        times = daily.get("time") or []
        for idx, day_stamp in enumerate(times[:7]):
            dkey = str(day_stamp)
            hi = daily_value("temperature_2m_max", idx)
            lo = daily_value("temperature_2m_min", idx)
            if hi is None and lo is None:
                continue
            day_hours = by_day.get(dkey, [])
            # Dominant weather code across daytime (or all) hours of that day
            daytime_codes = [h["code"] for h in day_hours if h.get("day")] or [h["code"] for h in day_hours]
            codes_arr = daily.get("weather_code") or []
            fallback_code = codes_arr[idx] if idx < len(codes_arr) else None
            if daytime_codes:
                dominant_code = max(set(daytime_codes), key=daytime_codes.count)
            else:
                dominant_code = fallback_code
            hums = [h["humidity"] for h in day_hours if h.get("humidity") is not None]
            rain_v = daily_value("precipitation_probability_max", idx)
            daily_rows.append({
                "date": dkey,
                "high": hi,
                "low": lo,
                "apparent_high": daily_value("apparent_temperature_max", idx),
                "apparent_low": daily_value("apparent_temperature_min", idx),
                "code": fallback_code,
                "dominant_code": dominant_code,
                "rain": rain_v if (rain_v is not None and 0 <= rain_v <= 100) else None,
                "wind_max": daily_value("wind_speed_10m_max", idx),
                "uv_max": daily_value("uv_index_max", idx),
                "sunrise": daily_str("sunrise", idx),
                "sunset": daily_str("sunset", idx),
                "humidity_avg": (sum(hums) / len(hums)) if hums else None,
                "slots": day_hours,
            })

        humidity = current.get('relative_humidity_2m')
        if not isinstance(humidity, (int, float)) or not 0 <= humidity <= 100: humidity = None
        pressure = current.get('surface_pressure')
        if not isinstance(pressure, (int, float)) or not math.isfinite(pressure): pressure = None
        clouds = current.get('cloud_cover')
        if not isinstance(clouds, (int, float)) or not 0 <= clouds <= 100: clouds = None
        return {"apparent": apparent, "wind": wind, "humidity": humidity, "hourly": forecast,
                "temperature": temperature, "city": str(location["city"]),
                "code": current.get("weather_code"), "day": current.get("is_day", 1) == 1,
                "high": daily_value("temperature_2m_max"),
                "low": daily_value("temperature_2m_min"),
                "pressure": pressure, "cloud_cover": clouds,
                "sunrise": daily_str("sunrise"), "sunset": daily_str("sunset"),
                "time": str(current.get("time") or ""),
                "daily": daily_rows}
    return panel(temperature,current.get('weather_code'),current.get('is_day',1)==1,tooltip)


def panel(temperature,code,day,tooltip):
    import palettes
    _,_,_,accent,foreground,_=palettes.PALETTES[palettes.selected()]
    if code == 0: glyph,shade,kind=('󰖙','#e9c779','clear') if day else ('󰖔','#b8b5e3','night')
    elif code in (1,2):glyph,shade,kind='󰖕','#cfbf94','partly'
    elif code == 3:glyph,shade,kind='󰖐','#b9c9d2','cloudy'
    elif code in (45,48):glyph,shade,kind='󰖑','#a7b9ba','fog'
    elif code in (71,73,75,77,85,86):glyph,shade,kind='󰼶','#b9dbe7','snow'
    elif code in (95,96,99):glyph,shade,kind='󰖓','#c0ade0','storm'
    elif code in (51,53,55,56,57,61,63,65,66,67,80,81,82):glyph,shade,kind='󰖗','#91bce1','rain'
    else:glyph,shade,kind='󰖐',accent,'unknown'
    def blend(a,b,t):
        return '#'+''.join(f'{round(int(a[i:i+2],16)*(1-t)+int(b[i:i+2],16)*t):02x}' for i in (1,3,5))
    value=f'{temperature:+.0f}°'
    # Pango character colors approximate the subtle text gradient in Serpantinum's bar.
    label=''.join(f'<span foreground="{blend(foreground,accent,i/max(1,len(value)-1))}">{char}</span>' for i,char in enumerate(value))
    return {'text':f'<span font_desc="Symbols Nerd Font Mono 16" foreground="{blend(shade,accent,.4)}">{glyph}</span>  <b>{label}</b>',
            'alt':value,'class':kind,'tooltip':html.escape(tooltip+'\nClick for forecast')}


def run_panel(watch=False):
    retry = 0
    while True:
        try:
            result = weather()
            retry = 0
        except ERRORS:
            result = {"text": "—°", "alt": "—°", "class": "offline", "tooltip": "Weather unavailable. Check your connection and waybar/weather.json"}
            retry = retry_delay(retry)
        print(json.dumps(result, ensure_ascii=False), flush=True)
        if not watch:
            return
        time.sleep(retry or 1800)


if __name__ == "__main__":
    run_panel(watch="--watch" in sys.argv)
