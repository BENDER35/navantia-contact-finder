#!/usr/bin/env python3
"""
sos_email.py - Opción SOS para todos los paquetes paginas_amarillas_*.

Prepara (y opcionalmente envía) una solicitud genérica de ayuda (SOS)
a 5 contactos al azar del script, 2 de ellos fijos:
  - almu_vip@hotmail.com
  - almudenadoncelilustradora@outlook.com  (Almudena Fernández Doncel)

Fuentes de destinatarios (--sos-source):
  script      Contactos del propio paquete (CSV/JSON/Python/Java/C# del directorio)
  thunderbird Libreta de direcciones de Thunderbird (abook*.sqlite)
  cuentas     Direcciones de las cuentas configuradas en Thunderbird
              (identidades Gmail/Yahoo/iCloud y Outlook/Hotmail/Live)
  outlook     Direcciones Outlook/Hotmail/Live: cuentas configuradas en
              Thunderbird (en Linux las cuentas Microsoft llegan vía
              Thunderbird/Office365; no hay perfil local de Outlook de
              escritorio en esta máquina) + contactos de la libreta con
              esos dominios
  temporal    Direcciones temporales: del fichero --sos-extras, o de
              ./correos_temporales.txt (raíz del paquete, cwd o ~/Descargas)
              si existe; si no hay fichero válido, contactos de la libreta
              de Thunderbird en dominios temporales conocidos
              (yopmail, guerrillamail, mailinator, tempmail, ...)
  mixed       script + thunderbird + outlook + cuentas

Remitente (--sos-from):
  thunderbird Identidad por defecto de Thunderbird (prefs.js)
  outlook     Primera identidad Outlook/Hotmail configurada en Thunderbird
  yo          Rodrigo Caballero <grandrodri3@gmail.com>
  temporal    Dirección temporal indicada con --sos-from-addr (solo cabecera;
              el envío real sigue necesitando SMTP/Thunderbird)

Envío (--sos-via):
  dry-run     (defecto) Solo prepara .eml + manifiesto. No envía nada.
  thunderbird Prepara .eml + generar_sos_thunderbird.sh (abre Thunderbird -compose;
              tú pulsas Enviar). Con --sos-open-thunderbird los abre directamente.
  smtp        Intenta SMTP directo (puerto 465 SSL / 587 STARTTLS) usando la
              contraseña de aplicación de la variable de entorno
              SOS_SMTP_PASSWORD. OJO: las cuentas Gmail/Outlook de Thunderbird
              usan OAuth2 (authMethod 10), por lo que SMTP con contraseña solo
              funcionará si tienes contraseña de aplicación; si no, usa
              --sos-via thunderbird.

Uso:
  python3 sos_email.py --sos
  python3 sos_email.py --sos --sos-num 5 --sos-seed 42 --sos-source script
  python3 sos_email.py --sos --sos-num 7 --sos-combined   # 1 correo con los 7 en Para (2 fijos + 5 al azar)
  python3 sos_email.py --sos --sos-source thunderbird --sos-from outlook
  python3 sos_email.py --sos --sos-source temporal --sos-extras temporales.txt
  python3 sos_email.py --list-accounts
  # desde un script Python ya parcheado:
  python3 carrefour_search.py --sos
  python3 alimerka_search.py --sos --sos-via thunderbird

Salida (en ./sos_out/<fecha>/ dentro de la carpeta del paquete):
  mensajes/*.eml, manifest.json, manifest.csv, destinatarios.txt,
  generar_sos_thunderbird.sh

Si crees que una persona puede estar en peligro inmediato, llama al 112
o al 091: el correo electrónico no es un canal de emergencia.
"""

import argparse
import csv
import json
import os
import random
import re
import shutil
import smtplib
import sqlite3
import subprocess
import sys
import tempfile
import urllib.parse
from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import format_datetime, make_msgid
from pathlib import Path

# --------------------------------------------------------------------------
# Datos aportados por el usuario (Rodrigo Caballero)
# --------------------------------------------------------------------------
YO_NOMBRE = "Rodrigo Caballero"
YO_EMAIL = "grandrodri3@gmail.com"
YO_TLF = "628861869"

FAMILIAR_NOMBRE = "Lucía Alvarez"
FAMILIAR_EMAIL = "alvarezrodriguezlucia3@gmail.com"
FAMILIAR_TLF = "630557068"

ENTREVISTADORA_NOMBRE = "Almudena Fernández Doncel"
ENTREVISTADORA_TLF = "657243223"  # teléfono asociado a almu_vip@hotmail.com (Safti)
EMPLEO_ANTERIOR = "Safti (venta de pisos)"

FIXED_RECIPIENTS = [
    "almu_vip@hotmail.com",
    "almudenadoncelilustradora@outlook.com",
]

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
SKIP_DIRS = {".git", "bin", "obj", "dist", "build", "node_modules", "sos_out", "__pycache__"}
SKIP_SUFFIXES = {".zip", ".class", ".dll", ".exe", ".jar", ".png", ".jpg", ".jpeg",
                 ".gif", ".pdf", ".iso", ".deb", ".mp4", ".mp3", ".sqlite", ".db"}
TEXT_SUFFIXES = {".py", ".java", ".cs", ".txt", ".md", ".csv", ".json", ".xml", ".properties", ".sh", ".bat", ".yml", ".yaml"}
BAD_LOCALPARTS = ("noreply", "no-reply", "donotreply", "do-not-reply", "mailer-daemon", "postmaster")
BAD_LOCALPARTS_EXACT = {"git", "mirror", "example", "ejemplo", "test", "demo", "sample"}
BAD_DOMAINS = ("example.com", "example.org", "test.invalid", "localhost", "protected", "domain.com")
OUTLOOK_DOMAINS = ("outlook.com", "outlook.es", "hotmail.com", "hotmail.es", "live.com",
                   "live.es", "msn.com", "windowslive.com")
TEMPORAL_DOMAINS = ("yopmail.com", "yopmail.net", "guerrillamail.com", "guerrillamail.info",
                    "mailinator.com", "tempmail.com", "temp-mail.org", "10minutemail.com",
                    "throwaway.email", "trashmail.com", "getnada.com", "maildrop.cc",
                    "dispostable.com", "fakeinbox.com", "mintemail.com", "emailondeck.com")
DEFAULT_TEMPORAL_NAMES = ("correos_temporales.txt",)

ASUNTO = ("SOS - Solicitud de ayuda: propuesta de trabajo oculta "
          "(Comunidad de Madrid), contacto con la entrevistadora "
          "y comprobación del bienestar de un familiar")


def _norm_email(e):
    return (e or "").strip().strip(",;\"'<>").lower()


def valid_recipient(e):
    e = _norm_email(e)
    if not EMAIL_RE.fullmatch(e):
        return False
    local, _, domain = e.partition("@")
    if any(local.startswith(b) for b in BAD_LOCALPARTS) or local in BAD_LOCALPARTS_EXACT:
        return False
    if (domain in BAD_DOMAINS or domain.endswith(".png") or "protected" in domain
            or "noreply" in domain or local.startswith("mirror")
            or domain.endswith((".invalid", ".test", ".example", ".local"))
            or domain in ("github.com", "gitlab.com", "bitbucket.org")):
        return False
    return True


def extract_emails(text):
    return [_norm_email(x) for x in EMAIL_RE.findall(text or "")]


# --------------------------------------------------------------------------
# Thunderbird: cuentas (identidades + SMTP) y libreta de direcciones
# --------------------------------------------------------------------------
def thunderbird_profiles():
    home = Path.home()
    candidates = [
        home / "snap/thunderbird/common/.thunderbird",
        home / ".thunderbird",
        home / ".mozilla-thunderbird",
    ]
    profiles = []
    for base in candidates:
        if base.is_dir():
            profiles.extend(sorted(p for p in base.iterdir() if p.is_dir()))
    return profiles


def _parse_prefs(prefs_path):
    """Devuelve dict {identidad/smtp: {campo: valor}} desde prefs.js (sin contraseñas)."""
    identities, smtps = {}, {}
    default_account = None
    try:
        text = prefs_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return identities, smtps, default_account, {}
    pat = re.compile(r'user_pref\("([^"]+)",\s*(.*?)\);')
    generic = {}
    for key, raw in pat.findall(text):
        val = raw.strip()
        if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
            val = val[1:-1].replace('\\"', '"')
        generic[key] = val
    account_identities = {}
    for key, val in list(generic.items()):
        m = re.match(r"mail\.identity\.(id\d+)\.(useremail|smtpServer|fullName)$", key)
        if m:
            identities.setdefault(m.group(1), {})[m.group(2)] = val
            continue
        m = re.match(r"mail\.smtpserver\.(smtp\d+)\.(hostname|port|username|authMethod|try_ssl)$", key)
        if m:
            smtps.setdefault(m.group(1), {})[m.group(2)] = val
            continue
        if key == "mail.accountmanager.defaultaccount":
            default_account = val
        if key.startswith("mail.account.") and key.endswith(".identities"):
            account_identities[key] = val
    generic["_account_identities"] = account_identities
    return identities, smtps, default_account, generic


_ACCOUNTS_CACHE = None
_ABOOK_CACHE = None


def thunderbird_accounts():
    """Lista de cuentas configuradas en Thunderbird (identidad + SMTP)."""
    global _ACCOUNTS_CACHE
    if _ACCOUNTS_CACHE is not None:
        return _ACCOUNTS_CACHE
    accounts = []
    for prof in thunderbird_profiles():
        prefs = prof / "prefs.js"
        if not prefs.is_file():
            continue
        parsed = _parse_prefs(prefs)
        if not parsed:
            continue
        identities, smtps, default_account, generic = parsed
        # cuenta por defecto -> primera identidad
        default_id = None
        acct_ids = generic.get("_account_identities", {})
        if default_account:
            raw = acct_ids.get(f"mail.account.{default_account}.identities", "")
            default_id = raw.split(",")[0].strip() if raw else None
        for idkey in sorted(identities, key=lambda s: int(s[2:])):
            idn = identities[idkey]
            email = _norm_email(idn.get("useremail", ""))
            if "@" not in email:
                continue
            smtp_key = idn.get("smtpServer", "")
            smtp = smtps.get(smtp_key, {})
            accounts.append({
                "profile": str(prof),
                "identity": idkey,
                "name": idn.get("fullName", ""),
                "email": email,
                "smtp_server": smtp_key,
                "smtp_host": smtp.get("hostname", ""),
                "smtp_port": smtp.get("port", ""),
                "smtp_user": smtp.get("username", email),
                "smtp_auth": smtp.get("authMethod", ""),
                "smtp_ssl": smtp.get("try_ssl", ""),
                "is_default": (idkey == default_id),
                "is_outlook": (any(email.endswith(d) for d in OUTLOOK_DOMAINS)
                               or "outlook" in smtp.get("hostname", "")
                               or "office365" in smtp.get("hostname", "")),
            })
    _ACCOUNTS_CACHE = accounts
    return accounts


def pick_sender(from_source, from_addr=None):
    """Resuelve (nombre, email, cuenta_tb_o_None)."""
    if from_addr:
        return YO_NOMBRE, _norm_email(from_addr), None
    if from_source == "yo":
        return YO_NOMBRE, YO_EMAIL, None
    accts = thunderbird_accounts()
    if from_source == "outlook":
        for a in accts:
            if a["is_outlook"]:
                return (a["name"] or YO_NOMBRE), a["email"], a
    # thunderbird (defecto) o fallback
    for a in accts:
        if a["is_default"]:
            return (a["name"] or YO_NOMBRE), a["email"], a
    if accts:
        a = accts[0]
        return (a["name"] or YO_NOMBRE), a["email"], a
    return YO_NOMBRE, YO_EMAIL, None


def _read_abook_cards(db):
    """Filas {card: {name: value}} de una libreta SQLite.

    Con Thunderbird abierto la BD está bloqueada (WAL): si la lectura
    directa falla, se copia la BD (+wal/shm) a un temporal y se lee la copia.
    """
    def _query(path):
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=2)
        try:
            cards = {}
            for card, name, value in con.execute(
                    "SELECT card, name, value FROM properties"):
                cards.setdefault(card, {})[name] = value
            return cards
        finally:
            con.close()

    try:
        return _query(db)
    except sqlite3.Error:
        pass
    try:
        with tempfile.TemporaryDirectory(prefix="sos-abook-") as td:
            copy = Path(td) / db.name
            for suffix in ("", "-wal", "-shm"):
                src = Path(str(db) + suffix)
                if src.is_file():
                    shutil.copyfile(src, Path(str(copy) + suffix))
            return _query(copy)
    except Exception:
        return {}


def thunderbird_addressbook():
    """Contactos de la libreta de Thunderbird: [{email, name, book}]."""
    global _ABOOK_CACHE
    if _ABOOK_CACHE is not None:
        return _ABOOK_CACHE
    out, seen = [], set()
    for prof in thunderbird_profiles():
        for db in sorted(prof.glob("abook*.sqlite")):
            cards = _read_abook_cards(db)
            for _card, props in cards.items():
                email = _norm_email(props.get("PrimaryEmail") or props.get("SecondEmail") or "")
                if not valid_recipient(email) or email in seen:
                    continue
                seen.add(email)
                out.append({
                    "email": email,
                    "name": props.get("DisplayName") or (
                        (props.get("FirstName", "") + " " + props.get("LastName", "")).strip()),
                    "book": db.name,
                })
    _ABOOK_CACHE = out
    return out


# --------------------------------------------------------------------------
# Contactos del propio paquete (script)
# --------------------------------------------------------------------------
def script_root():
    return Path(__file__).resolve().parent


def harvest_script_contacts(root=None):
    """Extrae emails de CSV/JSON/texto del paquete. Devuelve [{email,name,origin_file}]."""
    root = Path(root) if root else script_root()
    found = {}  # email -> registro

    def add(email, name="", where=""):
        email = _norm_email(email)
        if not valid_recipient(email) or email in found:
            return
        found[email] = {"email": email, "name": (name or "").strip(), "origin_file": where}

    for path in sorted(root.rglob("*")):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if not path.is_file() or path.suffix.lower() in SKIP_SUFFIXES:
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            if path.stat().st_size > 2_000_000:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        rel = str(path.relative_to(root))
        if path.suffix.lower() == ".csv":
            try:
                import io
                reader = csv.DictReader(io.StringIO(text))
                if reader.fieldnames:
                    norm = {re.sub(r"[^a-z0-9]", "", (f or "").lower()): f for f in reader.fieldnames}
                    email_key = next((norm[k] for k in
                                      ("email", "correo", "correoelectronico", "mail", "emailaddress")
                                      if k in norm), None)
                    name_key = next((norm[k] for k in ("name", "nombre", "organization", "empresa")
                                     if k in norm), None)
                    if email_key:
                        for row in reader:
                            add(row.get(email_key, ""), row.get(name_key, "") if name_key else "", rel)
                        # sin `continue`: algunos CSV del paquete están mal formados
                        # (comas sin entrecomillar) y la columna email queda desplazada;
                        # el barrido regex de abajo rescata el resto de direcciones.
            except Exception:
                pass
        # genérico: regex sobre el texto (cubre .py/.java/.cs/.json/.md...)
        for e in extract_emails(text):
            add(e, "", rel)
    return list(found.values())


def _emails_from_file(p):
    out = []
    for e in extract_emails(p.read_text(encoding="utf-8", errors="ignore")):
        if valid_recipient(e):
            out.append({"email": e, "name": "", "origin_file": str(p)})
    return out


def temporal_contacts(extras_path, root=None):
    """Direcciones temporales/extras.

    1) --sos-extras si se indica (error si no existe).
    2) correos_temporales.txt en la raíz del paquete, el cwd o ~/Descargas.
    3) Contactos de la libreta de Thunderbird en dominios temporales conocidos.
    """
    if extras_path:
        p = Path(extras_path)
        if not p.is_file():
            raise FileNotFoundError(f"No existe el fichero de direcciones temporales: {p}")
        found = _emails_from_file(p)
        if found:
            return found
    else:
        candidates = []
        if root is not None:
            candidates.append(Path(root) / "correos_temporales.txt")
        candidates.append(Path.cwd() / "correos_temporales.txt")
        candidates.append(Path.home() / "Descargas" / "correos_temporales.txt")
        seen_paths = set()
        for p in candidates:
            if str(p) in seen_paths or not p.is_file():
                continue
            seen_paths.add(str(p))
            found = _emails_from_file(p)
            if found:
                return found
    # sin fichero válido: buscar direcciones temporales en la libreta de TB
    return [{"email": c["email"], "name": c.get("name", ""),
             "origin_file": c.get("book", "")}
            for c in thunderbird_addressbook()
            if any(c["email"].endswith("@" + d) or c["email"].endswith("." + d)
                   for d in TEMPORAL_DOMAINS)]


# --------------------------------------------------------------------------
# Selección: 2 fijos + (n-2) al azar
# --------------------------------------------------------------------------
def build_pool(source, root, extras_path, own_emails):
    pools = {}
    accounts = thunderbird_accounts()
    configured = {_norm_email(a["email"]) for a in accounts}
    if source in ("script", "mixed"):
        pools["script"] = harvest_script_contacts(root)
    if source in ("thunderbird", "mixed"):
        pools["thunderbird"] = thunderbird_addressbook()
    if source in ("cuentas", "mixed"):
        # direcciones configuradas en Thunderbird (incl. Outlook/Hotmail)
        pools["cuentas"] = [{"email": a["email"], "name": a.get("name", ""),
                             "origin_file": "cuenta Thunderbird " + a.get("identity", "")}
                            for a in accounts]
    if source in ("outlook", "mixed"):
        # Outlook: cuentas Microsoft configuradas + contactos TB @outlook/@hotmail/@live
        pools["outlook"] = (
            [{"email": a["email"], "name": a.get("name", ""),
              "origin_file": "cuenta Outlook configurada " + a.get("identity", "")}
             for a in accounts if a.get("is_outlook")]
            + [c for c in thunderbird_addressbook()
               if any(c["email"].endswith(d) for d in OUTLOOK_DOMAINS)])
    if source == "temporal":
        pools["temporal"] = temporal_contacts(extras_path, root)
    # excluir: fijos (se añaden aparte), yo y familiar. Las cuentas propias solo
    # se excluyen salvo que la fuente elegida sea precisamente 'cuentas'/'outlook'
    # (en ese caso el usuario ha pedido expresamente esas direcciones configuradas).
    exclude = set(FIXED_RECIPIENTS) | {_norm_email(YO_EMAIL), FAMILIAR_EMAIL}
    if source not in ("cuentas", "outlook"):
        exclude |= set(own_emails) | configured
    merged = {}
    for origin, lst in pools.items():
        for c in lst:
            e = _norm_email(c["email"])
            if e in exclude or not valid_recipient(e):
                continue
            merged.setdefault(e, {"email": e, "name": c.get("name", ""),
                                  "origin": origin, "origin_file": c.get("origin_file", "")})
    return list(merged.values()), {k: len(v) for k, v in pools.items()}


def select_recipients(pool, num, seed):
    rng = random.Random(seed)
    picked = [{"email": e, "name": ENTREVISTADORA_NOMBRE, "origin": "fijo_añadido",
               "origin_file": ""} for e in FIXED_RECIPIENTS[:num]]
    rest = [c for c in pool if c["email"] not in FIXED_RECIPIENTS]
    rng.shuffle(rest)
    picked.extend(rest[:max(0, num - len(picked))])
    return picked


# --------------------------------------------------------------------------
# Mensaje SOS
# --------------------------------------------------------------------------
def sos_body(recipient_email, contact_name, from_name, from_email):
    es_almudena = recipient_email in FIXED_RECIPIENTS
    saludo_nombre = contact_name or ""
    if es_almudena:
        saludo = "Hola Almudena:"
        intro = (
            "Soy Rodrigo Caballero. Te escribo porque últimamente me ha pasado algo "
            "raro con las solicitudes de búsqueda de trabajo: me han ocultado una "
            "propuesta de trabajo por parte de la Comunidad de Madrid y necesito "
            "recuperar el contacto contigo (entrevistadora; empleo anterior en "
            f"{EMPLEO_ANTERIOR}).\n"
        )
    else:
        saludo = f"Hola{(' ' + saludo_nombre) if saludo_nombre else ''}:"
        intro = (
            "Soy Rodrigo Caballero. Necesito ayuda y asesoramiento: últimamente me "
            "ha pasado algo raro con las solicitudes de búsqueda de trabajo y me han "
            "ocultado una propuesta de trabajo por parte de la Comunidad de Madrid.\n"
        )
    cuerpo = f"""{saludo}

{intro}
Situación:
- Necesito recuperar el contacto con la entrevistadora {ENTREVISTADORA_NOMBRE}
  (correos: {FIXED_RECIPIENTS[0]} y {FIXED_RECIPIENTS[1]}; teléfono: {ENTREVISTADORA_TLF}).
- Necesito además hablar con la persona de mi familia {FAMILIAR_NOMBRE}
  (correo: {FAMILIAR_EMAIL}; teléfono: {FAMILIAR_TLF}) para saber si se encuentra
  bien. Me preocupa una posible retención ilegal: lo he hablado y se niegan a
  prestarme ayuda, y necesito saber qué pasa.
- Actualmente tengo difícil el acceso a la formación y al empleo y necesito
  ayuda y asesoramiento.

Qué pido:
1. Confirmación de recepción de este correo.
2. Que me ayuden a recuperar el contacto con la entrevistadora y a comprobar
   el bienestar de mi familiar, o que me indiquen a qué organismo dirigirme
   (oficina de empleo, Comunidad de Madrid o fuerzas de seguridad).
3. Si este no es el departamento adecuado, que reenvíen esta solicitud a la
   persona u organismo correcto.

Mis datos de contacto:
- Nombre: {YO_NOMBRE}
- Correo: {YO_EMAIL}
- Teléfono: {YO_TLF}

Gracias por su atención. Esta es una solicitud genérica de ayuda (SOS) enviada
desde una cuenta configurada por mí; si necesita verificar mi identidad,
contacte conmigo en el correo o teléfono anteriores.

Un saludo,
{from_name} <{from_email}>
"""
    return cuerpo


def make_eml(sender_name, sender_email, recipient, contact_name, instancia=""):
    msg = EmailMessage()
    msg["From"] = f"{sender_name} <{sender_email}>"
    msg["To"] = recipient
    msg["Subject"] = ASUNTO
    msg["Date"] = format_datetime(datetime.now(timezone.utc))
    msg["Message-ID"] = make_msgid(domain="sos.local")
    if instancia:
        msg["X-SOS-Script"] = instancia
    msg.set_content(sos_body(recipient, contact_name, sender_name, sender_email))
    return msg


# --------------------------------------------------------------------------
# Envíos
# --------------------------------------------------------------------------
def send_smtp(eml_messages, sender_email, account):
    """SMTP directo. Contraseña de aplicación en SOS_SMTP_PASSWORD."""
    password = os.environ.get("SOS_SMTP_PASSWORD", "")
    host = (account or {}).get("smtp_host", "") if account else ""
    port = str((account or {}).get("smtp_port", "") if account else "")
    domain = sender_email.split("@")[-1].lower()
    if not host:
        if domain in ("gmail.com", "googlemail.com"):
            host, port = "smtp.gmail.com", "465"
        elif any(domain.endswith(d) for d in OUTLOOK_DOMAINS):
            host, port = "smtp-mail.outlook.com", "587"
        elif domain == "yahoo.com":
            host, port = "smtp.mail.yahoo.com", "465"
        else:
            raise RuntimeError(f"No sé el servidor SMTP para {sender_email}; "
                               "usa --sos-via thunderbird o configura la cuenta en Thunderbird.")
    port_i = int(port) if str(port).isdigit() else (465 if host.endswith("gmail.com") else 587)
    user = (account or {}).get("smtp_user") or sender_email
    results = []
    if (account or {}).get("smtp_auth") == "10":
        results.append("[aviso] La cuenta usa OAuth2 en Thunderbird (authMethod 10); "
                       "SMTP con contraseña de aplicación puede ser rechazado. "
                       "Se recomienda --sos-via thunderbird.")
    with smtplib.SMTP_SSL(host, port_i, timeout=30) if port_i == 465 else smtplib.SMTP(host, port_i, timeout=30) as s:
        if port_i != 465:
            s.ehlo()
            try:
                s.starttls()
                s.ehlo()
            except smtplib.SMTPException:
                pass
        if password:
            s.login(user, password)
        else:
            results.append("[aviso] SOS_SMTP_PASSWORD no está definida: se intenta sin autenticación.")
        for msg in eml_messages:
            to = msg["To"]
            try:
                s.send_message(msg)
                results.append(f"OK    {to}")
            except Exception as e:  # noqa: BLE001 - se registra y se sigue
                results.append(f"FALLO {to}: {e}")
    return results


def thunderbird_launcher(recipients_msgs, outdir, sender_name, sender_email):
    """Genera enviar_con_thunderbird.py (+ .sh que lo ejecuta).

    OJO: Thunderbird -compose NO decodifica %XX en subject/body (se vería
    'SOS%20-%20...' literal), por eso el lanzador pasa el texto en claro,
    con saltos de línea reales, a través de subprocess.
    """
    from email.utils import parseaddr
    items = []
    for msg in recipients_msgs:
        try:
            body_text = msg.get_content()
        except Exception:
            body_text = ""
        items.append({"to": str(msg["To"]), "subject": str(msg["Subject"]),
                      "from": parseaddr(str(msg["From"]))[1] or str(msg["From"]),
                      "body": body_text})
    py_lines = [
        "#!/usr/bin/env python3",
        "# Abre Thunderbird -compose para cada destinatario SOS (pulsa Enviar en cada ventana).",
        "# Generado por sos_email.py - no envía nada por sí solo hasta que pulsas Enviar.",
        "import subprocess, time",
        "MENSAJES = " + repr(items),
        "for m in MENSAJES:",
        "    param = f\"from='{m['from']}',to='{m['to']}',subject='{m['subject']}',body='{m['body']}'\"",
        "    subprocess.run(['thunderbird', '-compose', param], check=False)",
        "    time.sleep(2)",
        "",
    ]
    py_path = outdir / "enviar_con_thunderbird.py"
    py_path.write_text("\n".join(py_lines), encoding="utf-8")
    py_path.chmod(0o755)
    path = outdir / "enviar_con_thunderbird.sh"
    path.write_text(
        "#!/usr/bin/env bash\n"
        "# Abre Thunderbird -compose para cada destinatario SOS (pulsa Enviar en cada ventana).\n"
        "exec python3 \"$(dirname \"$0\")/enviar_con_thunderbird.py\"\n",
        encoding="utf-8")
    path.chmod(0o755)
    return path


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def add_sos_args(parser):
    parser.add_argument("--sos", action="store_true",
                        help="Opción SOS: prepara (dry-run) el correo genérico de ayuda")
    parser.add_argument("--sos-num", type=int, default=5,
                        help="Número de destinatarios por script (defecto: 5; 2 son fijos)")
    parser.add_argument("--sos-source", choices=["script", "thunderbird", "cuentas", "outlook", "temporal", "mixed"],
                        default="script", help="Fuente de destinatarios (defecto: script)")
    parser.add_argument("--sos-from", choices=["thunderbird", "outlook", "yo", "temporal"],
                        default="thunderbird", help="Cuenta remitente (defecto: Thunderbird)")
    parser.add_argument("--sos-from-addr", default=None,
                        help="Dirección remitente explícita (p. ej. temporal)")
    parser.add_argument("--sos-via", choices=["dry-run", "thunderbird", "smtp"],
                        default="dry-run", help="dry-run (defecto) | thunderbird | smtp")
    parser.add_argument("--sos-seed", type=int, default=None, help="Semilla aleatoria (reproducibilidad)")
    parser.add_argument("--sos-extras", default=None,
                        help="Fichero con direcciones temporales/extras (una por línea); "
                             "sin él se busca correos_temporales.txt y, en su defecto, "
                             "contactos temporales de la libreta de Thunderbird")
    parser.add_argument("--sos-out", default=None, help="Directorio de salida (defecto: ./sos_out/<fecha>)")
    parser.add_argument("--sos-open-thunderbird", action="store_true",
                        help="Abrir Thunderbird -compose ahora (con --sos-via thunderbird)")
    parser.add_argument("--sos-combined", action="store_true",
                        help="Un solo correo con todos los destinatarios en Para "
                             "(con --sos-num 7: los 2 fijos + 5 al azar)")
    parser.add_argument("--list-accounts", action="store_true",
                        help="Listar cuentas configuradas en Thunderbird/Outlook y salir")


def _get(args, name, default=None):
    return getattr(args, name, default) if args is not None else default


def run_sos_cli(args=None):
    # --list-accounts
    if args is not None and _get(args, "list_accounts"):
        accts = thunderbird_accounts()
        if not accts:
            print("No se encontraron cuentas de Thunderbird en ~/snap/thunderbird o ~/.thunderbird")
        print(f"{'def':<4} {'tipo':<8} {'identidad':<28} {'SMTP'}")
        for a in accts:
            print(f"{'*' if a['is_default'] else '':<4} "
                  f"{'Outlook' if a['is_outlook'] else 'TB':<8} "
                  f"{a['email']:<28} {a['smtp_host']}:{a['smtp_port']} "
                  f"(auth={a['smtp_auth']}, ssl={a['smtp_ssl']})  {a['name']}")
        tb = thunderbird_addressbook()
        print(f"\nLibreta Thunderbird: {len(tb)} contactos con correo "
              f"({sum(1 for c in tb if any(c['email'].endswith(d) for d in OUTLOOK_DOMAINS))} Outlook/Hotmail)")
        return 0

    if args is None:
        args = argparse.Namespace(sos=True, sos_num=5, sos_source="script",
                                  sos_from="thunderbird", sos_from_addr=None,
                                  sos_via="dry-run", sos_seed=None, sos_extras=None,
                                  sos_out=None, sos_open_thunderbird=False, sos_combined=False)
    num = int(_get(args, "sos_num", 5) or 5)
    source = _get(args, "sos_source", "script")
    via = _get(args, "sos_via", "dry-run")
    seed = _get(args, "sos_seed", None)
    if seed is None:
        seed = random.SystemRandom().randint(0, 2**31 - 1)
    root = script_root()
    script_name = root.name

    own = {_norm_email(a["email"]) for a in thunderbird_accounts()}
    sender_name, sender_email, account = pick_sender(
        _get(args, "sos_from", "thunderbird"), _get(args, "sos_from_addr"))

    try:
        pool, pool_counts = build_pool(source, root, _get(args, "sos_extras"), own)
    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2

    recipients = select_recipients(pool, num, seed)
    # Solo con --sos-source script: si el paquete no llega a completar los 5,
    # completar con la libreta de Thunderbird y avisar (marcado thunderbird(reserva)).
    # Con una fuente explícita (thunderbird/cuentas/outlook/temporal) NO se mezcla otra.
    fallback_used = []
    if len(recipients) < num and source == "script":
        tb = thunderbird_addressbook()
        have = {r["email"] for r in recipients}
        extra = [c for c in tb if _norm_email(c["email"]) not in have
                 and _norm_email(c["email"]) not in own
                 and _norm_email(c["email"]) != FAMILIAR_EMAIL
                 and valid_recipient(c["email"])]
        random.Random(seed ^ 0x5F3759DF).shuffle(extra)
        for c in extra:
            if len(recipients) >= num:
                break
            recipients.append({"email": c["email"], "name": c.get("name", ""),
                               "origin": "thunderbird(reserva)", "origin_file": c.get("book", "")})
            fallback_used.append(c["email"])

    outdir = Path(_get(args, "sos_out") or (root / "sos_out" /
                                             datetime.now().strftime("%Y%m%d_%H%M%S")))
    msgdir = outdir / "mensajes"
    msgdir.mkdir(parents=True, exist_ok=True)

    eml_messages = []
    if _get(args, "sos_combined", False):
        # Un solo correo con todos los destinatarios en Para (saludo genérico)
        msg = make_eml(sender_name, sender_email,
                       ", ".join(r["email"] for r in recipients), "", script_name)
        eml_messages.append(msg)
        (msgdir / f"001_combinado_{len(recipients)}_destinatarios.eml").write_bytes(msg.as_bytes())
    else:
        for i, r in enumerate(recipients, 1):
            msg = make_eml(sender_name, sender_email, r["email"], r.get("name", ""), script_name)
            eml_messages.append(msg)
            safe = re.sub(r"[^A-Za-z0-9_@.\-]", "_", r["email"])
            (msgdir / f"{i:03d}_{safe}.eml").write_bytes(msg.as_bytes())

    manifest = {
        "script": script_name,
        "generado_en": format_datetime(datetime.now(timezone.utc)),
        "modo": via,
        "fuente_destinatarios": source,
        "pool_counts": pool_counts,
        "semilla": seed,
        "num_solicitados": num,
        "combinado": bool(_get(args, "sos_combined", False)),
        "remitente": {"nombre": sender_name, "email": sender_email,
                      "cuenta_thunderbird": account},
        "destinatarios": recipients,
        "reserva_thunderbird_usada": fallback_used,
        "avisos": [],
    }
    if _get(args, "sos_from") == "temporal":
        manifest["avisos"].append("Remitente temporal: las respuestas pueden perderse si la dirección expira.")
    if len(recipients) < num:
        manifest["avisos"].append(f"Solo se han podido seleccionar {len(recipients)} de {num} destinatarios.")
    if via == "smtp" and account and account.get("smtp_auth") == "10":
        manifest["avisos"].append("Cuenta OAuth2: SMTP directo puede fallar; usa --sos-via thunderbird.")

    (outdir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    with open(outdir / "manifest.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["orden", "email", "nombre", "origen", "fichero_origen"])
        for i, r in enumerate(recipients, 1):
            w.writerow([i, r["email"], r.get("name", ""), r.get("origin", ""), r.get("origin_file", "")])
    (outdir / "destinatarios.txt").write_text(
        "\n".join(r["email"] for r in recipients) + "\n", encoding="utf-8")

    launcher = thunderbird_launcher(eml_messages, outdir, sender_name, sender_email)

    print(f"[SOS] Script: {script_name}")
    print(f"[SOS] Remitente ({_get(args, 'sos_from', 'thunderbird')}): {sender_name} <{sender_email}>")
    print(f"[SOS] Fuente: {source}  pool={pool_counts}  semilla={seed}")
    print(f"[SOS] Destinatarios ({len(recipients)}/{num}):")
    for i, r in enumerate(recipients, 1):
        print(f"  {i}. {r['email']}  [{r.get('origin','')}]"
              + (f"  ({r.get('name')})" if r.get("name") else ""))
    for a in manifest["avisos"]:
        print(f"[SOS] Aviso: {a}")
    print(f"[SOS] Correos preparados en: {outdir}")
    print(f"[SOS] Manifiesto: {outdir / 'manifest.json'}")
    print(f"[SOS] Lanzador Thunderbird: {launcher}")

    if via == "dry-run":
        print("[SOS] Modo dry-run: NO se ha enviado nada. Revisa los .eml y ejecuta "
              "--sos-via thunderbird (o abre los .eml en Thunderbird/Outlook).")
        return 0

    if via == "thunderbird":
        if _get(args, "sos_open_thunderbird"):
            print("[SOS] Abriendo Thunderbird -compose (pulsa Enviar en cada ventana)...")
            subprocess.run(["bash", str(launcher)], check=False)
        else:
            print("[SOS] Ejecuta el lanzador para abrir Thunderbird, o repite con "
                  "--sos-open-thunderbird.")
        return 0

    if via == "smtp":
        print("[SOS] Intentando envío SMTP directo...")
        try:
            results = send_smtp(eml_messages, sender_email, account)
        except Exception as e:  # noqa: BLE001
            results = [f"FALLO global: {e}"]
        (outdir / "envio_smtp.log").write_text("\n".join(results) + "\n", encoding="utf-8")
        for line in results:
            print(f"[SOS] {line}")
        print(f"[SOS] Registro: {outdir / 'envio_smtp.log'}")
        return 0 if any(r.startswith("OK") for r in results) else 1
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description="Opción SOS de paginas_amarillas_* (ver SOS.md)")
    add_sos_args(p)
    args = p.parse_args(argv)
    if not (args.sos or args.list_accounts):
        p.print_help()
        return 1
    args.sos = True
    return run_sos_cli(args)


if __name__ == "__main__":
    raise SystemExit(main())
