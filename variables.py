import json
import os

_DIR = os.path.dirname(os.path.abspath(__file__))
GENERAL_DIR = os.path.join(_DIR, "General")

os.makedirs(GENERAL_DIR, exist_ok=True)

with open(os.path.join(GENERAL_DIR, "configs.json"), "r", encoding="utf-8") as f:
    CFG = json.load(f)
with open(os.path.join(GENERAL_DIR, "prompt.json"), "r", encoding="utf-8") as f:
    PROMPTS = json.load(f)

API_KEY = CFG["api"]["key"]
API_URL = CFG["api"]["url"]
API_TIMEOUT = CFG["api"]["timeout"]
MAX_TOKENS = CFG["api"]["max_tokens"]
MODELS = CFG["modelos"]
MAX_ITER = CFG["limites"]["max_iteracoes"]
MAX_RETRIES = CFG["limites"]["max_retries_por_modelo"]
CTX_LINES = CFG["limites"]["contexto_linhas"]
CTX_PAIRS = CFG["limites"].get("contexto_pares", 2)

WORKDIR = os.getcwd()
DB_FILE = os.path.join(GENERAL_DIR, "database.json")
USER_FILE = os.path.join(GENERAL_DIR, "DateUser.json")

SEARCH_URL = "https://zearchweb.onrender.com/search"

ORANGE = "\033[38;5;208m"
RESET = "\033[0m"
GRAY = "\033[90m"
RED = "\033[91m"
YELLOW = "\033[93m"
GREEN = "\033[92m"
BLUE = "\033[94m"
MAGENTA = "\033[95m"
CYAN = "\033[96m"
BOLD = "\033[1m"

MONTHS_PT = [
    "janeiro",
    "fevereiro",
    "março",
    "abril",
    "maio",
    "junho",
    "julho",
    "agosto",
    "setembro",
    "outubro",
    "novembro",
    "dezembro",
]

state = {"model_idx": 0, "req_count": 0}
