import json
import os
import re
import shutil
import time
from datetime import datetime
from playwright.sync_api import sync_playwright

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SPEC_FILE = os.path.join(BASE_DIR, "demo_spec.json")
REPORTS_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "reports"))
CAPTURAS_SUBDIR = "capturas"

MAX_ESPERA_SEGUNDOS = 45
MAX_ESPERA_SALUDO = 15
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


def ejecutar_chat_qa():
    dir_capturas = os.path.join(REPORTS_DIR, CAPTURAS_SUBDIR)
    os.makedirs(dir_capturas, exist_ok=True)

    spec = cargar_spec(SPEC_FILE)
    url = obtener_url_demo(spec)
    email, clave, primer_nombre = obtener_credenciales(spec)
    casos = obtener_casos(spec)
    auto_login = os.environ.get("QA_AUTO_LOGIN", "true").lower() == "true"
    headless_mode = os.environ.get("QA_HEADLESS", "false").lower() == "true"

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    reporte_path = os.path.join(REPORTS_DIR, f"chat_qa_{timestamp}.json")
    latest_json = os.path.join(REPORTS_DIR, "latest_report.json")
    latest_png = os.path.join(REPORTS_DIR, "latest_capture.png")

    resultados = []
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

        context, page, saludo_res = crear_contexto_y_abrir_chat(con_login=False)
        estado_actual_login = False

        for idx, caso in enumerate(casos):
            caso_id = caso.get("id") or f"CHAT-{idx + 1:02d}"
            categoria = caso.get("categoria") or ""
            tipo = caso.get("tipo") or categoria or "Prueba de chat"
            requiere_login = bool(caso.get("requiere_login", False))
            mensaje_raw = caso.get("mensaje_usuario") or caso.get("mensaje") or ""

            pasos_previos = extraer_pasos_prerrequisito(caso)
            pasos_principales = normalizar_pasos_mensaje(mensaje_raw)
            pasos = pasos_previos + pasos_principales

            if requiere_login != estado_actual_login:
                try:
                    context.close()
                except Exception:
                    pass
                context, page, _ = crear_contexto_y_abrir_chat(con_login=requiere_login)
                estado_actual_login = requiere_login

            if requiere_login and auto_login:
                ok_login, msg_login = hacer_login_web(page, email, clave, primer_nombre)
                if not ok_login:
                    captura_rel = guardar_captura_caso(page, timestamp, caso_id, dir_capturas)
                    resultados.append({
                        "id": caso_id,
                        "tipo": tipo,
                        "mensaje_enviado": mensaje_raw,
                        "enviado_ok": False,
                        "estado": "ERROR_LOGIN",
                        "motivo": msg_login,
                        "captura": captura_rel,
                        "extracto_pantalla": page.locator("body").inner_text()[-1400:],
                    })
                    continue

            if not buscar_input_chat(page):
                abrir_chat_si_corresponde(page)

            if not pasos:
                captura_rel = guardar_captura_caso(page, timestamp, caso_id, dir_capturas)
                resultados.append({
                    "id": caso_id,
                    "tipo": tipo,
                    "mensaje_enviado": mensaje_raw,
                    "enviado_ok": False,
                    "estado": "ERROR_SIN_MENSAJE",
                    "motivo": "No se encontraron mensajes enviables en el caso",
                    "captura": captura_rel,
                    "extracto_pantalla": page.locator("body").inner_text()[-1400:],
                })
                continue

            ultimo_espera = None
            ultimo_motivo = ""
            enviado_global = True
            interrupcion_info = None

            for paso_idx, paso_texto in enumerate(pasos):
                texto_antes = page.locator("body").inner_text()
                enviado_ok, motivo = enviar_texto(page, paso_texto)
                ultimo_motivo = motivo

                if not enviado_ok:
                    enviado_global = False
                    ultimo_espera = {
                        "estado": "ERROR_SIN_INPUT",
                        "tiempo_seg": 0,
                        "extracto_pantalla": page.locator("body").inner_text()[-1400:],
                    }
                    break

                interrupcion_cfg = caso.get("interrupcion")
                if paso_idx == 0 and isinstance(interrupcion_cfg, dict):
                    pausa_inter = float(interrupcion_cfg.get("espera_antes_de_interrumpir_seg", 2.0))
                    msg_inter = interrupcion_cfg.get("mensaje_interrupcion", "")
                    time.sleep(pausa_inter)
                    int_ok, int_motivo = enviar_texto(page, msg_inter)
                    interrupcion_info = {
                        "mensaje_interrupcion": msg_inter,
                        "enviado_ok": int_ok,
                        "motivo": int_motivo,
                    }

                ultimo_espera = esperar_respuesta_estable(page, texto_antes, MAX_ESPERA_SEGUNDOS)
                if ultimo_espera["estado"] != "OK":
                    break

            captura_rel = guardar_captura_caso(page, timestamp, caso_id, dir_capturas)

            resultados.append({
                "id": caso_id,
                "tipo": tipo,
                "mensaje_enviado": mensaje_raw,
                "enviado_ok": enviado_global,
                "motivo": ultimo_motivo,
                "interrupcion": interrupcion_info,
                "estado": (ultimo_espera or {}).get("estado", "ERROR"),
                "tiempo_respuesta_seg": (ultimo_espera or {}).get("tiempo_seg"),
                "captura": captura_rel,
                "extracto_pantalla": (ultimo_espera or {}).get("extracto_pantalla", ""),
            })

        ultima_captura_rel = resultados[-1]["captura"] if resultados else ""
        if ultima_captura_rel:
            ultima_abs = os.path.abspath(os.path.join(REPORTS_DIR, ultima_captura_rel.replace("./reports/", "")))
            if os.path.exists(ultima_abs):
                shutil.copyfile(ultima_abs, latest_png)

        try:
            context.close()
        except Exception:
            pass
        browser.close()

    errores = [r for r in resultados if r["estado"] != "OK"]
    reporte = {
        "suite": "chat_qa",
        "timestamp": timestamp,
        "estado_general": "ERROR" if errores else "OK",
        "url": url,
        "max_espera_segundos": MAX_ESPERA_SEGUNDOS,
        "saludo_inicial": saludo_res,
        "cantidad_casos": len(resultados),
        "resultados": resultados,
    }

    with open(reporte_path, "w", encoding="utf-8") as f:
        json.dump(reporte, f, indent=2, ensure_ascii=False)
    shutil.copyfile(reporte_path, latest_json)


if __name__ == "__main__":
    ejecutar_chat_qa()
