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
SOURCES = [BASE + FOLDER, PAGE_URL]
# Nombres probables del acta de méritos, se comprueban directamente por si el listado falla
CANDIDATES = [
    "ActaMeritsProvisional.pdf",
    "ActaMeritsDefinitiva.pdf",
    "ActaMerits.pdf",
    "ActaFinalFaseConcurs.pdf",
]
STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state.json")
FILE_RE = re.compile(re.escape(FOLDER) + r"([^\"'&<>\s?#/]+\.[A-Za-z0-9]{2,5})", re.I)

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
    found = set()
    reached = False
    for url in SOURCES:
        r = get(url)
        if r is None or r.status_code != 200:
            print(f"[aviso] {url} -> {getattr(r, 'status_code', 'sin respuesta')}")
            continue
        reached = True
        html = urllib.parse.unquote(r.text)
        for m in FILE_RE.finditer(html):
            found.add(m.group(1))
    for name in CANDIDATES:
        r = get(BASE + FOLDER + name, stream=True)
        if r is not None:
            ctype = r.headers.get("Content-Type", "")
            if r.status_code == 200 and "html" not in ctype.lower():
                found.add(name)
                reached = True
            r.close()
    return found, reached


def send_mail(subject, body, attachments=()):
    user = os.environ["SMTP_USER"]
    pwd = os.environ["SMTP_PASS"]
    to = [x.strip() for x in os.environ.get("MAIL_TO", user).split(",") if x.strip()]
    host = os.environ.get("SMTP_HOST", "smtp.gmail.com")
    port = int(os.environ.get("SMTP_PORT", "465"))

    msg = EmailMessage()
    msg["From"] = user
    msg["To"] = ", ".join(to)
    msg["Subject"] = subject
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
    print(f"[info] Archivos encontrados ({len(files)}): {sorted(files)}")

    if not reached:
        print("[aviso] La web no respondió en este intento; se reintentará en la próxima ejecución.")
        return 0
    if not files:
        print("[error] La web respondió pero no se encontró ningún archivo. Puede haber cambiado su estructura.")
        return 1  # el fallo hace que GitHub te avise por correo

    first_run = not os.path.exists(STATE_FILE)
    old = set()
    if not first_run:
        with open(STATE_FILE, encoding="utf-8") as f:
            old = set(json.load(f).get("files", []))

    new = sorted(files - old)

    if first_run:
        send_mail(
            "✅ Vigilancia activada – Tribunal AL A2",
            "La vigilancia está funcionando. Te avisaré en cuanto aparezca un documento nuevo.\n\n"
            "Documentos publicados ahora mismo:\n- " + "\n- ".join(sorted(files))
            + f"\n\nPágina: {PAGE_URL}",
        )
    elif new:
        attachments = []
        for name in new:
            url = BASE + FOLDER + urllib.parse.quote(name)
            r = get(url)
            if r is not None and r.status_code == 200 and name.lower().endswith(".pdf"):
                attachments.append((name, r.content))
        send_mail(
            "🔔 NUEVO documento en el Tribunal AL A2: " + ", ".join(new),
            "Se ha publicado:\n- "
            + "\n- ".join(f"{n}\n  {BASE + FOLDER + urllib.parse.quote(n)}" for n in new)
            + f"\n\nPágina del tribunal: {PAGE_URL}\n\n(Los PDF van adjuntos si se han podido descargar.)",
            attachments,
        )
    else:
        print("[info] Sin cambios.")

    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump({"files": sorted(files | old)}, f, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
