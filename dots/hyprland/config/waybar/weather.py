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
                probabilities = hourly.get('precipitation_probability') or []
                rain = probabilities[i] if i < len(probabilities) else None
                if not isinstance(rain, (int, float)) or not 0 <= rain <= 100:
                    rain = None
                forecast.append({'time': stamp, 'temperature': temp, 'rain': rain,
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
            'class':kind,'tooltip':html.escape(tooltip+'\nClick for forecast')}


def run_panel(watch=False):
    retry = 0
    while True:
        try:
            result = weather()
            retry = 0
        except ERRORS:
            result = {"text": "—°", "class": "offline", "tooltip": "Weather unavailable. Check your connection and waybar/weather.json"}
            retry = retry_delay(retry)
        print(json.dumps(result, ensure_ascii=False), flush=True)
        if not watch:
            return
        time.sleep(retry or 1800)


if __name__ == "__main__":
    run_panel(watch="--watch" in sys.argv)
