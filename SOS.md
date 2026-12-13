# Opción SOS — paginas_amarillas_navantia

Este paquete ahora tiene la opción de preparar/enviar una solicitud genérica
de ayuda (SOS) por correo electrónico. La implementación es común a todos los
paquetes `paginas_amarillas_*` y vive en **`sos_email.py`** (en la raíz de esta
carpeta), para que funcione igual desde el script Python, Java o .NET de este
paquete: los contactos se toman de los datos del propio paquete.

## Qué hace

- Elige **5 destinatarios al azar** (por defecto 5): 2 fijos añadidos
  (`almu_vip@hotmail.com` y `almudenadoncelilustradora@outlook.com`,
  Almudena Fernández Doncel) + el resto al azar del paquete.
- Fuente de destinatarios `--sos-source`:
  - `script` (defecto): contactos del propio paquete (CSV/JSON/Python/Java/C#).
  - `thunderbird`: libreta de direcciones de Thunderbird (`abook*.sqlite`).
  - `cuentas`: direcciones de las cuentas configuradas en Thunderbird
    (identidades Gmail/Yahoo/iCloud/Outlook/Hotmail/Live de `prefs.js`).
  - `outlook`: direcciones `@outlook/@hotmail/@live` (en Linux no hay perfil
    local de Outlook de escritorio; las cuentas Microsoft llegan vía
    Thunderbird/Office365): cuentas Outlook configuradas en Thunderbird +
    contactos de la libreta con esos dominios.
  - `temporal`: direcciones temporales de `--sos-extras` (una por línea) o,
    sin ese parámetro, de `correos_temporales.txt` (esta carpeta, el cwd o
    `~/Descargas`; ya hay una plantilla vacía); si no hay fichero válido se
    buscan contactos de la libreta en dominios temporales conocidos
    (yopmail, guerrillamail, mailinator, tempmail, ...).
  - `mixed`: script + Thunderbird + cuentas + Outlook.
  - Con una fuente explícita (`thunderbird`/`cuentas`/`outlook`/`temporal`)
    no se mezclan otras; el relleno desde la libreta (`thunderbird(reserva)`)
    solo aplica a `--sos-source script` cuando el paquete no tiene contactos
    suficientes para completar los 5.
  - Si el paquete no tiene contactos suficientes, se completa con la libreta
    de Thunderbird y queda marcado en el manifiesto como `thunderbird(reserva)`.
- Remitente `--sos-from`: `thunderbird` (cuenta por defecto de Thunderbird),
  `outlook` (primera cuenta Outlook/Hotmail configurada), `yo`
  (Rodrigo Caballero <grandrodri3@gmail.com>) o `temporal` + `--sos-from-addr`.
- `--sos-combined`: en vez de un correo por destinatario, genera **un solo
  correo con todos en Para** (saludo genérico). Con `--sos-num 7` son los
  2 fijos + 5 al azar en un mismo envío (útil para hacer luego una segunda
  copia desde otro remitente —Thunderbird u otro— a los mismos 7).
- Contenido: solicitud genérica de ayuda (SOS) con los datos facilitados:
  propuesta de trabajo oculta de la Comunidad de Madrid, recuperar el contacto
  con la entrevistadora Almudena Fernández Doncel (Safti), comprobar el
  bienestar de la familiar Lucía Alvarez (posible retención ilegal; ayuda
  denegada) y dificultad de acceso a formación/empleo. Si crees que hay
  peligro inmediato, llama al **112** o al **091**: el correo no es emergencias.

## Uso

```bash
# Ver cuentas configuradas en Thunderbird/Outlook
python3 sos_email.py --list-accounts

# Preparar 5 correos (dry-run, no envía nada):
python3 sos_email.py --sos
python3 sos_email.py --sos --sos-num 5 --sos-seed 42
python3 sos_email.py --sos --sos-source thunderbird --sos-from outlook
python3 sos_email.py --sos --sos-source temporal --sos-extras mis_temporales.txt

# Desde el script Python de este paquete (si lo tiene):
python3 sos_email.py --sos  # desde paginas_amarillas_navantia/

# Enviar con Thunderbird (abre -compose; tú pulsas Enviar):
python3 sos_email.py --sos --sos-via thunderbird --sos-open-thunderbird

# Enviar por SMTP directo (necesita contraseña de aplicación en el entorno):
SOS_SMTP_PASSWORD='...' python3 sos_email.py --sos --sos-via smtp
```

Las cuentas Gmail/Outlook de Thunderbird usan OAuth2, por lo que el envío
directo por SMTP con contraseña suele fallar: usa `--sos-via thunderbird`.

## Salida

`sos_out/<fecha>/` con `mensajes/*.eml`, `manifest.json`, `manifest.csv`,
`destinatarios.txt` y `enviar_con_thunderbird.sh` (lanza Thunderbird -compose
para cada destinatario).

Este paquete es Java/.NET: la opción SOS se ejecuta con `python3 sos_email.py --sos` desde esta carpeta; el módulo cosecha los contactos de sus fuentes Java/.NET/CSV/JSON.
