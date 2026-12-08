import re
import time
from pathlib import Path

from variables import (
    PROMPTS,
    WORKDIR,
    DB_FILE,
    USER_FILE,
    ORANGE,
    RESET,
    GRAY,
    RED,
    YELLOW,
    GREEN,
    BLUE,
    MAX_ITER,
)
from functions import (
    say_ai,
    say_exec,
    say_ok,
    say_fail,
    say_sources,
    animate_title,
    spin_start,
    build_context_block,
    clean_tags,
    handle_guard,
    handle_update_user,
    add_conversation,
    build_db_prompt,
    detect_run,
    detect_ps,
    detect_title,
    detect_search,
    detect_recall,
    detect_view_time,
)
from api import ask_ai, route
from tools import (
    cmd_run,
    cmd_ps,
    cmd_search,
    get_last_search_links,
    _fix_query,
    cmd_view_time,
    cmd_scan_apps,
    apps_to_prompt,
    load_apps_txt,
    save_apps_txt,
)

_actions_log = []
_historico_acoes = _actions_log

_PERMISSION = False
_APPS_LIST = []
_APPS_TXT = ""
_APPS_MAP = {}

_PADROES_MUSICA_ARTISTA = [
    r"\bm[uú]sica d[oa]\s+([\w\s]+)",
    r"\bhit d[oa]\s+([\w\s]+)",
    r"\bmelhor(?:es)? d[oa]\s+([\w\s]+)",
    r"\btop d[oa]\s+([\w\s]+)",
    r"\bmais famosa d[oa]\s+([\w\s]+)",
    r"\bfunk d[oa]\s+([\w\s]+)",
    r"\brap d[oa]\s+([\w\s]+)",
    r"\btoca\s+(?:uma\s+)?(?:m[uú]sica\s+)?d[oa]\s+([\w\s]+)",
    r"\bcoloca\s+(?:uma\s+)?(?:m[uú]sica\s+)?d[oa]\s+([\w\s]+)",
    r"\bquero\s+ouvir\s+(?:os\s+)?(?:hits?\s+)?d[oa]\s+([\w\s]+)",
    r"\bouvir\s+(?:uma\s+)?(?:m[uú]sica\s+)?d[oa]\s+([\w\s]+)",
]

_PALAVRAS_TOCAR = [
    r"\btoca\b",
    r"\btoque\b",
    r"\bcoloca\b",
    r"\bcoloque\b",
    r"\bouvir\b",
    r"\bouça\b",
    r"\bouca\b",
    r"\bbota\b",
    r"\bbote\b",
    r"\bplay\b",
    r"\bquero ouvir\b",
]


def _e_pedido_de_musica(pergunta):
    p = pergunta.lower()
    return any(re.search(pad, p) for pad in _PALAVRAS_TOCAR)


def _detectar_musica_artista(pergunta):
    p = pergunta.lower().strip()
    for padrao in _PADROES_MUSICA_ARTISTA:
        m = re.search(padrao, p)
        if m:
            artista = m.group(1).strip()
            artista = re.sub(r"\s+(por favor|pfv|agora|a[ií])$", "", artista).strip()
            if artista:
                return artista
    return None


def _extrair_nome_musica_direta(pergunta):
    p = pergunta.lower().strip()
    padroes = [
        r"^toca\s+(.+)",
        r"^toque\s+(.+)",
        r"^coloca\s+(.+)",
        r"^coloque\s+(.+)",
        r"^bota\s+(.+)",
        r"^bote\s+(.+)",
        r"^quero ouvir\s+(.+)",
        r"^ouvir\s+(.+)",
    ]
    for padrao in padroes:
        m = re.search(padrao, p)
        if m:
            nome = m.group(1).strip()
            if re.match(
                r"^(uma\s+)?(m[uú]sica|hit|melhor|top|funk|rap)\s+d[oa]\s+", nome
            ):
                return None
            nome = re.sub(r"\s+(por favor|pfv|agora|a[ií])$", "", nome).strip()
            if nome:
                return nome
    return None


def _classificar_musica(pergunta):
    if not _e_pedido_de_musica(pergunta):
        return False, None, None

    artista = _detectar_musica_artista(pergunta)
    if artista:
        return True, artista, None

    nome = _extrair_nome_musica_direta(pergunta)
    if nome:
        return True, None, nome

    return True, None, None


def _extract_links(text):
    links = []
    seen = set()
    pattern = r"https?://[^\s<>\]\)\"']+"

    for match in re.finditer(pattern, text or ""):
        url = match.group(0).rstrip(".,;:!?)]}")
        if url and url not in seen:
            seen.add(url)
            links.append(url)

    return links


def _merge_links(*groups):
    links = []
    seen = set()

    for group in groups:
        for url in group or []:
            if url and url not in seen:
                seen.add(url)
                links.append(url)

    return links


def _action_ok(result):
    return "[exit code: 0]" in (result or "")


def _no_ai_response(question):
    msg = "Não conseguiu obter resposta da IA agora. Tente novamente."
    say_ai(msg)
    add_conversation(question, msg)


def _fallback_local(question, titulo=None, sucesso=True):
    if titulo:
        acao = titulo.lower()
        acao = re.sub(
            r"^(abrindo|tocando|executando|verificando|buscando|pesquisando)\s+",
            "",
            acao,
        )
        acao = acao.strip()
    else:
        acao = "a ação"

    if sucesso:
        if titulo and "abrindo" in titulo.lower():
            msg = f"Pronto! Abri {acao} pra você."
        elif titulo and "tocando" in titulo.lower():
            msg = f"Tocando {acao} agora."
        elif titulo and "executando" in titulo.lower():
            msg = f"Pronto! Executei {acao}."
        elif titulo and "pesquisando" in titulo.lower():
            msg = f"Pronto! Pesquisei {acao}."
        elif titulo:
            msg = f"Pronto! {titulo}."
        else:
            msg = "Pronto! Ação executada com sucesso."
    else:
        msg = "Não consegui concluir essa ação agora. Tente novamente."

    say_ai(msg)
    add_conversation(question, msg)


def init_permission():
    global _PERMISSION, _APPS_LIST, _APPS_TXT, _APPS_MAP

    apps = load_apps_txt()

    if apps:
        _PERMISSION = True
        _APPS_LIST = apps
        _APPS_TXT = apps_to_prompt(_APPS_LIST)

        for path in _APPS_LIST:
            name = Path(path).stem.lower().strip()
            if name and name not in _APPS_MAP:
                _APPS_MAP[name] = path

        return

    print(f"{GRAY}Permissão desativada. Digite 'allow:true' pra ativar.{RESET}\n")

    _PERMISSION = False
    _APPS_LIST = []
    _APPS_TXT = ""
    _APPS_MAP = {}


def enable_permission():
    global _PERMISSION, _APPS_LIST, _APPS_TXT, _APPS_MAP

    if _PERMISSION:
        print(f"{GREEN}Permissão já está ativa.{RESET}\n")
        return

    print(f"{YELLOW}  authorizing...{RESET}", end="", flush=True)
    t0 = time.time()

    apps = cmd_scan_apps()
    _APPS_LIST = [str(a) for a in apps]
    _APPS_TXT = apps_to_prompt(_APPS_LIST)

    for path in _APPS_LIST:
        name = Path(path).stem.lower().strip()
        if name and name not in _APPS_MAP:
            _APPS_MAP[name] = path

    save_apps_txt(apps)
    _PERMISSION = True

    dt = time.time() - t0
    print(f"\r{GREEN}  ✓ Permissão autorizada.{RESET}")
    print(f"{GRAY}  A IA agora tem acesso ao seus Apps.{RESET}\n")


def permission_block():
    if not _PERMISSION:
        return (
            "Permission: False\n"
            "A permissão está desativada. Se o usuário pedir pra executar\n"
            "algo no PC, responda: 'Permissão desativada. Pra ativar, "
            "digite: allow:true'"
        )

    return (
        f"Permission: True\n"
        f"Você PODE executar coisas no PC.\n\n"
        f"Pra abrir apps, use o caminho da lista abaixo com Python.\n\n"
        f"{_APPS_TXT}"
    )


def _achar_app(nome):
    nome_lower = nome.lower().strip()

    if nome_lower in _APPS_MAP:
        return _APPS_MAP[nome_lower]

    for key, path in _APPS_MAP.items():
        if nome_lower in key:
            return path

    for key, path in _APPS_MAP.items():
        if key in nome_lower:
            return path

    return None


def _tocar_musica_direto(query_final, question, artista, nome_direto):
    if not _PERMISSION:
        msg = "Permissão desativada. Pra ativar, digite: allow:true"
        say_ai(msg)
        add_conversation(question, msg)
        return

    if not query_final:
        query_final = question

    if artista:
        title = f"Tocando {artista.title()}"
    elif nome_direto:
        title = f"Tocando {nome_direto.title()}"
    else:
        title = "Tocando música"

    stop = spin_start(title)

    code = f"""
import sys
import subprocess
import webbrowser
import urllib.parse

nome = {query_final!r}

try:
    cmd = [sys.executable, "-m", "yt_dlp",
           "ytsearch1:" + nome,
           "--print", "%(id)s",
           "--no-warnings",
           "--skip-download",
           "--quiet"]
    vid = subprocess.check_output(
        cmd, text=True, timeout=20, stderr=subprocess.DEVNULL
    ).strip().splitlines()[0]
    webbrowser.open(f"https://www.youtube.com/watch?v={{vid}}&autoplay=1")
    print("OK")
except Exception:
    webbrowser.open("https://www.youtube.com/results?search_query=" + urllib.parse.quote(nome))
    print("FALLBACK")
"""

    try:
        r = cmd_run(code)
    except Exception as e:
        r = f"[erro: {type(e).__name__}: {e}]"
    finally:
        stop()

    _actions_log.append(("run", code, r))

    if _action_ok(r):
        say_ok("Tocando.")
    else:
        say_fail("Falha ao tocar.")

    messages = [
        {"role": "system", "content": PROMPTS["CLASSIC"]},
        {
            "role": "user",
            "content": (
                f"Pedido: {question}\n\n"
                f"Música tocando agora: {query_final}\n"
                f"Confirme pro usuário em 1-2 frases naturais.\n"
                f"NUNCA mostre código.\n"
                f"NUNCA diga que pesquisou.\n"
                f"NUNCA use markdown."
            ),
        },
    ]

    final = ask_ai(messages)
    if final:
        clean = clean_tags(final)
        if clean.strip():
            say_ai(clean)
            add_conversation(question, clean)
            return

    _fallback_local(question, title, True)


def run_search(question, query, topic):
    eh_musica, artista, nome_direto = _classificar_musica(question)

    query_final = _fix_query(query)

    if eh_musica:
        if artista:
            query_final = f"{artista} greatest hits"
        elif nome_direto:
            query_final = nome_direto
        else:
            query_final = query

    if eh_musica:
        _tocar_musica_direto(query_final, question, artista, nome_direto)
        return

    title = f"Pesquisando por {query_final}"

    stop = spin_start(title)
    try:
        result = cmd_search(query_final, original_question=question)
    finally:
        stop()

    links = _merge_links(get_last_search_links(), _extract_links(result))

    prompt = (
        f"━━━ ÁREA PESQUISA ━━━\n"
        f"Query: {query_final}\n"
        f"Resultado:\n\n{result}\n\n"
        f"━━━ FIM ━━━\n\n"
        f"Responda o usuário com base TOTAL na pesquisa acima.\n"
        f"O resultado da pesquisa é a verdade absoluta.\n"
        f"Foque apenas no que a pesquisa diz.\n"
        f"Não use conhecimento próprio pra contradizer.\n"
        f"Responda normal, direto e natural.\n"
        f"NUNCA use markdown.\n\n"
        f"Pedido original: {question}"
    )

    messages = [
        {"role": "system", "content": PROMPTS["CLASSIC"]},
        {"role": "user", "content": prompt},
    ]

    response = ask_ai(messages)
    if response:
        handle_guard(response)
        handle_update_user(response)
        clean = clean_tags(response)
        say_ai(clean)
        if links:
            say_sources(links)
        add_conversation(question, clean)
    else:
        _fallback_local(question, title, True)
    return response


def run_view_time(question, country, topic):
    title = "Verificando o horário"
    stop = spin_start(title)
    try:
        result = cmd_view_time(country)
    finally:
        stop()

    prompt = (
        f"━━━ RESULTADO ━━━\n"
        f"Pedido: {question}\n"
        f"País: {country}\n"
        f"Resultado:\n\n{result}\n\n"
        f"━━━ FIM ━━━\n\n"
        f"Responda naturalmente usando o horário EXATO. NÃO invente.\n"
        f"NUNCA use markdown."
    )

    messages = [
        {"role": "system", "content": PROMPTS["CLASSIC"]},
        {"role": "user", "content": prompt},
    ]

    response = ask_ai(messages)
    if response:
        handle_guard(response)
        handle_update_user(response)
        clean = clean_tags(response)
        say_ai(clean)
        add_conversation(question, clean)
    else:
        _fallback_local(question, title, True)
    return response


def run_recall(question, what, topic):
    title = "Buscando nas conversas"
    stop = spin_start(title)
    try:
        db_text = build_db_prompt()
    finally:
        stop()

    prompt = (
        f"━━━ ÁREA RELEMBRAR ━━━\n"
        f"Você pediu pra lembrar:\n\n{db_text}\n\n"
        f"━━━ FIM ━━━\n\n"
        f"Quer lembrar: {what}\n"
        f"Pegue o relevante e responda naturalmente.\n"
        f"NUNCA use markdown.\n"
        f"Pergunta atual: {question}"
    )

    messages = [
        {"role": "system", "content": PROMPTS["CLASSIC"]},
        {"role": "user", "content": prompt},
    ]

    response = ask_ai(messages)
    if response:
        handle_guard(response)
        handle_update_user(response)
        clean = clean_tags(response)
        say_ai(clean)
        add_conversation(question, clean)
    else:
        _fallback_local(question, title, True)
    return response


def final_response(question, topic):
    if not _actions_log:
        return

    history = "\n\n".join(
        f"Ação {i}:\n{r}" for i, (_, _, r) in enumerate(_actions_log, 1)
    )

    messages = [
        {"role": "system", "content": PROMPTS["CLASSIC"]},
        {
            "role": "user",
            "content": (
                f"Pedido: {question}\n\n"
                f"Resultados:\n\n{history}\n\n"
                f"Responda naturalmente.\n"
                f"NUNCA use markdown."
            ),
        },
    ]

    response = ask_ai(messages)
    if response:
        clean = clean_tags(response)
        say_ai(clean)
        add_conversation(question, clean)
    else:
        _fallback_local(question, None, True)


def system_mode(question):
    eh_musica, artista, nome_direto = _classificar_musica(question)
    if eh_musica:
        if artista:
            query_final = f"{artista} greatest hits"
        elif nome_direto:
            query_final = nome_direto
        else:
            query_final = question
        _tocar_musica_direto(query_final, question, artista, nome_direto)
        return

    ctx = build_context_block()
    perm = permission_block()

    messages = [
        {"role": "system", "content": PROMPTS["SYSTEM"]},
        {
            "role": "user",
            "content": f"{ctx}\n\n{perm}\n\nPedido: {question}",
        },
    ]

    ultimo_titulo = None

    for _ in range(MAX_ITER):
        response = ask_ai(messages)
        if not response:
            if _actions_log:
                last_action = _actions_log[-1]
                sucesso = len(last_action) >= 3 and _action_ok(last_action[2])
                _fallback_local(question, ultimo_titulo, sucesso)
                return
            _no_ai_response(question)
            return

        country = detect_view_time(response)
        if country:
            run_view_time(question, country, "SYSTEM")
            return

        query = detect_search(response)
        if query:
            run_search(question, query, "SYSTEM")
            return

        if handle_guard(response) == "recall":
            what = detect_recall(response) or "algo do usuário"
            run_recall(question, what, "SYSTEM")
            return

        handle_update_user(response)

        title = detect_title(response)
        if title:
            ultimo_titulo = title

        code = detect_run(response)
        if code:
            if not _PERMISSION:
                msg = "Permissão desativada. Pra ativar, digite: allow:true"
                say_ai(msg)
                add_conversation(question, msg)
                return

            stop = spin_start(title or "Executando")
            say_exec(title or "Executando Python")
            try:
                r = cmd_run(code)
            finally:
                stop()

            if _action_ok(r):
                say_ok("Executado com sucesso.")
            else:
                say_fail("Falha ao executar.")

            _actions_log.append(("run", code, r))
            clean_response = clean_tags(response)
            messages.append({"role": "assistant", "content": clean_response})

            if _action_ok(r):
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            f"Resultado:\n\n{r}\n\n"
                            f"Exit code 0 = sucesso. Responda confirmando que deu certo.\n"
                            f"NUNCA use markdown."
                        ),
                    }
                )
            else:
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            f"Resultado:\n\n{r}\n\n"
                            f"Comando falhou. Tente uma abordagem diferente ou informe o erro.\n"
                            f"NUNCA use markdown."
                        ),
                    }
                )
            continue

        command = detect_ps(response)
        if command:
            if not _PERMISSION:
                msg = "Permissão desativada. Pra ativar, digite: allow:true"
                say_ai(msg)
                add_conversation(question, msg)
                return

            stop = spin_start(title or "Executando no PowerShell")
            say_exec(title or "Executando no PowerShell")
            try:
                r = cmd_ps(command)
            finally:
                stop()

            if _action_ok(r):
                say_ok("Executado com sucesso.")
            else:
                say_fail("Falha ao executar.")

            _actions_log.append(("ps", command, r))
            clean_response = clean_tags(response)
            messages.append({"role": "assistant", "content": clean_response})

            if _action_ok(r):
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            f"Resultado:\n\n{r}\n\n"
                            f"Comando PowerShell executado com sucesso. Confirme o resultado.\n"
                            f"NUNCA use markdown."
                        ),
                    }
                )
            else:
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            f"Resultado:\n\n{r}\n\n"
                            f"Comando falhou. Explique o que aconteceu.\n"
                            f"NUNCA use markdown."
                        ),
                    }
                )
            continue

        clean = clean_tags(response)
        if clean.strip():
            say_ai(clean)
            add_conversation(question, clean)
        return

    if _actions_log:
        final_response(question, "SYSTEM")


def classic_mode(question):
    ctx = build_context_block()
    messages = [
        {"role": "system", "content": PROMPTS["CLASSIC"]},
        {"role": "user", "content": f"{ctx}\n\nUser: {question}"},
    ]

    response = ask_ai(messages)
    if not response:
        _no_ai_response(question)
        return

    if handle_guard(response) == "recall":
        what = detect_recall(response) or "algo do usuário"
        run_recall(question, what, "CLASSIC")
        return

    handle_update_user(response)

    query = detect_search(response)
    if query:
        run_search(question, query, "CLASSIC")
        return

    country = detect_view_time(response)
    if country:
        run_view_time(question, country, "CLASSIC")
        return

    clean = clean_tags(response)
    say_ai(clean)
    add_conversation(question, clean)


modo_classic = classic_mode


def main():
    print(f"{GRAY}$yncron - Version Alpha{RESET}\n")

    init_permission()

    while True:
        try:
            question = input(f"{ORANGE}Você:{RESET} ").strip()
        except (KeyboardInterrupt, EOFError):
            print(f"\n{GRAY}Encerrando...{RESET}")
            break

        if not question:
            continue
        if question.lower() == "sair":
            print(f"{GRAY}Encerrando...{RESET}")
            break

        if question.lower() == "allow:true":
            enable_permission()
            continue

        try:
            _actions_log.clear()
            topic = route(question)

            if topic == "SYSTEM":
                system_mode(question)
            else:
                classic_mode(question)
            print()
        except KeyboardInterrupt:
            print(f"\n{GRAY}Interrompido.{RESET}\n")


if __name__ == "__main__":
    main()
