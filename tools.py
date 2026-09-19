import json
import os
import platform
import re
import subprocess
import sys
import time

import requests

from variables import WORKDIR, SEARCH_URL
from functions import resolve_path

LAST_SEARCH_LINKS = []


def _extract_links_from_value(value):
    text = json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else value
    links = []
    seen = set()

    for match in re.finditer(r"https?://[^\s<>\]\)\"']+", text or ""):
        url = match.group(0).rstrip(".,;:!?)]}")
        if url and url not in seen:
            seen.add(url)
            links.append(url)

    return links


def get_last_search_links():
    return list(LAST_SEARCH_LINKS)


def cmd_run(code):
    try:
        r = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            timeout=60,
            cwd=WORKDIR,
        )
        p = [f"[exit code: {r.returncode}]"]
        if r.stdout.strip():
            p.append(f"[stdout]\n{r.stdout.rstrip()}")
        if r.stderr.strip():
            p.append(f"[stderr]\n{r.stderr.rstrip()}")
        if not r.stdout.strip() and not r.stderr.strip():
            p.append("[sem saída]")
        return "\n\n".join(p)
    except subprocess.TimeoutExpired:
        return "[timeout: 60s]"
    except Exception as e:
        return f"[erro: {type(e).__name__}: {e}]"


def cmd_ps(command):
    try:
        if platform.system() == "Windows":
            r = subprocess.run(
                ["powershell", "-NoProfile", "-Command", command],
                capture_output=True,
                text=True,
                timeout=60,
                cwd=WORKDIR,
            )
        else:
            r = subprocess.run(
                ["bash", "-c", command],
                capture_output=True,
                text=True,
                timeout=60,
                cwd=WORKDIR,
            )
    except subprocess.TimeoutExpired:
        return "[timeout: 60s]"
    except FileNotFoundError:
        return "[powershell/bash não encontrado]"
    except Exception as e:
        return f"[erro: {type(e).__name__}: {e}]"

    parts = [f"[exit code: {r.returncode}]"]
    if r.stdout.strip():
        parts.append(f"[stdout]\n{r.stdout.rstrip()}")
    if r.stderr.strip():
        parts.append(f"[stderr]\n{r.stderr.rstrip()}")
    if not r.stdout.strip() and not r.stderr.strip():
        parts.append("[sem saída]")
    return "\n\n".join(parts)


def _fix_query(query):
    for year in ["2023", "2024", "2025"]:
        query = query.replace(year, "2026")
    return query


def cmd_search(query, original_question=None):
    global LAST_SEARCH_LINKS
    LAST_SEARCH_LINKS = []

    try:
        r = requests.get(SEARCH_URL, params={"q": query}, timeout=30)
        if r.status_code != 200:
            return f"[erro na pesquisa] HTTP {r.status_code}"
        data = r.json()
        LAST_SEARCH_LINKS = _extract_links_from_value(data)
        response = data.get("response", "")
    except requests.exceptions.Timeout:
        return "[erro na pesquisa] timeout"
    except Exception as e:
        return f"[erro na pesquisa] {type(e).__name__}: {e}"

    return response


TIMEZONES = {
    "brasil": "America/Sao_Paulo",
    "sao paulo": "America/Sao_Paulo",
    "rio": "America/Sao_Paulo",
    "rio de janeiro": "America/Sao_Paulo",
    "brasilia": "America/Sao_Paulo",
    "manaus": "America/Manaus",
    "bahia": "America/Bahia",
    "fortaleza": "America/Fortaleza",
    "recife": "America/Recife",
    "porto alegre": "America/Sao_Paulo",
    "curitiba": "America/Sao_Paulo",
    "belem": "America/Belem",
    "cuiaba": "America/Cuiaba",
    "campo grande": "America/Campo_Grande",
    "eua": "America/New_York",
    "estados unidos": "America/New_York",
    "nova york": "America/New_York",
    "new york": "America/New_York",
    "los angeles": "America/Los_Angeles",
    "california": "America/Los_Angeles",
    "chicago": "America/Chicago",
    "miami": "America/New_York",
    "canada": "America/Toronto",
    "toronto": "America/Toronto",
    "mexico": "America/Mexico_City",
    "argentina": "America/Argentina/Buenos_Aires",
    "buenos aires": "America/Argentina/Buenos_Aires",
    "chile": "America/Santiago",
    "santiago": "America/Santiago",
    "peru": "America/Lima",
    "lima": "America/Lima",
    "colombia": "America/Bogota",
    "bogota": "America/Bogota",
    "venezuela": "America/Caracas",
    "caracas": "America/Caracas",
    "uruguai": "America/Montevideo",
    "montevideu": "America/Montevideo",
    "paraguai": "America/Asuncion",
    "asuncion": "America/Asuncion",
    "bolivia": "America/La_Paz",
    "equador": "America/Guayaquil",
    "portugal": "Europe/Lisbon",
    "lisboa": "Europe/Lisbon",
    "espanha": "Europe/Madrid",
    "madrid": "Europe/Madrid",
    "barcelona": "Europe/Madrid",
    "frança": "Europe/Paris",
    "franca": "Europe/Paris",
    "paris": "Europe/Paris",
    "alemanha": "Europe/Berlin",
    "berlim": "Europe/Berlin",
    "italia": "Europe/Rome",
    "itália": "Europe/Rome",
    "roma": "Europe/Rome",
    "milão": "Europe/Rome",
    "reino unido": "Europe/London",
    "inglaterra": "Europe/London",
    "londres": "Europe/London",
    "london": "Europe/London",
    "irlanda": "Europe/Dublin",
    "holanda": "Europe/Amsterdam",
    "paises baixos": "Europe/Amsterdam",
    "amsterda": "Europe/Amsterdam",
    "belgica": "Europe/Brussels",
    "suica": "Europe/Zurich",
    "suécia": "Europe/Stockholm",
    "noruega": "Europe/Oslo",
    "finlandia": "Europe/Helsinki",
    "dinamarca": "Europe/Copenhagen",
    "polonia": "Europe/Warsaw",
    "grecia": "Europe/Athens",
    "turquia": "Europe/Istanbul",
    "russia": "Europe/Moscow",
    "moscou": "Europe/Moscow",
    "ucrania": "Europe/Kiev",
    "austria": "Europe/Vienna",
    "china": "Asia/Shanghai",
    "xangai": "Asia/Shanghai",
    "pequim": "Asia/Shanghai",
    "beijing": "Asia/Shanghai",
    "japao": "Asia/Tokyo",
    "japão": "Asia/Tokyo",
    "toquio": "Asia/Tokyo",
    "tóquio": "Asia/Tokyo",
    "tokyo": "Asia/Tokyo",
    "coreia": "Asia/Seoul",
    "coreia do sul": "Asia/Seoul",
    "seul": "Asia/Seoul",
    "coreia do norte": "Asia/Pyongyang",
    "india": "Asia/Kolkata",
    "índia": "Asia/Kolkata",
    "mumbai": "Asia/Kolkata",
    "nova deli": "Asia/Kolkata",
    "tailandia": "Asia/Bangkok",
    "bangkok": "Asia/Bangkok",
    "vietna": "Asia/Ho_Chi_Minh",
    "singapura": "Asia/Singapore",
    "indonesia": "Asia/Jakarta",
    "filipinas": "Asia/Manila",
    "malasia": "Asia/Kuala_Lumpur",
    "emirados arabes": "Asia/Dubai",
    "dubai": "Asia/Dubai",
    "arabia saudita": "Asia/Riyadh",
    "israel": "Asia/Jerusalem",
    "ira": "Asia/Tehran",
    "iraque": "Asia/Baghdad",
    "paquistao": "Asia/Karachi",
    "bangladesh": "Asia/Dhaka",
    "australia": "Australia/Sydney",
    "austrália": "Australia/Sydney",
    "sydney": "Australia/Sydney",
    "melbourne": "Australia/Melbourne",
    "perth": "Australia/Perth",
    "nova zelandia": "Pacific/Auckland",
    "auckland": "Pacific/Auckland",
    "africa do sul": "Africa/Johannesburg",
    "áfrica do sul": "Africa/Johannesburg",
    "joanesburgo": "Africa/Johannesburg",
    "egito": "Africa/Cairo",
    "cairo": "Africa/Cairo",
    "nigeria": "Africa/Lagos",
    "marrocos": "Africa/Casablanca",
    "kenia": "Africa/Nairobi",
}


def cmd_view_time(country):
    from datetime import datetime

    key = country.strip().lower()
    tz = TIMEZONES.get(key)

    if not tz:
        for k, v in TIMEZONES.items():
            if k in key or key in k:
                tz = v
                break

    if not tz:
        return (
            f"[país não reconhecido: {country}]\n"
            f"[tente: brasil, eua, portugal, japao, china, etc]"
        )

    try:
        from zoneinfo import ZoneInfo

        now = datetime.now(ZoneInfo(tz))
    except Exception as e:
        return f"[erro ao obter horário: {type(e).__name__}: {e}]"

    hour = now.strftime("%H:%M")
    seconds = now.strftime("%H:%M:%S")
    date = now.strftime("%d/%m/%Y")
    weekday = {
        0: "segunda-feira",
        1: "terça-feira",
        2: "quarta-feira",
        3: "quinta-feira",
        4: "sexta-feira",
        5: "sábado",
        6: "domingo",
    }[now.weekday()]

    return (
        f"[país: {country}]\n"
        f"[fuso: {tz}]\n"
        f"[horário: {hour}]\n"
        f"[horário com segundos: {seconds}]\n"
        f"[data: {date}]\n"
        f"[dia da semana: {weekday}]"
    )


APP_EXTENSIONS = (".lnk", ".exe")

SKIP_FOLDERS = {
    "windows",
    "system32",
    "syswow64",
    "winsxs",
    "servicing",
    "systemapps",
    "driverstore",
    "catroot",
    "catroot2",
    "boot",
    "recovery",
    "assembly",
}

APPS_DIR = os.path.join(WORKDIR, "Apps")
APPS_TXT = os.path.join(APPS_DIR, "Apps.txt")


def _app_folders():
    from pathlib import Path

    home = Path.home()
    appdata = Path(os.environ.get("APPDATA", ""))
    programdata = Path(os.environ.get("PROGRAMDATA", ""))
    localappdata = Path(os.environ.get("LOCALAPPDATA", ""))

    return [
        home / "Desktop",
        home / "OneDrive" / "Desktop",
        appdata / "Microsoft" / "Windows" / "Start Menu",
        programdata / "Microsoft" / "Windows" / "Start Menu",
        localappdata / "Programs",
        appdata
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs"
        / "apps do Chrome",
        appdata / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Chrome Apps",
    ]


def cmd_scan_apps():
    from pathlib import Path

    folders = _app_folders()

    def skip(path):
        parts = {p.lower() for p in path.parts}
        return bool(parts & SKIP_FOLDERS)

    found = []
    seen = set()

    for folder in folders:
        if not folder.exists():
            continue
        try:
            for root, dirs, files in os.walk(folder):
                dirs[:] = [d for d in dirs if d.lower() not in SKIP_FOLDERS]
                for file in files:
                    if not file.lower().endswith(APP_EXTENSIONS):
                        continue
                    path = Path(root) / file
                    if skip(path):
                        continue
                    key = str(path).lower()
                    if key not in seen:
                        seen.add(key)
                        found.append(path)
        except (PermissionError, OSError):
            continue

    return found


def apps_to_txt(apps):
    lines = [f"# Apps do Usuário: ({len(apps)} encontrados)"]
    lines.append(f"# Gerado em: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("")
    for i, app in enumerate(apps, 1):
        kind = "ATALHO" if app.suffix.lower() == ".lnk" else "EXE"
        lines.append(f"{i:03} | [{kind}] | {app.name} | {app}")
    return "\n".join(lines)


def save_apps_txt(apps):
    try:
        os.makedirs(APPS_DIR, exist_ok=True)
        with open(APPS_TXT, "w", encoding="utf-8") as f:
            f.write(apps_to_txt(apps))
        return True
    except Exception:
        return False


def load_apps_txt():
    if not os.path.isfile(APPS_TXT):
        return None

    try:
        with open(APPS_TXT, "r", encoding="utf-8") as f:
            content = f.read()

        apps = []
        for line in content.split("\n"):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(" | ")
            if len(parts) < 4:
                continue
            path = parts[-1].strip()
            if path:
                apps.append(path)

        if not apps:
            return None
        return apps
    except Exception:
        return None


def apps_to_prompt(apps):
    from pathlib import Path

    lines = [f"Apps do Usuário: ({len(apps)} encontrados)"]
    for i, app in enumerate(apps, 1):
        if isinstance(app, str):
            name = Path(app).name
            suffix = Path(app).suffix
        else:
            name = app.name
            suffix = app.suffix
        kind = "ATALHO" if suffix.lower() == ".lnk" else "EXE"
        lines.append(f"{i:03} | [{kind}] | {name} | {app}")
    return "\n".join(lines)
