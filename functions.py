import json
import os
import re
import time
from datetime import datetime

from variables import (
    DB_FILE,
    USER_FILE,
    WORKDIR,
    ORANGE,
    RESET,
    GRAY,
    RED,
    YELLOW,
    GREEN,
    BLUE,
    MAGENTA,
    CYAN,
    BOLD,
    MONTHS_PT,
    CTX_PAIRS,
)


def say_ai(text):
    print(f"{CYAN}{text}{RESET}")


def say_exec(name):
    pass


def say_ok(msg):
    pass


def say_fail(msg):
    pass


def say_req(n):
    pass


def say_phase(title):
    pass


def say_sources(links):
    pass


def resolve_path(p):
    p = p.replace("\\", "/")
    if os.path.isabs(p):
        return os.path.normpath(p)
    return os.path.normpath(os.path.join(WORKDIR, p))


def animate_title(title):
    if not title:
        return
    for i in range(4):
        dots = "." * i
        print(f"\r{BOLD}{YELLOW}  ⏳ {title}{dots}   {RESET}", end="", flush=True)
        time.sleep(0.2)
    print(f"\r{BOLD}{YELLOW}  ▶  {title}{RESET}          ")


def spin_start(title):
    import threading

    stop_flag = {"stop": False}
    frames = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]

    def spin():
        i = 0
        while not stop_flag["stop"]:
            frame = frames[i % len(frames)]
            print(f"\r{BOLD}{YELLOW}  {frame}  {title}   {RESET}", end="", flush=True)
            time.sleep(0.1)
            i += 1
        print(f"\r{BOLD}{YELLOW}  ▶  {title}{RESET}          ")

    t = threading.Thread(target=spin, daemon=True)
    t.start()

    def stop():
        stop_flag["stop"] = True
        t.join(timeout=1)

    return stop


def _load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _save_json(path, data):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def load_user():
    return _load_json(USER_FILE, {})


def save_user(user):
    _save_json(USER_FILE, user)


def add_user(key, value):
    user = load_user()
    key = key.strip().lower()
    value = str(value).strip()
    if user.get(key) == value:
        return
    user[key] = value
    save_user(user)


def _format_date(dt):
    return (
        f"{dt.day} de {MONTHS_PT[dt.month - 1]} de {dt.year} "
        f"às {dt.strftime('%H:%M')}"
    )


def _format_time_ago(seconds):
    seconds = int(seconds)
    if seconds < 60:
        s = "segundo" if seconds == 1 else "segundos"
        return f"há {seconds} {s}"
    minutes = seconds // 60
    if minutes < 60:
        s = "minuto" if minutes == 1 else "minutos"
        return f"há {minutes} {s}"
    hours = minutes // 60
    if hours < 24:
        s = "hora" if hours == 1 else "horas"
        return f"há {hours} {s}"
    days = hours // 24
    s = "dia" if days == 1 else "dias"
    return f"há {days} {s}"


def _parse_dt(r):
    iso = r.get("dt_iso")
    if iso:
        try:
            return datetime.strptime(iso, "%Y-%m-%d %H:%M:%S")
        except Exception:
            pass
    return datetime.now()


def load_db():
    db = _load_json(DB_FILE, None)
    if not isinstance(db, dict):
        db = {}
    if not isinstance(db.get("recentes"), list):
        db["recentes"] = []
    if not isinstance(db.get("antigas"), list):
        db["antigas"] = []

    now = datetime.now()
    for key in ("recentes", "antigas"):
        clean = []
        for r in db[key]:
            if not isinstance(r, dict):
                continue
            if not r.get("usuario") or not r.get("ia"):
                continue
            if "dt_iso" not in r:
                r["dt_iso"] = now.strftime("%Y-%m-%d %H:%M:%S")
            if "data" not in r:
                r["data"] = _format_date(now)
            if "tempo_atras" not in r:
                r["tempo_atras"] = "há 0 segundos"
            if "id" not in r:
                r["id"] = 0
            clean.append(r)
        db[key] = clean

    return db


def save_db(db):
    _save_json(DB_FILE, db)


def _next_id():
    db = load_db()
    all_items = db.get("recentes", []) + db.get("antigas", [])
    if not all_items:
        return 1
    return max(r.get("id", 0) for r in all_items) + 1


def _refresh_db(db):
    now = datetime.now()
    for key in ("recentes", "antigas"):
        for r in db.get(key, []):
            dt = _parse_dt(r)
            delta = (now - dt).total_seconds()
            r["tempo_atras"] = _format_time_ago(delta)


def add_conversation(question, answer):
    db = load_db()
    now = datetime.now()

    entry = {
        "id": _next_id(),
        "dt_iso": now.strftime("%Y-%m-%d %H:%M:%S"),
        "data": _format_date(now),
        "tempo_atras": "há 0 segundos",
        "usuario": question.strip(),
        "ia": answer.strip()[:1000],
    }

    db["recentes"].append(entry)

    while len(db["recentes"]) > CTX_PAIRS:
        old = db["recentes"].pop(0)
        db.setdefault("antigas", []).insert(0, old)

    _refresh_db(db)
    save_db(db)


def build_context():
    db = load_db()
    recent = db.get("recentes", [])
    if not recent:
        return ""

    last = recent[-CTX_PAIRS:]

    lines = [
        "CONTEXTO (o que já foi dito nesta conversa — NÃO busque isso no Relembrar):",
        "",
    ]

    for i, r in enumerate(last, 1):
        lines.append(f"[{i}] Usuário: {r.get('usuario', '?')}")
        lines.append(f"    Você: {r.get('ia', '?')}")
        lines.append("")

    return "\n".join(lines).rstrip()


def build_db_prompt():
    db = load_db()
    _refresh_db(db)
    save_db(db)

    lines = ["── RECENTES ──"]
    if not db["recentes"]:
        lines.append("(nenhuma)")
    else:
        for r in db["recentes"]:
            lines.append(
                f"• [id {r.get('id', '?')}] {r.get('data', '?')} ({r.get('tempo_atras', '?')})"
            )
            lines.append(f"  Usuário: {r.get('usuario', '?')}")
            lines.append(f"  IA: {r.get('ia', '?')}")
            lines.append("")

    lines.append("── ANTIGAS ──")
    if not db["antigas"]:
        lines.append("(nenhuma)")
    else:
        for r in db["antigas"][:30]:
            lines.append(
                f"• [id {r.get('id', '?')}] {r.get('data', '?')} ({r.get('tempo_atras', '?')})"
            )
            lines.append(f"  Usuário: {r.get('usuario', '?')}")
            lines.append(f"  IA: {r.get('ia', '?')}")
            lines.append("")

    return "\n".join(lines)


def _extract_arg_string(text, func):
    idx = text.find(func + "(")
    if idx == -1:
        return None
    i = idx + len(func) + 1
    n = len(text)
    while i < n and text[i] in " \t\n":
        i += 1
    if i >= n:
        return None
    if i + 3 <= n and text[i : i + 3] in ("'''", '"""'):
        q = text[i : i + 3]
        i += 3
        end = text.find(q, i)
        if end == -1:
            return None
        return text[i:end]
    if text[i] not in "'\"":
        return None
    q = text[i]
    i += 1
    start = i
    while i < n:
        if text[i] == "\\" and i + 1 < n:
            i += 2
            continue
        if text[i] == q:
            j = i + 1
            while j < n and text[j] in " \t\n":
                j += 1
            if j < n and text[j] == ")":
                raw = text[start:i]
                raw = raw.replace("\\" + q, q).replace("\\\\", "\\")
                raw = raw.replace("\\n", "\n").replace("\\t", "\t")
                return raw
        i += 1
    return None


def _clear_blocks(text):
    lines = text.split("\n")
    out = []
    for l in lines:
        if re.match(r"^\s*```[a-zA-Z0-9_]*\s*$", l):
            continue
        out.append(l)
    return "\n".join(out)


def detect_run(text):
    # Primeiro, procurar pelo padrão normal ```Run
    m = re.search(r"```[Rr]un\s*\n(.*?)\n?\s*```", text, re.DOTALL)
    if m:
        return m.group(1).rstrip()
    
    # CRÍTICO: Detectar código Python solto (sem tags) para evitar vazamento
    lines = text.split('\n')
    python_code_lines = []
    
    for line in lines:
        line_stripped = line.strip()
        # Detectar linhas que são claramente código Python
        if (line_stripped.startswith('import ') or
            line_stripped.startswith('from ') or
            'webbrowser.open(' in line_stripped or
            'os.startfile(' in line_stripped or
            line_stripped.startswith('subprocess.')):
            python_code_lines.append(line)
    
    if python_code_lines:
        return '\n'.join(python_code_lines)
    
    return None


def detect_ps(text):
    # Primeiro, procurar pelo padrão normal ```PS  
    m = re.search(r"```[Pp][Ss]\s*\n(.*?)\n?\s*```", text, re.DOTALL)
    if m:
        return m.group(1).rstrip()
    
    # CRÍTICO: Detectar comandos PowerShell soltos (sem tags) para evitar vazamento
    lines = text.split('\n')
    powershell_code_lines = []
    
    for line in lines:
        line_stripped = line.strip()
        # Detectar linhas que são claramente comandos PowerShell
        if (line_stripped.startswith('rundll32.exe') or
            line_stripped.startswith('shutdown ') or
            line_stripped.startswith('Get-Process') or
            line_stripped.startswith('Stop-Process') or
            line_stripped.startswith('Get-Service')):
            powershell_code_lines.append(line)
    
    if powershell_code_lines:
        return '\n'.join(powershell_code_lines)
    
    return None


def detect_title(text):
    m = re.search(r"Title[\(\:]\s*['\"](.+?)['\"]", text)
    return m.group(1).strip() if m else None


def detect_search(text):
    m = re.search(r"Search[\(\:]\s*['\"](.+?)['\"]", text)
    return m.group(1).strip() if m else None


def detect_recall(text):
    m = re.search(r"[Rr]elembrar[\(\:]\s*['\"](.+?)['\"]", text)
    return m.group(1).strip() if m else None


def detect_view_time(text):
    m = re.search(r"view_time[\(\:]\s*['\"](.+?)['\"]", text)
    return m.group(1).strip() if m else None


def detect_update_user(text):
    m = re.search(r"updateDatesUser\(\s*(\{.+?\})\s*\)", text, re.DOTALL)
    if not m:
        return None
    raw = m.group(1).strip()
    try:
        data = json.loads(raw.replace("'", '"'))
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None


def clean_tags(text):
    if not text:
        return ""
        
    # Primeiro, remover blocos de código completos
    import re
    
    # Remover blocos ```Run e ```PS
    text = re.sub(r"```[Rr]un\s*\n.*?\n?\s*```", "", text, flags=re.DOTALL)
    text = re.sub(r"```[Pp][Ss]\s*\n.*?\n?\s*```", "", text, flags=re.DOTALL)
    
    # Processar linha por linha para ser mais preciso
    lines = text.split("\n")
    kept = []
    
    for line in lines:
        line_stripped = line.strip()
        
        # Pular linhas que começam com funções internas
        if (line_stripped.startswith("History:") or
            line_stripped.startswith("Title(") or
            line_stripped.startswith("Title:") or
            line_stripped.startswith("Search(") or
            line_stripped.startswith("Search:") or
            line_stripped.startswith("GuardUser(") or
            line_stripped.startswith("GuardContext(") or
            line_stripped.startswith("updateDatesUser(") or
            line_stripped.startswith("Relembrar(") or
            line_stripped.startswith("relembrar(") or
            line_stripped.startswith("view_time(") or
            line_stripped.startswith("view_time:")):
            continue
            
        # Pular linhas que são puramente código técnico
        if (line_stripped.startswith("import ") or
            line_stripped.startswith("from ") or
            "webbrowser.open(" in line_stripped or
            "os.startfile(" in line_stripped or
            line_stripped.startswith("subprocess.") or
            line_stripped.startswith("rundll32.exe") or
            line_stripped.startswith("shutdown ") or
            line_stripped.startswith("Get-Process") or
            line_stripped.startswith("Stop-Process")):
            continue
            
        # Manter a linha se não for código interno
        kept.append(line)
    
    # Juntar as linhas mantidas
    result = "\n".join(kept)
    
    # Limpar múltiplas quebras de linha
    result = re.sub(r"\n{3,}", "\n\n", result)
    
    return result.strip()


def build_context_block():
    user = load_user()
    name = user.get("nome", "não informado")

    lines = [f"Nome: {name}"]

    others = {k: v for k, v in user.items() if k != "nome"}
    if others:
        lines.append("")
        lines.append("Dados do usuário:")
        for k, v in others.items():
            lines.append(f"- {k}: {v}")

    ctx = build_context()
    if ctx:
        lines.append("")
        lines.append(ctx)

    return "\n".join(lines)


def handle_guard(text):
    for m in re.finditer(r"GuardUser\(\s*(\{.+?\})\s*\)", text, re.DOTALL):
        raw = m.group(1).strip()
        try:
            data = json.loads(raw.replace("'", '"'))
            for key, value in data.items():
                key = key.strip().lower()
                value = str(value).strip()
                if key and value:
                    add_user(key, value)
        except json.JSONDecodeError:
            pass

    for m in re.finditer(r"GuardContext\(\s*['\"](.+?)['\"]\s*\)", text):
        pass

    if re.search(r"[Rr]elembrar[\(\:]\s*['\"].+?['\"]", text):
        return "recall"
    return None


def apply_update_user(data):
    if not data:
        return False, "nada"
    user = load_user()
    changes = []
    for key, value in data.items():
        key = key.strip().lower()
        value = value if not isinstance(value, str) else value.strip()
        if not key:
            continue
        old = user.get(key)
        if old == value:
            continue
        user[key] = value
        changes.append(f"{key}: {old or '(vazio)'} → {value}")
    if not changes:
        return False, "nada mudou"
    save_user(user)
    return True, "; ".join(changes)


def handle_update_user(response):
    data = detect_update_user(response)
    if not data:
        return False, ""
    applied, msg = apply_update_user(data)
    return applied, msg
