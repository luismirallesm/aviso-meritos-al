# Aviso méritos AL A2

Cada día de 8:00 a 14:00 (hora de Madrid), cada 5 minutos, GitHub Actions revisa la carpeta de actas del tribunal de Audición y Lenguaje A2 (GVA) y envía un correo cuando aparece un documento nuevo (con el PDF adjunto).

Secrets necesarios (Settings → Secrets and variables → Actions): `SMTP_USER`, `SMTP_PASS` (contraseña de aplicación de Gmail), `MAIL_TO`.

Prueba manual: Actions → "Aviso méritos AL A2" → Run workflow.
