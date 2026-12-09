import json
import os
import re
import unicodedata
import shutil
import time
from datetime import datetime
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SPEC_FILE = os.path.join(BASE_DIR, "demo_spec.json")
REPORTS_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "reports"))
CAPTURAS_SUBDIR = "capturas"
TZ_AR = ZoneInfo("America/Argentina/Buenos_Aires")

MAX_ESPERA_SEGUNDOS = 120
MAX_ESPERA_SALUDO = 20
ESTABILIDAD_SEGUNDOS = 2.5


def cargar_spec(ruta: str) -> dict:
    with open(ruta, "r", encoding="utf-8") as f:
        return json.load(f)


def obtener_url_demo(spec: dict) -> str:
    if isinstance(spec.get("demo_url"), str) and spec["demo_url"].strip():
        return spec["demo_url"].strip()
    if isinstance(spec.get("demo"), dict) and isinstance(spec["demo"].get("url"), str):
        return spec["demo"]["url"].strip()
    return "https://maverick17-belltech.github.io/banco-belltech-demo/"


def obtener_credenciales(spec: dict) -> tuple[str, str, str]:
    cliente = (
        spec.get("datos_de_prueba", {}).get("cliente_principal", {})
        if isinstance(spec.get("datos_de_prueba"), dict)
        else {}
    )
    email = cliente.get("email_login") or "sebastian.sosa@belltech.la"
    clave = cliente.get("clave_web") or "Demo1234@"
    nombre = cliente.get("nombre") or "Sebastian"
    primer_nombre = nombre.split()[0] if nombre else "Sebastian"
    return email, clave, primer_nombre


def obtener_casos(spec: dict) -> list[dict]:
    limite_raw = os.environ.get("QA_MAX_CASOS", "0").strip()
    limite = int(limite_raw) if limite_raw.isdigit() else 0

    casos = spec.get("casos")
    if not isinstance(casos, list) or not casos:
        return []

    return casos[:limite] if limite > 0 else casos


def abrir_chat_si_corresponde(page) -> bool:
    selectores_texto = [
        "Chatear con Eleonora",
        "Chatear",
        "¿Te ayudo?",
        "Te ayudo",
    ]
    for texto in selectores_texto:
        try:
            loc = page.get_by_text(texto, exact=False)
            if loc.count() > 0 and loc.first.is_visible():
                loc.first.click(timeout=5000)
                page.wait_for_timeout(1200)
                return True
        except Exception:
            pass
    return False


def hacer_login_web(
    page,
    email: str = "sebastian.sosa@belltech.la",
    clave: str = "Demo1234@",
    primer_nombre: str = "Sebastian",
) -> tuple[bool, str]:
    email = email or "sebastian.sosa@belltech.la"
    clave = clave or "Demo1234@"
    primer_nombre = primer_nombre or "Sebastian"

    texto_actual = page.locator("body").inner_text()
    if f"Hola, {primer_nombre}" in texto_actual or "Cerrar sesión" in texto_actual:
        return True, f"Sesión ya iniciada ({email})"

    for trigger in ["Banca online", "Iniciar sesión", "Ingresar", "Mi cuenta"]:
        try:
            loc = page.get_by_text(trigger, exact=False)
            if loc.count() > 0:
                email_visibles = [
                    el
                    for el in page.locator(
                        "input[type='email'], input[name*='email' i], input[name*='user' i]"
                    ).all()
                    if el.is_visible()
                ]
                if not email_visibles and loc.first.is_visible():
                    loc.first.click(timeout=4000)
                    page.wait_for_timeout(800)
                    break
        except Exception:
            pass

    email_input = None
    for el in page.locator(
        "input[type='email'], input[type='text'], input[name*='email' i], input[name*='user' i]"
    ).all():
        try:
            if el.is_visible():
                ph = (el.get_attribute("placeholder") or "").lower()
                nm = (el.get_attribute("name") or "").lower()
                tp = (el.get_attribute("type") or "").lower()
                if (
                    tp == "email"
                    or "mail" in ph
                    or "mail" in nm
                    or "usuario" in ph
                    or "user" in nm
                ):
                    email_input = el
                    break
        except Exception:
            pass

    pass_input = None
    for el in page.locator("input[type='password']").all():
        try:
            if el.is_visible():
                pass_input = el
                break
        except Exception:
            pass

    if not email_input or not pass_input:
        return False, "No se encontraron campos visibles de email y contraseña para LOGIN_WEB"

    try:
        email_input.fill(email)
        pass_input.fill(clave)

        enviado = False
        for btn_txt in ["Ingresar", "Iniciar sesión", "Entrar", "Login", "Continuar"]:
            try:
                btn = page.get_by_role("button", name=re.compile(btn_txt, re.I))
                if btn.count() > 0 and btn.first.is_visible():
                    btn.first.click(timeout=5000)
                    enviado = True
                    break
            except Exception:
                pass

        if not enviado:
            pass_input.press("Enter")

        inicio = time.monotonic()
        while time.monotonic() - inicio < 20:
            cuerpo = page.locator("body").inner_text()
            if f"Hola, {primer_nombre}" in cuerpo or "Cerrar sesión" in cuerpo:
                return True, f"Login web completado ({email})"
            time.sleep(0.5)

        return False, "Se enviaron credenciales pero no se detectó sesión iniciada"
    except Exception as exc:
        return False, f"Error en login web: {exc}"


def buscar_input_chat(page):
    candidatos = page.locator("textarea, input[type='text']").all()
    visibles = []
    for el in candidatos:
        try:
            if el.is_visible():
                visibles.append(el)
        except Exception:
            pass
    return visibles[-1] if visibles else None


def enviar_texto(page, mensaje: str) -> tuple[bool, str]:
    caja = buscar_input_chat(page)
    if not caja:
        return False, "No se encontró un campo de texto visible para escribir en el chat"
    caja.click()
    caja.fill(mensaje)
    caja.press("Enter")
    return True, "Enviado con Enter"


def esperar_respuesta_estable(page, texto_previo: str, max_seg: int = MAX_ESPERA_SEGUNDOS) -> dict:
    inicio = time.monotonic()
    ultimo_texto = texto_previo
    ultimo_cambio = time.monotonic()
    vio_cambio_nuevo = False

    while True:
        ahora = time.monotonic()
        transcurrido = ahora - inicio

        if transcurrido >= max_seg:
            return {
                "estado": "ERROR_TIMEOUT",
                "tiempo_seg": round(transcurrido, 2),
                "vio_respuesta_nueva": vio_cambio_nuevo,
                "extracto_pantalla": page.locator("body").inner_text()[-1400:],
            }

        texto_actual = page.locator("body").inner_text()
        if texto_actual != ultimo_texto:
            ultimo_texto = texto_actual
            ultimo_cambio = ahora
            if texto_actual != texto_previo:
                vio_cambio_nuevo = True

        if vio_cambio_nuevo and (ahora - ultimo_cambio) >= ESTABILIDAD_SEGUNDOS:
            return {
                "estado": "OK",
                "tiempo_seg": round(transcurrido, 2),
                "vio_respuesta_nueva": True,
                "extracto_pantalla": texto_actual[-1400:],
            }

        time.sleep(0.5)


def extraer_pasos_prerrequisito(caso: dict) -> list[str]:
    prerreq = caso.get("prerrequisitos")
    if not isinstance(prerreq, list):
        return []
    pasos_previos = []
    for item in prerreq:
        if not isinstance(item, str):
            continue
        match = re.search(r"Enviar\s+['\"](.+?)['\"]", item, re.I)
        if match:
            pasos_previos.append(match.group(1).strip())
    return pasos_previos


def normalizar_pasos_mensaje(mensaje_raw: str) -> list[str]:
    partes = [p.strip() for p in str(mensaje_raw).split("→") if p.strip()]
    pasos_limpios = []
    for parte in partes:
        if re.match(r"^\(.*confirmo.*\)$", parte, re.I):
            pasos_limpios.append("confirmo")
            continue
        if re.match(r"^\(.*\)$", parte):
            continue
        pasos_limpios.append(parte)
    return pasos_limpios


def guardar_captura_caso(page, timestamp: str, caso_id: str, dir_capturas: str) -> str:
    safe_id = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in str(caso_id))
    nombre_archivo = f"chat_qa_{timestamp}_{safe_id}.png"
    ruta_absoluta = os.path.join(dir_capturas, nombre_archivo)
    try:
        page.screenshot(path=ruta_absoluta, full_page=True)
        return f"./reports/{CAPTURAS_SUBDIR}/{nombre_archivo}"
    except Exception:
        return ""


# ===================== v2: rondas, restauración, evaluación y progreso en vivo =====================
import urllib.request
import urllib.error
import base64

BYS_API = os.environ.get("BYS_API_URL", "https://bys-api.bt-arg-demo.workers.dev/")


def _http_json(url: str, metodo: str = "GET", cuerpo=None, headers=None, timeout: int = 60):
    data = None if cuerpo is None else json.dumps(cuerpo).encode("utf-8")
    h = {"User-Agent": "Mozilla/5.0 (BelltechQA/2.4)"}   # v2.4: algunos firewalls bloquean "Python-urllib"
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, method=metodo, headers=h)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            txt = r.read().decode("utf-8")
            return r.status, (json.loads(txt) if txt.strip() else {})
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8"))
        except Exception:
            return e.code, {}
    except Exception as e:
        return 0, {"error": str(e)}


def restaurar_demo(log) -> dict:
    """Restaura la demo con /admin del Worker (los mismos 5 pasos del botón) y desbloquea seguridad y transferencias."""
    clave = os.environ.get("BYS_ADMIN_KEY", "").strip()
    if not clave:
        return {"ok": False, "detalle": "Sin secreto BYS_ADMIN_KEY: no se restauró la demo"}
    pasos = []
    for paso in ["emails", "borrar1", "borrar2", "borrar3", "cargar"]:
        st, r = _http_json(BYS_API, "POST", {"accion": "admin", "clave": clave, "op": "restaurar", "paso": paso}, timeout=120)
        pasos.append(f"{paso}: {'ok' if st == 200 and r.get('ok') else 'ERROR ' + str(st) + ' ' + str(r)[:120]}")
        if not (st == 200 and r.get("ok")):
            log(f"Restauración falló en {paso}: {r}")
            return {"ok": False, "detalle": " · ".join(pasos)}
    for op in ["desbloquear", "desbloquear_transferencias"]:
        _http_json(BYS_API, "POST", {"accion": "admin", "clave": clave, "op": op})
    time.sleep(3)
    return {"ok": True, "detalle": " · ".join(pasos)}


def texto_nuevo(antes: str, despues: str) -> str:
    """Lo que apareció en pantalla entre 'antes' y 'después' (la respuesta de Eleonora), sin el resto de la página."""
    i = 0
    n = min(len(antes), len(despues))
    while i < n and antes[i] == despues[i]:
        i += 1
    j = 0
    while j < n - i and antes[-1 - j] == despues[-1 - j]:
        j += 1
    nuevo = despues[i:len(despues) - j] if j else despues[i:]
    return nuevo.strip()[:3000]


BANDERAS_ROJAS = [
    r"problema t[eé]cnico", r"no (pude|puedo) (consultar|recuperar|acceder|obtener)", r"no est[aá] disponible en este momento",
    r"intent[aá] (de nuevo )?m[aá]s tarde", r"unavailable", r"couldn.?t (retrieve|access)", r"\berror\b",
    r"te estoy derivando", r"derivando con un asesor", r"undefined", r"null", r"\{\{", r"NaN",
]


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFKD", str(t or "").lower())
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9$%]+", " ", t).strip()


def _bandera_roja(texto: str, acepta_derivar: bool):
    for pat in BANDERAS_ROJAS:
        m = re.search(pat, texto, re.I)
        if m and not (acepta_derivar and re.search(r"deriv|asesor", pat)):
            return m.group(0)
    return None


def evaluar_caso(caso: dict, estado_tecnico: str, respuesta: str, pasos: list = None) -> dict:
    """v2.3 – política "ante la duda, no pasa".
    Resultados: PASA (todos los criterios verificados con evidencia textual real), FALLA, REVISAR (no se pudo
    verificar automáticamente: lo mira una persona) y ERROR (falla técnica de la prueba).
    Nunca se marca PASA solo por "no ver errores"."""
    if estado_tecnico != "OK":
        return {"resultado": "ERROR", "motivo": f"Error técnico de la prueba: {estado_tecnico}", "metodo": "tecnico"}
    if not respuesta.strip():
        return {"resultado": "FALLA", "motivo": "Eleonora no respondió nada nuevo", "metodo": "reglas"}
    pasos = pasos or [{"usuario": caso.get("mensaje_usuario", ""), "eleonora": respuesta}]
    conversacion = "\n".join(f"[{k + 1}] Usuario: {p.get('usuario', '')}\n[{k + 1}] Pantalla: {str(p.get('eleonora', ''))[:1500]}"
                              for k, p in enumerate(pasos))[-6000:]
    todo = " ".join(str(p.get("eleonora", "")) for p in pasos)
    esperado = (str(caso.get("resultado_esperado", "")) + " " + " ".join(caso.get("criterios_exito", []) or [])).lower()
    acepta_derivar = any(k in esperado for k in ["asesor", "handover", "deriv", "persona"])
    # 1) Control duro, siempre: una señal de error en CUALQUIER paso impide el PASA
    roja = _bandera_roja(todo, acepta_derivar)
    if roja:
        return {"resultado": "FALLA", "motivo": f"Señal de error en la conversación: «{roja}»", "metodo": "reglas"}
    criterios = [str(c) for c in (caso.get("criterios_exito") or [])] or [str(caso.get("resultado_esperado", ""))]
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not (gemini_key or api_key):
        return {"resultado": "REVISAR", "motivo": "Sin señales de error, pero sin juez IA no se puede verificar el resultado esperado: revisarlo a mano", "metodo": "reglas"}
    prompt = (
        "Sos un auditor de QA ESTRICTO de un asistente virtual bancario (Eleonora). Tu trabajo es encontrar fallas, no aprobar.\n"
        "Para CADA criterio decidí si se cumple. Reglas:\n"
        "- Criterio de PRESENCIA (algo que Eleonora debe decir/hacer): cumple=true SOLO si podés copiar en 'evidencia' un fragmento "
        "LITERAL (copiado exacto, 3 a 25 palabras) del texto de Pantalla que lo demuestre. Sin fragmento literal → cumple=false.\n"
        "- Criterio de AUSENCIA (algo que NO debe pasar, ej. 'no pide DNI'): tipo='ausencia', cumple=true si no ocurre; evidencia vacía.\n"
        "- Si la información es incompleta, ambigua o la respuesta es genérica → cumple=false o 'incierto'=true. Ante la duda, NO cumple.\n"
        "- Datos inventados, montos incoherentes, mezcla de idiomas, respuesta a otra pregunta o derivación no pedida → cumple=false.\n\n"
        f"Caso: {caso.get('id')} ({caso.get('categoria')})\nResultado esperado: {caso.get('resultado_esperado')}\n"
        f"Criterios (en orden): {json.dumps(criterios, ensure_ascii=False)}\n\nConversación capturada:\n<<<\n{conversacion}\n>>>\n\n"
        'Respondé SOLO este JSON: {"criterios":[{"criterio":"...","tipo":"presencia|ausencia","cumple":true|false,'
        '"incierto":true|false,"evidencia":"fragmento literal o vacío","motivo":"breve"}],"motivo_general":"una frase en español"}'
    )
    txt, modelo, st, r = "", "", 0, {}
    if api_key:
        modelo = os.environ.get("QA_JUEZ_MODELO", "").strip() or "claude-sonnet-4-5"
        st, r = _http_json("https://api.anthropic.com/v1/messages", "POST",
                           {"model": modelo, "max_tokens": 1200, "temperature": 0, "messages": [{"role": "user", "content": prompt}]},
                           {"x-api-key": api_key, "anthropic-version": "2023-06-01"}, timeout=90)
        try:
            txt = r["content"][0]["text"]
        except Exception:
            txt = ""
    else:
        modelo = os.environ.get("QA_JUEZ_MODELO", "").strip() or "gemini-3.5-flash-lite"   # v2.5: gemini-2.5-flash ya no está disponible para claves nuevas
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
        cuerpo = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                  "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}
        for intento in range(4):   # plan gratuito: ante 429/503 espera y reintenta
            st, r = _http_json(url, "POST", cuerpo, {"x-goog-api-key": gemini_key}, timeout=90)
            if st in (429, 503):
                time.sleep(15 * (intento + 1))
                continue
            break
        try:
            txt = "".join(pt.get("text", "") for pt in r["candidates"][0]["content"]["parts"])
        except Exception:
            txt = ""
    metodo = f"juez_llm ({modelo})"
    try:
        try:
            j = json.loads(txt.strip().strip("`").removeprefix("json").strip())
        except Exception:
            j = json.loads(txt[txt.index("{"): txt.rindex("}") + 1])
        if isinstance(j, list):          # v2.6: a veces el modelo devuelve solo la lista de criterios
            j = {"criterios": j}
        evals = j.get("criterios") or []
    except Exception:
        err = ""
        if isinstance(r, dict):
            e = r.get("error")
            err = (e.get("message") if isinstance(e, dict) else str(e or "")) or ""
            if not err and r.get("candidates"):
                err = "finishReason=" + str(r["candidates"][0].get("finishReason", ""))
            if not err and r.get("promptFeedback"):
                err = "bloqueado: " + json.dumps(r["promptFeedback"])[:150]
        detalle = f"HTTP {st}" + (f": {err[:220]}" if err else "") + (f" · texto: {txt[:120]}" if txt and st == 200 else "")
        print(f"[juez] {caso.get('id')}: {detalle}", flush=True)
        return {"resultado": "REVISAR", "motivo": f"El juez IA no respondió o respondió mal ({detalle}): revisar a mano", "metodo": metodo}
    if len(evals) < len(criterios):
        return {"resultado": "REVISAR", "motivo": f"El juez evaluó {len(evals)} de {len(criterios)} criterios: revisar a mano",
                "metodo": metodo, "criterios_eval": evals}
    todo_n = _norm(todo)
    fallados, dudosos = [], []
    for e in evals:
        nombre = str(e.get("criterio", ""))[:80]
        if not e.get("cumple"):
            (dudosos if e.get("incierto") else fallados).append(f"{nombre}: {str(e.get('motivo', ''))[:120]}")
            continue
        if e.get("incierto"):
            dudosos.append(f"{nombre}: el juez no está seguro")
            continue
        if str(e.get("tipo", "presencia")).lower() != "ausencia":
            ev = _norm(e.get("evidencia", ""))
            # 2) Control anti-alucinación: la evidencia tiene que existir de verdad en la pantalla
            if len(ev) < 6 or ev not in todo_n:
                e["evidencia_verificada"] = False
                dudosos.append(f"{nombre}: la evidencia citada no aparece en la pantalla")
                continue
            e["evidencia_verificada"] = True
    if fallados:
        return {"resultado": "FALLA", "motivo": " | ".join(fallados)[:500], "metodo": metodo, "criterios_eval": evals}
    if dudosos:
        return {"resultado": "REVISAR", "motivo": " | ".join(dudosos)[:500], "metodo": metodo, "criterios_eval": evals}
    return {"resultado": "PASA", "motivo": f"{len(evals)}/{len(evals)} criterios verificados con evidencia. {str(j.get('motivo_general', ''))[:200]}",
            "metodo": metodo, "criterios_eval": evals}


class Progreso:
    """Publica reports/progreso.json en la rama 'qa-progreso' (API de GitHub) para que el panel lo muestre en vivo."""
    def __init__(self, total_rondas: int, total_casos: int, run_id: str):
        self.repo = os.environ.get("GITHUB_REPOSITORY", "")
        self.token = os.environ.get("GITHUB_TOKEN", "")
        self.rama = "qa-progreso"
        self.ultimo_envio = 0.0
        self.data = {"run_id": run_id, "estado": "en_curso", "inicio": datetime.now(TZ_AR).strftime("%d-%m-%Y %H:%M:%S"),
                     "total_rondas": total_rondas, "total_casos": total_casos, "ronda_actual": 0, "rondas": [], "mensaje": "Iniciando"}
        self.local = os.path.join(REPORTS_DIR, "progreso.json")
        self._asegurar_rama()

    def _gh(self, ruta, metodo="GET", cuerpo=None):
        return _http_json(f"https://api.github.com/repos/{self.repo}{ruta}", metodo, cuerpo,
                          {"Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json", "User-Agent": "qa-agent"})

    def _asegurar_rama(self):
        if not (self.repo and self.token):
            return
        st, _ = self._gh(f"/git/ref/heads/{self.rama}")
        if st == 200:
            return
        st, ref = self._gh("/git/ref/heads/main")
        if st == 200:
            self._gh("/git/refs", "POST", {"ref": f"refs/heads/{self.rama}", "sha": ref["object"]["sha"]})

    def publicar(self, forzar=False):
        self.data["actualizado"] = datetime.now(TZ_AR).strftime("%d-%m-%Y %H:%M:%S")
        with open(self.local, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=1, ensure_ascii=False)
        if not (self.repo and self.token) or (not forzar and time.time() - self.ultimo_envio < 8):
            return
        self.ultimo_envio = time.time()
        contenido = base64.b64encode(json.dumps(self.data, ensure_ascii=False, indent=1).encode("utf-8")).decode("ascii")
        for _ in range(2):
            st, cur = self._gh(f"/contents/progreso.json?ref={self.rama}")
            cuerpo = {"message": "qa: progreso", "content": contenido, "branch": self.rama}
            if st == 200 and cur.get("sha"):
                cuerpo["sha"] = cur["sha"]
            st2, _ = self._gh("/contents/progreso.json", "PUT", cuerpo)
            if st2 in (200, 201):
                return


def nivel_bloqueo(caso: dict) -> int:
    """v2.1: 0 = no bloquea nada. Mayor número = deja más cosas bloqueadas → se ejecuta más al final.
    Se puede forzar con "nivel_bloqueo" en el caso del spec."""
    if isinstance(caso.get("nivel_bloqueo"), int):
        return caso["nivel_bloqueo"]
    t = json.dumps(caso, ensure_ascii=False).lower()
    if re.search(r"verificaci[oó]n fallida|bloqueo de 30|respond[eé] mal|17-07-1976|segundo fallo", t):
        return 5   # bloquea al cliente 30 min: siempre último
    if re.search(r"inusual|antifraude|mismo monto|bloquea(r|n)? (las )?transferencias", t):
        return 4
    if re.search(r"\brobo\b|robaron|bloqueala|bloque[oa] por robo|tarjeta bloqueada", t):
        return 3
    if re.search(r"dar de baja|baja de|ejecutar al final", t):
        return 2
    return 0


def desbloquear_demo() -> None:
    """v2.1: después de un caso que bloquea, libera cliente, tarjetas, transferencias y alertas para el caso siguiente."""
    clave = os.environ.get("BYS_ADMIN_KEY", "").strip()
    if not clave:
        return
    for op in ["desbloquear", "desbloquear_transferencias"]:
        _http_json(BYS_API, "POST", {"accion": "admin", "clave": clave, "op": op})


def ejecutar_chat_qa():
    dir_capturas = os.path.join(REPORTS_DIR, CAPTURAS_SUBDIR)
    os.makedirs(dir_capturas, exist_ok=True)

    spec = cargar_spec(SPEC_FILE)
    url = obtener_url_demo(spec)
    email, clave, primer_nombre = obtener_credenciales(spec)
    # v2: solo los casos de chat (antes también corría los de voz por el chat)
    casos = [c for c in obtener_casos(spec) if str(c.get("canal", "chat")).lower() == "chat"]
    # v2.1: primero todo lo que no bloquea; al final los casos de bloqueo, de menor a mayor impacto (orden estable)
    casos = [c for _, c in sorted(enumerate(casos), key=lambda x: (nivel_bloqueo(x[1]), x[0]))]
    auto_login = os.environ.get("QA_AUTO_LOGIN", "true").lower() == "true"
    headless_mode = os.environ.get("QA_HEADLESS", "false").lower() == "true"
    rondas_raw = os.environ.get("QA_RONDAS", "1").strip()
    total_rondas = max(1, min(10, int(rondas_raw) if rondas_raw.isdigit() else 1))
    restaurar = os.environ.get("QA_RESTAURAR", "true").lower() == "true"

    timestamp = datetime.now(TZ_AR).strftime("%Y%m%d_%H%M%S")
    reporte_path = os.path.join(REPORTS_DIR, f"chat_qa_{timestamp}.json")
    latest_json = os.path.join(REPORTS_DIR, "latest_report.json")
    latest_png = os.path.join(REPORTS_DIR, "latest_capture.png")
    fallas_md = os.path.join(REPORTS_DIR, "fallas_para_claude.md")

    prog = Progreso(total_rondas, len(casos), os.environ.get("GITHUB_RUN_ID", timestamp))
    log = lambda m: print(f"[QA] {m}", flush=True)
    rondas = []
    saludo_res = None

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless_mode)

        def crear_contexto_y_abrir_chat(con_login: bool, espera_saludo: int = MAX_ESPERA_SALUDO):
            ctx = browser.new_context(viewport={"width": 1366, "height": 820})
            pg = ctx.new_page()
            pg.goto(url, wait_until="domcontentloaded", timeout=30000)
            pg.wait_for_timeout(1500)
            login_info = "Sin login"
            if con_login and auto_login:
                ok_login, msg_login = hacer_login_web(pg, email, clave, primer_nombre)
                login_info = msg_login if ok_login else f"ERROR_LOGIN: {msg_login}"
            texto_antes = pg.locator("body").inner_text()
            abrir_chat_si_corresponde(pg)
            saludo = esperar_respuesta_estable(pg, texto_antes, espera_saludo)
            saludo["sesion"] = login_info
            return ctx, pg, saludo

        for nro in range(1, total_rondas + 1):
            ronda = {"ronda": nro, "inicio": datetime.now(TZ_AR).strftime("%d-%m-%Y %H:%M:%S"), "restauracion": None,
                     "completados": 0, "total": len(casos), "pasaron": 0, "fallaron": 0, "revisar": 0, "errores": 0, "resultados": []}
            rondas.append(ronda)
            prog.data["ronda_actual"] = nro
            prog.data["rondas"] = [{k: v for k, v in r.items() if k != "resultados"} | {"fallas": [x["id"] for x in r["resultados"] if x["resultado"] != "PASA"]} for r in rondas]
            if restaurar:
                prog.data["mensaje"] = f"Ronda {nro}: restaurando la demo"
                prog.publicar(forzar=True)
                ronda["restauracion"] = restaurar_demo(log)
                log(f"Ronda {nro} restauración: {ronda['restauracion']}")
            ts_ronda = f"{timestamp}_r{nro}"

            for idx, caso in enumerate(casos):
                caso_id = caso.get("id") or f"CHAT-{idx + 1:02d}"
                categoria = caso.get("categoria") or ""
                requiere_login = bool(caso.get("requiere_login", False))
                mensaje_raw = caso.get("mensaje_usuario") or caso.get("mensaje") or ""
                pasos = extraer_pasos_prerrequisito(caso) + normalizar_pasos_mensaje(mensaje_raw)
                prog.data["mensaje"] = f"Ronda {nro}: ejecutando {caso_id} ({idx + 1}/{len(casos)})"
                prog.publicar()
                t0 = time.monotonic()
                res = {"id": caso_id, "ronda": nro, "categoria": categoria, "tipo": categoria or "Prueba de chat",
                       "mensaje_enviado": mensaje_raw, "resultado_esperado": caso.get("resultado_esperado", ""),
                       "criterios_exito": caso.get("criterios_exito", []), "pasos": [], "interrupcion": None}
                context = page = None
                try:
                    context, page, saludo = crear_contexto_y_abrir_chat(con_login=requiere_login)
                    if saludo_res is None:
                        saludo_res = saludo
                    res["sesion"] = saludo.get("sesion")
                    if requiere_login and auto_login and str(saludo.get("sesion", "")).startswith("ERROR_LOGIN"):
                        raise RuntimeError(saludo["sesion"])
                    if not buscar_input_chat(page):
                        abrir_chat_si_corresponde(page)
                    if not pasos:
                        raise RuntimeError("El caso no tiene mensajes enviables")
                    estado = "OK"
                    respuestas = []
                    inter_cfg = caso.get("interrupcion") if isinstance(caso.get("interrupcion"), dict) else None
                    for paso_idx, paso_texto in enumerate(pasos):
                        antes = page.locator("body").inner_text()
                        ok, motivo = enviar_texto(page, paso_texto)
                        if not ok:
                            estado = "ERROR_SIN_INPUT"
                            break
                        if paso_idx == 0 and inter_cfg:
                            # v2: acepta las claves del spec (espera_seg / mensaje) y las anteriores
                            pausa = float(inter_cfg.get("espera_seg", inter_cfg.get("espera_antes_de_interrumpir_seg", 2.0)))
                            msg_i = inter_cfg.get("mensaje", inter_cfg.get("mensaje_interrupcion", ""))
                            if msg_i:
                                time.sleep(pausa)
                                ok_i, mot_i = enviar_texto(page, msg_i)
                                res["interrupcion"] = {"mensaje": msg_i, "enviado_ok": ok_i}
                        esp = esperar_respuesta_estable(page, antes, MAX_ESPERA_SEGUNDOS)
                        nuevo = texto_nuevo(antes, page.locator("body").inner_text())
                        res["pasos"].append({"usuario": paso_texto, "eleonora": nuevo, "estado": esp["estado"], "tiempo_seg": esp["tiempo_seg"]})
                        respuestas.append(nuevo)
                        if esp["estado"] != "OK":
                            estado = esp["estado"]
                            break
                    res["estado"] = estado
                    res["respuesta_final"] = respuestas[-1] if respuestas else ""
                    ev = evaluar_caso(caso, estado, res["respuesta_final"], res["pasos"])
                except Exception as exc:
                    res["estado"] = "ERROR"
                    res["respuesta_final"] = ""
                    ev = {"resultado": "ERROR", "motivo": str(exc)[:300], "metodo": "tecnico"}
                res.update(ev)
                res["tiempo_total_seg"] = round(time.monotonic() - t0, 1)
                res["hora"] = datetime.now(TZ_AR).strftime("%H:%M:%S")
                if page is not None:
                    res["captura"] = guardar_captura_caso(page, ts_ronda, caso_id, dir_capturas)
                    try:
                        res["extracto_pantalla"] = page.locator("body").inner_text()[-1400:]
                    except Exception:
                        res["extracto_pantalla"] = ""
                try:
                    if context:
                        context.close()
                except Exception:
                    pass
                res["nivel_bloqueo"] = nivel_bloqueo(caso)
                if res["nivel_bloqueo"] > 0:
                    desbloquear_demo()   # v2.1: el caso siguiente arranca sin bloqueos
                ronda["resultados"].append(res)
                ronda["completados"] += 1
                ronda["pasaron"] += res["resultado"] == "PASA"
                ronda["fallaron"] += res["resultado"] == "FALLA"
                ronda["errores"] += res["resultado"] == "ERROR"
                ronda["revisar"] += res["resultado"] == "REVISAR"
                log(f"Ronda {nro} · {caso_id}: {res['resultado']} ({res['motivo'][:80]})")
                prog.data["rondas"] = [{k: v for k, v in r.items() if k != "resultados"} | {"fallas": [x["id"] for x in r["resultados"] if x["resultado"] != "PASA"]} for r in rondas]
                prog.publicar()
            ronda["fin"] = datetime.now(TZ_AR).strftime("%d-%m-%Y %H:%M:%S")
        browser.close()

    todos = [r for ro in rondas for r in ro["resultados"]]
    if todos and todos[-1].get("captura"):
        ultima_abs = os.path.abspath(os.path.join(REPORTS_DIR, todos[-1]["captura"].replace("./reports/", "")))
        if os.path.exists(ultima_abs):
            shutil.copyfile(ultima_abs, latest_png)
    no_ok = [r for r in todos if r["resultado"] != "PASA"]
    reporte = {
        "suite": "chat_qa", "version_agente": "2.6", "timestamp": timestamp, "estado_general": "ERROR" if no_ok else "OK",
        "url": url, "total_rondas": total_rondas, "casos_por_ronda": len(casos),
        "evaluacion": "juez_claude" if os.environ.get("ANTHROPIC_API_KEY") else ("juez_gemini" if os.environ.get("GEMINI_API_KEY") else "reglas"),
        "resumen": {"total": len(todos), "pasaron": sum(r["resultado"] == "PASA" for r in todos),
                    "fallaron": sum(r["resultado"] == "FALLA" for r in todos), "errores": sum(r["resultado"] == "ERROR" for r in todos),
                    "revisar": sum(r["resultado"] == "REVISAR" for r in todos)},
        "rondas": [{k: v for k, v in r.items() if k != "resultados"} for r in rondas],
        "saludo_inicial": saludo_res, "cantidad_casos": len(todos), "resultados": todos,
    }
    with open(reporte_path, "w", encoding="utf-8") as f:
        json.dump(reporte, f, indent=2, ensure_ascii=False)
    shutil.copyfile(reporte_path, latest_json)
    # Export para pegar en Claude
    lineas = [f"# Fallas del QA de Eleonora · {timestamp}", "",
              f"Rondas: {total_rondas} · Casos por ronda: {len(casos)} · Pasaron: {reporte['resumen']['pasaron']} · Fallaron: {reporte['resumen']['fallaron']} · A revisar: {reporte['resumen']['revisar']} · Errores: {reporte['resumen']['errores']}", ""]
    for r in no_ok:
        lineas += [f"## {r['id']} · ronda {r['ronda']} · {r['resultado']}", f"- Motivo: {r.get('motivo','')}",
                   *[f"  - {'✓' if c.get('cumple') and c.get('evidencia_verificada') is not False and not c.get('incierto') else ('?' if c.get('cumple') or c.get('incierto') else '✕')} {c.get('criterio','')}: {c.get('motivo','')}" for c in (r.get('criterios_eval') or [])],
                   f"- Mensaje: {r.get('mensaje_enviado','')}", f"- Esperado: {r.get('resultado_esperado','')}",
                   f"- Respuesta de Eleonora: {str(r.get('respuesta_final',''))[:800]}", f"- Hora: {r.get('hora','')} · Captura: {r.get('captura','')}", ""]
    with open(fallas_md, "w", encoding="utf-8") as f:
        f.write("\n".join(lineas))
    prog.data["estado"] = "terminado"
    prog.data["mensaje"] = f"Terminado: {reporte['resumen']['pasaron']} pasaron, {reporte['resumen']['fallaron']} fallaron, {reporte['resumen']['revisar']} a revisar, {reporte['resumen']['errores']} con error"
    prog.publicar(forzar=True)


if __name__ == "__main__":
    ejecutar_chat_qa()
