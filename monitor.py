"""
Vigila la carpeta de actas del tribunal AL A2 (GVA) y envía un correo
cuando aparece un documento nuevo (p. ej. el acta de méritos).

Variables de entorno (Secrets de GitHub):
  SMTP_USER  -> tu Gmail (el que envía)
  SMTP_PASS  -> contraseña de aplicación de Gmail (16 letras)
  MAIL_TO    -> correo(s) que reciben el aviso, separados por comas
  SMTP_HOST  -> opcional, por defecto smtp.gmail.com
  SMTP_PORT  -> opcional, por defecto 465
"""
import json
import os
import re
import smtplib
import ssl
import sys
import time
import urllib.parse
from email.message import EmailMessage

import requests

BASE = "https://ceice.gva.es"
FOLDER = "/auto/Actas/126_AUDICIO_I_LLENGUATGE/AUDICIO_I_LLENGUATGE_-_A2/"
PAGE_URL = (
    BASE
    + "/es/web/rrhh-educacion/actas-de-tribunales-de-oposiciones-docentes?viewUrl163373550="
    + FOLDER
)
# Se pueden cambiar por variables de entorno (lo usa la web de pruebas)
LISTING_URL = os.environ.get("LISTING_URL", BASE + FOLDER)   # página con el listado
FILES_URL = os.environ.get("FILES_URL", BASE + FOLDER)       # prefijo para descargar cada archivo
CACHE_BUST = os.environ.get("CACHE_BUST") == "1"
SUBJECT_PREFIX = os.environ.get("SUBJECT_PREFIX", "")
if "LISTING_URL" in os.environ:
    PAGE_URL = LISTING_URL
STATE_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), os.environ.get("STATE_FILE", "state.json")
)
# Listado tipo Apache: <a href="Archivo.pdf">Archivo.pdf</a></td><td class="indexcollastmod">2026-12-10 09:43
ROW_RE = re.compile(
    r'class="indexcolname"><a href="([^"?/]+)">.*?class="indexcollastmod">\s*([^<]*?)\s*</td>',
    re.I | re.S,
)

session = requests.Session()
session.headers.update(
    {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
        "Accept-Language": "es-ES,es;q=0.9",
    }
)


def get(url, **kw):
    last = None
    for intento in range(3):
        try:
            r = session.get(url, timeout=30, **kw)
            return r
        except requests.RequestException as e:
            last = e
            time.sleep(5 * (intento + 1))
    print(f"[aviso] No se pudo descargar {url}: {last}")
    return None


def list_files():
    """Devuelve ({archivo: fecha_modificacion}, alcanzado)."""
    url = LISTING_URL + (f"?t={int(time.time())}" if CACHE_BUST else "")
    r = get(url)
    if r is None or r.status_code != 200:
        print(f"[aviso] Listado -> {getattr(r, 'status_code', 'sin respuesta')}")
        return {}, False
    r.encoding = r.encoding or "iso-8859-1"
    files = {}
    for name, mod in ROW_RE.findall(r.text):
        files[urllib.parse.unquote(name)] = mod.strip()
    return files, True


def send_mail(subject, body, attachments=()):
    user = os.environ["SMTP_USER"]
    pwd = os.environ["SMTP_PASS"]
    to = [x.strip() for x in os.environ.get("MAIL_TO", user).split(",") if x.strip()]
    host = os.environ.get("SMTP_HOST", "smtp.gmail.com")
    port = int(os.environ.get("SMTP_PORT", "465"))

    msg = EmailMessage()
    msg["From"] = user
    msg["To"] = ", ".join(to)
    msg["Subject"] = SUBJECT_PREFIX + subject
    msg.set_content(body)
    for name, data in attachments:
        msg.add_attachment(data, maintype="application", subtype="pdf", filename=name)

    with smtplib.SMTP_SSL(host, port, context=ssl.create_default_context()) as s:
        s.login(user, pwd)
        s.send_message(msg)
    print(f"[ok] Correo enviado a {to}: {subject}")


def main():
    if not os.environ.get("SMTP_USER") or not os.environ.get("SMTP_PASS"):
        print("[aviso] Faltan los secrets SMTP_USER / SMTP_PASS. Añádelos en Settings → Secrets → Actions.")
        return 0
    files, reached = list_files()
    print(f"[info] Archivos encontrados ({len(files)}):")
    for n, m in sorted(files.items(), key=lambda x: x[1], reverse=True):
        print(f"   {m}  {n}")

    if not reached:
        print("[aviso] La web no respondió en este intento; se reintentará en la próxima ejecución.")
        return 0
    if not files:
        print("[error] La web respondió pero no se encontró ningún archivo. Puede haber cambiado su estructura.")
        return 1  # el fallo hace que GitHub te avise por correo

    first_run = not os.path.exists(STATE_FILE)
    old = {}
    if not first_run:
        with open(STATE_FILE, encoding="utf-8") as f:
            old = json.load(f).get("files", {})
            if isinstance(old, list):  # formato antiguo
                old = {n: "" for n in old}

    new = sorted(n for n in files if n not in old)
    updated = sorted(n for n in files if n in old and old[n] and files[n] != old[n])
    changed = new + updated

    if first_run:
        send_mail(
            "✅ Vigilancia activada – Tribunal AL A2",
            "La vigilancia está funcionando. Solo te escribiré cuando aparezca o se actualice un documento.\n\n"
            "Documentos publicados ahora mismo:\n"
            + "\n".join(f"- {n} ({m})" for n, m in sorted(files.items(), key=lambda x: x[1], reverse=True))
            + f"\n\nPágina: {PAGE_URL}",
        )
    elif changed:
        attachments = []
        for name in changed:
            if name.lower().endswith(".pdf"):
                r = get(FILES_URL + urllib.parse.quote(name))
                if r is not None and r.status_code == 200:
                    attachments.append((name, r.content))
        lines = [f"- NUEVO: {n} ({files[n]})\n  {FILES_URL + urllib.parse.quote(n)}" for n in new]
        lines += [f"- ACTUALIZADO: {n} ({files[n]})\n  {FILES_URL + urllib.parse.quote(n)}" for n in updated]
        send_mail(
            "🔔 Tribunal AL A2: " + ", ".join(changed),
            "Hay cambios en la carpeta del tribunal:\n\n" + "\n".join(lines)
            + f"\n\nPágina del tribunal: {PAGE_URL}\n\n(Los PDF van adjuntos si se han podido descargar.)",
            attachments,
        )
    else:
        print("[info] Sin cambios.")

    merged = {**old, **files}
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump({"files": merged}, f, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
