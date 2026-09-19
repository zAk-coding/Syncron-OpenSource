import json
import time

import requests

from variables import (
    API_KEY,
    API_URL,
    API_TIMEOUT,
    MAX_TOKENS,
    MODELS,
    MAX_RETRIES,
    PROMPTS,
    state,
)


def say_req(n):
    pass


def current_model():
    return MODELS[state["model_idx"] % len(MODELS)]


def next_model():
    state["model_idx"] = (state["model_idx"] + 1) % len(MODELS)
    return current_model()


def _call_api(model, messages):
    try:
        r = requests.post(
            API_URL,
            headers={
                "Authorization": f"Bearer {API_KEY}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            json={
                "model": model,
                "messages": messages,
                "max_tokens": MAX_TOKENS,
                "temperature": 0.2,
            },
            timeout=API_TIMEOUT,
        )
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"

    if r.status_code == 429:
        return None, "rate_limit"
    if r.status_code != 200:
        return None, f"http_{r.status_code}"

    try:
        data = r.json()
    except Exception:
        return None, "invalid_json"

    try:
        content = data["choices"][0]["message"].get("content", "") or ""
        finish = data["choices"][0].get("finish_reason", "?")
    except Exception:
        return None, "invalid_structure"

    if not content.strip() and finish == "length":
        return None, "reasoning_exhausted"
    if not content.strip():
        return None, "empty_response"

    return content, None


def ask_ai(messages):
    tries = {}
    tested = set()
    while len(tested) < len(MODELS):
        model = current_model()
        tries.setdefault(model, 0)
        state["req_count"] += 1
        say_req(state["req_count"])
        content, error = _call_api(model, messages)
        if error is None:
            return content
        if error == "rate_limit":
            tries[model] += 1
            if tries[model] < MAX_RETRIES:
                time.sleep(3)
                continue
            tested.add(model)
            if len(tested) >= len(MODELS):
                break
            next_model()
            continue
        tested.add(model)
        if len(tested) >= len(MODELS):
            break
        next_model()
    return None


def route(question):
    messages = [
        {"role": "system", "content": PROMPTS["roteador"]},
        {"role": "user", "content": question},
    ]
    response = ask_ai(messages)
    if not response:
        return "CLASSIC"
    r = response.strip().upper()
    if "SYSTEM" in r:
        return "SYSTEM"
    return "CLASSIC"


perguntar_ia = ask_ai
rotear = route

