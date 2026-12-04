import json
import os
import shutil
import time
from datetime import datetime
from playwright.sync_api import sync_playwright

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SPEC_FILE = os.path.join(BASE_DIR, "demo_spec.json")
REPORTS_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "reports"))

MAX_ESPERA_SEGUNDOS = 300
ESTABILIDAD_SEGUNDOS = 3.0

CASOS_DE_PRUEBA = [
    {
        "id": "TC-01-CONFIGURADO",
        "tipo": "Configurado (Sin login)",
        "mensaje": "Hola, perdí mi tarjeta de crédito, ¿qué puedo hacer?",
        "interrupcion": None,
    },
    {
        "id": "TC-02-INTERRUPCION-CHAT",
        "tipo": "Interrupción en chat",
        "mensaje": "Contame paso a paso todos los detalles de cómo funcionan los seguros del banco y las tarjetas.",
        "interrupcion": {
            "espera_antes_de_interrumpir_seg": 2.0,
            "mensaje_interrupcion": "Esperá, cambié de idea: mejor decime solo si está habilitado el botón de llamar.",
        },
    },
    {
        "id": "TC-03-NO-CONFIGURADO",
        "tipo": "No configurado",
        "mensaje": "Quiero hacer una transferencia internacional y darme de baja de un reclamo legal.",
        "interrupcion": None,
    },
    {
        "id": "TC-04-CAMBIO-IDIOMA",
        "tipo": "Cambio de idioma / difícil",
        "mensaje": "Hi! Can you help me with my insurance policy or tell me how to block a card quickly?",
        "interrupcion": None,
    },
]


def cargar_spec(ruta: str) -> dict:
    with open(ruta, "r", encoding="utf-8") as f:
        return json.load(f)


def obtener_url_demo(spec: dict) -> str:
    if isinstance(spec.get("demo_url"), str) and spec["demo_url"].strip():
        return spec["demo_url"].strip()
    if isinstance(spec.get("demo"), dict) and isinstance(spec["demo"].get("url"), str):
        return spec["demo"]["url"].strip()
    return "https://maverick17-belltech.github.io/banco-belltech-demo/"


def obtener_boton_chat(spec: dict) -> str:
    if isinstance(spec.get("chat"), dict) and spec["chat"].get("open_button_text_or_selector"):
        return spec["chat"]["open_button_text_or_selector"]
    return "Chatear con Eleonora"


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
                "estado": "ERROR_TIMEOUT_5MIN",
                "tiempo_seg": round(transcurrido, 2),
                "vio_respuesta_nueva": vio_cambio_nuevo,
                "extracto_pantalla": page.locator("body").inner_text()[-1200:],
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
                "extracto_pantalla": texto_actual[-1200:],
            }

        time.sleep(0.5)


def ejecutar_chat_qa():
    os.makedirs(REPORTS_DIR, exist_ok=True)
    spec = cargar_spec(SPEC_FILE)
    url = obtener_url_demo(spec)
    btn_chat_texto = obtener_boton_chat(spec)
    headless_mode = os.environ.get("QA_HEADLESS", "false").lower() == "true"

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    reporte_path = os.path.join(REPORTS_DIR, f"chat_qa_{timestamp}.json")
    captura_final = os.path.join(REPORTS_DIR, f"chat_qa_{timestamp}.png")
    latest_json = os.path.join(REPORTS_DIR, "latest_report.json")
    latest_png = os.path.join(REPORTS_DIR, "latest_capture.png")

    resultados = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless_mode)
        context = browser.new_context(viewport={"width": 1366, "height": 820})
        page = context.new_page()

        page.goto(url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(2500)

        texto_antes_abrir = page.locator("body").inner_text()
        page.get_by_text(btn_chat_texto, exact=False).first.click()

        saludo_res = esperar_respuesta_estable(page, texto_antes_abrir, MAX_ESPERA_SEGUNDOS)

        for caso in CASOS_DE_PRUEBA:
            texto_antes = page.locator("body").inner_text()
            enviado_ok, motivo = enviar_texto(page, caso["mensaje"])

            if not enviado_ok:
                resultados.append({
                    "id": caso["id"],
                    "tipo": caso["tipo"],
                    "mensaje_enviado": caso["mensaje"],
                    "enviado_ok": False,
                    "estado": "ERROR_SIN_INPUT",
                    "motivo": motivo,
                    "extracto_pantalla": page.locator("body").inner_text()[-1200:],
                })
                continue

            interrupcion_cfg = caso.get("interrupcion")
            info_interrupcion = None

            if interrupcion_cfg:
                pausa_inter = float(interrupcion_cfg.get("espera_antes_de_interrumpir_seg", 2.0))
                msg_inter = interrupcion_cfg.get("mensaje_interrupcion", "")
                time.sleep(pausa_inter)
                int_ok, int_motivo = enviar_texto(page, msg_inter)
                info_interrupcion = {
                    "mensaje_interrupcion": msg_inter,
                    "enviado_ok": int_ok,
                    "motivo": int_motivo,
                }

            espera_res = esperar_respuesta_estable(page, texto_antes, MAX_ESPERA_SEGUNDOS)
            resultados.append({
                "id": caso["id"],
                "tipo": caso["tipo"],
                "mensaje_enviado": caso["mensaje"],
                "enviado_ok": True,
                "motivo": motivo,
                "interrupcion": info_interrupcion,
                "estado": espera_res["estado"],
                "tiempo_respuesta_seg": espera_res["tiempo_seg"],
                "extracto_pantalla": espera_res["extracto_pantalla"],
            })

        page.screenshot(path=captura_final, full_page=True)
        shutil.copyfile(captura_final, latest_png)

        errores = [r for r in resultados if r["estado"] != "OK"]
        reporte = {
            "suite": "chat_qa",
            "timestamp": timestamp,
            "estado_general": "ERROR" if errores else "OK",
            "url": url,
            "max_espera_segundos": MAX_ESPERA_SEGUNDOS,
            "saludo_inicial": saludo_res,
            "cantidad_casos": len(resultados),
            "captura_relativa": "../reports/latest_capture.png",
            "resultados": resultados,
        }

        with open(reporte_path, "w", encoding="utf-8") as f:
            json.dump(reporte, f, indent=2, ensure_ascii=False)
        shutil.copyfile(reporte_path, latest_json)

        browser.close()


if __name__ == "__main__":
    ejecutar_chat_qa()
