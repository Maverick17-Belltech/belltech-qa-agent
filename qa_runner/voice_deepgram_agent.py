import io
import json
import os
import shutil
import time
import wave
from datetime import datetime
from deepgram import DeepgramClient
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SPEC_FILE = os.path.join(BASE_DIR, "demo_spec.json")
REPORTS_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "reports"))
AUDIO_DIR = os.path.join(BASE_DIR, "audio_deepgram")

MAX_ESPERA_SEGUNDOS = 300
ESTABILIDAD_SEGUNDOS = 4.0
DEEPGRAM_TTS_MODEL = "aura-2-celeste-es"
SAMPLE_RATE = 24000


def cargar_spec(ruta: str) -> dict:
    with open(ruta, "r", encoding="utf-8") as f:
        return json.load(f)


def obtener_url_demo(spec: dict) -> str:
    if isinstance(spec.get("demo_url"), str) and spec["demo_url"].strip():
        return spec["demo_url"].strip()
    if isinstance(spec.get("demo"), dict) and isinstance(spec["demo"].get("url"), str):
        return spec["demo"]["url"].strip()
    return "https://maverick17-belltech.github.io/banco-belltech-demo/"


def obtener_boton_llamada(spec: dict) -> str:
    if isinstance(spec.get("voice_webrtc"), dict) and spec["voice_webrtc"].get("call_button_text_or_selector"):
        return spec["voice_webrtc"]["call_button_text_or_selector"]
    return "Llamar a Eleonora"


def generar_wav_deepgram(client: DeepgramClient, texto: str) -> bytes:
    response = client.speak.v1.audio.generate(
        text=texto,
        model=DEEPGRAM_TTS_MODEL,
        encoding="linear16",
        container="wav",
        sample_rate=SAMPLE_RATE,
    )
    return b"".join(response)


def extraer_pcm_de_wav(wav_bytes: bytes) -> bytes:
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        return wf.readframes(wf.getnframes())


def generar_silencio_pcm(segundos: float) -> bytes:
    num_muestras = int(SAMPLE_RATE * segundos)
    return b"\x00\x00" * num_muestras


def construir_pista_llamada_wav(api_key: str, salida_wav: str) -> list[dict]:
    os.makedirs(AUDIO_DIR, exist_ok=True)
    client = DeepgramClient(api_key=api_key)

    guion = [
        {
            "id": "V-01-CONSULTA",
            "silencio_previo_seg": 6.0,
            "texto": "Hola Eleonora, ¿cómo estás? Perdí mi tarjeta de crédito y necesito bloquearla.",
        },
        {
            "id": "V-02-RESPUESTA-Y-SEGURO",
            "silencio_previo_seg": 12.0,
            "texto": "Contame bien detallado cómo funcionan los seguros del banco y qué cubren.",
        },
        {
            "id": "V-03-INTERRUPCION",
            "silencio_previo_seg": 3.0,
            "texto": "Perdón que te interrumpa, mejor decime si me podés mandar la constancia por mail.",
        },
        {
            "id": "V-04-DESPEDIDA",
            "silencio_previo_seg": 12.0,
            "texto": "Perfecto Eleonora, muchas gracias por toda la ayuda. Chau, hasta luego.",
        },
    ]

    pcm_total = bytearray()
    detalle_turnos = []

    for paso in guion:
        silencio = float(paso["silencio_previo_seg"])
        pcm_total.extend(generar_silencio_pcm(silencio))

        wav_bytes = generar_wav_deepgram(client, paso["texto"])
        pcm_frase = extraer_pcm_de_wav(wav_bytes)
        duracion_frase = round(len(pcm_frase) / (SAMPLE_RATE * 2), 2)
        pcm_total.extend(pcm_frase)

        detalle_turnos.append({
            "id": paso["id"],
            "silencio_previo_seg": silencio,
            "duracion_audio_seg": duracion_frase,
            "texto": paso["texto"],
        })

    pcm_total.extend(generar_silencio_pcm(15.0))

    with wave.open(salida_wav, "wb") as wf_out:
        wf_out.setnchannels(1)
        wf_out.setsampwidth(2)
        wf_out.setframerate(SAMPLE_RATE)
        wf_out.writeframes(bytes(pcm_total))

    return detalle_turnos


def tiene_cronometro_llamada(texto: str) -> bool:
    for i in range(len(texto) - 4):
        if texto[i : i + 2].isdigit() and texto[i + 2] == ":" and texto[i + 3 : i + 5].isdigit():
            return True
    return False


def esperar_fin_llamada_o_timeout(page, max_seg: int = MAX_ESPERA_SEGUNDOS) -> dict:
    inicio = time.monotonic()
    ultimo_texto = ""
    ultimo_cambio = time.monotonic()
    vio_llamada_activa = False
    ultimo_extracto_valido = ""

    while True:
        ahora = time.monotonic()
        transcurrido = ahora - inicio

        if transcurrido >= max_seg:
            return {
                "estado": "ERROR_TIMEOUT_5MIN",
                "duracion_total_seg": round(transcurrido, 2),
                "extracto_pantalla": ultimo_extracto_valido,
            }

        try:
            if page.is_closed():
                return {
                    "estado": "CERRADA_MANUALMENTE",
                    "duracion_total_seg": round(transcurrido, 2),
                    "extracto_pantalla": ultimo_extracto_valido,
                }
            actual = page.locator("body").inner_text()
        except PlaywrightError:
            return {
                "estado": "CERRADA_MANUALMENTE",
                "duracion_total_seg": round(transcurrido, 2),
                "extracto_pantalla": ultimo_extracto_valido,
            }

        ultimo_extracto_valido = actual[-1800:]

        if actual != ultimo_texto:
            ultimo_texto = actual
            ultimo_cambio = ahora

        if tiene_cronometro_llamada(actual):
            vio_llamada_activa = True

        if vio_llamada_activa and not tiene_cronometro_llamada(actual) and (ahora - ultimo_cambio) >= ESTABILIDAD_SEGUNDOS:
            return {
                "estado": "LLAMADA_CORTADA_OK",
                "duracion_total_seg": round(transcurrido, 2),
                "extracto_pantalla": ultimo_extracto_valido,
            }

        time.sleep(0.5)


def ejecutar_voz_deepgram():
    os.makedirs(REPORTS_DIR, exist_ok=True)
    spec = cargar_spec(SPEC_FILE)
    url = obtener_url_demo(spec)
    btn_llamar_texto = obtener_boton_llamada(spec)
    headless_mode = os.environ.get("QA_HEADLESS", "false").lower() == "true"

    api_key = os.environ.get("DEEPGRAM_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Falta DEEPGRAM_API_KEY en las variables de entorno / Secrets.")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    wav_llamada = os.path.abspath(os.path.join(AUDIO_DIR, f"llamada_completa_{timestamp}.wav"))
    reporte_path = os.path.join(REPORTS_DIR, f"voice_deepgram_{timestamp}.json")
    captura_final = os.path.join(REPORTS_DIR, f"voice_deepgram_{timestamp}.png")
    latest_json = os.path.join(REPORTS_DIR, "latest_report.json")
    latest_png = os.path.join(REPORTS_DIR, "latest_capture.png")

    guion_generado = construir_pista_llamada_wav(api_key, wav_llamada)

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=headless_mode,
            args=[
                "--use-fake-device-for-media-stream",
                "--use-fake-ui-for-media-stream",
                f"--use-file-for-fake-audio-capture={wav_llamada}",
            ],
        )
        context = browser.new_context(
            permissions=["microphone", "camera"],
            viewport={"width": 1366, "height": 820},
        )
        page = context.new_page()

        page.goto(url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(2500)

        page.get_by_text(btn_llamar_texto, exact=False).first.click()
        resultado_llamada = esperar_fin_llamada_o_timeout(page, MAX_ESPERA_SEGUNDOS)

        try:
            if not page.is_closed():
                page.screenshot(path=captura_final, full_page=True)
                shutil.copyfile(captura_final, latest_png)
        except PlaywrightError:
            pass

        reporte = {
            "suite": "voice_qa",
            "timestamp": timestamp,
            "estado_general": "OK" if resultado_llamada["estado"] == "LLAMADA_CORTADA_OK" else "ERROR",
            "url": url,
            "tts_provider": "Deepgram",
            "tts_model": DEEPGRAM_TTS_MODEL,
            "guion_turnos": guion_generado,
            "resultado": resultado_llamada,
            "captura_relativa": "../reports/latest_capture.png",
        }

        with open(reporte_path, "w", encoding="utf-8") as f:
            json.dump(reporte, f, indent=2, ensure_ascii=False)
        shutil.copyfile(reporte_path, latest_json)

        try:
            browser.close()
        except PlaywrightError:
            pass


if __name__ == "__main__":
    ejecutar_voz_deepgram()
