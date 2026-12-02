# Calendario de Adcierzo

*Viento era aburrido, el Cierzo está más entretenido.*

Calendarios de adviento digitales hechos a mano, alojados en tu propia Raspberry Pi.

**Web en marcha:** https://happyvilla.tailb047a8.ts.net
**Crear un calendario nuevo:** https://happyvilla.tailb047a8.ts.net/nuevo (hace falta el código de invitación)

Se ejecuta en la Raspberry Pi *happyvilla* y se publica con Tailscale Funnel. Ver también [happy_villa_raspberry](https://github.com/jsarriaa/happy_villa_raspberry).

Quien crea el calendario rellena un cuestionario y recibe dos enlaces: uno privado para editarlo y otro para regalarlo. Quien lo recibe tira del lazo de un regalo, ve una polaroid vuestra y una carta que se escribe sola, y llega a una caja de regalos envueltos: cada día a medianoche puede abrir uno nuevo.

Puede haber tantos calendarios como quieras, para quien quieras y para cualquier año. Cada uno es independiente.

## Qué puede haber dentro de cada regalo

| Tipo | Qué ve quien lo abre |
|---|---|
| Carta | Un texto, con foto opcional |
| Foto | Una foto que se ve directamente, hay que rascar, o se revela como una polaroid al frotarla |
| Varias fotos | Fotos que se pasan tocando, como las stories de Instagram |
| Puzzle | Una foto troceada en 9 piezas que hay que recomponer |
| Nota de voz | Un audio subido o grabado desde el móvil en el propio editor |
| Vídeo | Un enlace de YouTube o un vídeo corto subido |
| Canción | Un enlace de YouTube o Spotify que se reproduce dentro de la página |
| Vale | Un vale que se canjea con un botón; quien lo creó ve que se ha canjeado |
| Rasca triple | Tres casillas para rascar que siempre dan premio: un vale |
| Acertijo | Una pregunta con pista; el premio (texto y foto) solo aparece al acertar |
| Número secreto | Apuesta del 1 al 10 y luego ve tu número |
| Test | Una pregunta tipo Kahoot con 2 a 4 respuestas de colores, cada una con su imagen si quieres |
| Misión | Le pides algo y te contesta con texto o una foto; lo ves en tu editor |
| Gran final | La carta del último día y una galería con todas las fotos del mes |

El cuestionario trae una idea para cada día (con un botón «Otra idea») y deja cambiar el tipo de regalo y escribir tu propia pregunta. Nada se rellena con textos genéricos: lo que no contestes queda pendiente y el editor te avisa hasta que lo completes. Las fotos se pueden subir o pegar como enlace de una imagen de internet.

Cada regalo se abre con un gesto: tirar del lazo, deslizar, mantener pulsado o tocar 5 veces (automático o el que elijas). Cada regalo abierto da una pegatina para su álbum.

Otras cosas:

- **Bloqueo real por fecha.** El servidor no entrega el contenido de una puerta ni sus archivos hasta que llega su día (hora de Madrid). Las respuestas de los acertijos nunca salen del servidor.
- **Contraseña opcional** con pista, por calendario.
- **Entre 1 y 31 puertas**, con cualquier fecha de inicio: también sirve para una cuenta atrás de cumpleaños o un viaje.
- **Cuatro estilos**: Navidad clásica, Nieve, Romántico y Noche estrellada.
- **Vista previa** para el creador, con todas las puertas abiertas y sin marcar nada como visto.
- Las fotos se reducen y se les quitan los metadatos (incluida la ubicación GPS).
- Si alguien empieza tarde, las puertas de días pasados ya están abiertas.

## Probarlo en tu ordenador

```bash
git clone https://github.com/jsarriaa/calendario-de-adcierzo.git adviento
cd adviento
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
ADVIENTO_INVITE_CODE=prueba uvicorn app.main:app --port 8765
```

Abre http://localhost:8765, pulsa «Crear un calendario» y usa el código `prueba`.

Tests: `pip install -r requirements-dev.txt && pytest`

## Instalarlo en la Raspberry Pi

Funciona en cualquier Pi con Raspberry Pi OS Bookworm (Python 3.11) o posterior.

**Instalación en un comando** (también sirve para actualizar; no toca tu `.env` ni tus datos):

```bash
curl -fsSL https://raw.githubusercontent.com/jsarriaa/calendario-de-adcierzo/main/deploy/install.sh | bash
```

Instala lo que falte, clona el repo en `~/adviento`, crea el entorno de Python, genera un `.env` con un código de invitación aleatorio y deja el servicio de systemd en marcha con tu usuario.

Si prefieres hacerlo a mano, hay dos formas:

### Opción A: con un servicio de systemd

```bash
cd ~
git clone https://github.com/jsarriaa/calendario-de-adcierzo.git adviento
cd adviento
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
nano .env        # pon tu código de invitación y tu dirección pública
mkdir -p data
sudo cp deploy/adviento.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now adviento
curl http://127.0.0.1:8765/salud   # debe responder {"ok":true}
```

Si tu usuario no se llama `pi` o lo has clonado en otra carpeta, edita las rutas y `User=` en `/etc/systemd/system/adviento.service`.

Ver los registros: `journalctl -u adviento -f`

### Opción B: con Docker

```bash
git clone https://github.com/jsarriaa/calendario-de-adcierzo.git adviento && cd adviento
cp .env.example .env && nano .env
docker compose up -d --build
```

## Publicarlo en internet con Tailscale Funnel

Funnel da una dirección HTTPS fija del tipo `https://raspberrypi.tu-red.ts.net` sin abrir puertos en el router ni comprar un dominio. Es gratis.

1. Instala Tailscale en la Pi y entra con tu cuenta:
   ```bash
   curl -fsSL https://tailscale.com/install.sh | sh
   sudo tailscale up
   ```
2. En la consola de administración de Tailscale activa **HTTPS** y **Funnel** para tu red (te lo pide el propio comando si falta).
3. Publica el puerto 8765:
   ```bash
   sudo tailscale funnel --bg 8765
   tailscale funnel status   # muestra tu dirección pública
   ```
4. Pon esa dirección en `ADVIENTO_PUBLIC_URL` dentro de `.env`, deja `ADVIENTO_SECURE_COOKIES=true` y reinicia: `sudo systemctl restart adviento`.

**Alternativa:** si ya tienes un dominio en Cloudflare, un Cloudflare Tunnel hacia `http://localhost:8765` hace lo mismo con tu propia dirección.

## Configuración (`.env`)

| Variable | Para qué sirve | Por defecto |
|---|---|---|
| `ADVIENTO_INVITE_CODE` | Código necesario para crear calendarios. **Ponlo siempre si la web está en internet.** | vacío (cualquiera puede crear) |
| `ADVIENTO_PUBLIC_URL` | Dirección pública, para que los enlaces copiados sean los buenos | se deduce |
| `ADVIENTO_SECURE_COOKIES` | `true` si se sirve por HTTPS | `false` |
| `ADVIENTO_TZ` | Zona horaria de apertura de las puertas | `Europe/Madrid` |
| `ADVIENTO_MAX_UPLOAD_MB` | Tamaño máximo por archivo | `40` |
| `ADVIENTO_DATA_DIR` | Carpeta de la base de datos y las fotos | `./data` |
| `ADVIENTO_SECRET_KEY` | Clave para firmar cookies | se genera sola en `data/secret.key` |

## Datos y copias de seguridad

Todo vive en `data/`: la base de datos `adviento.sqlite3`, las fotos y audios en `data/uploads/` y la clave `secret.key`. Nada de eso se sube a GitHub.

Para hacer una copia: `deploy/backup.sh ~/copias`. Puedes programarla con `crontab -e`, por ejemplo cada noche:

```
30 3 * * * /home/pi/adviento/deploy/backup.sh /home/pi/adviento-backups
```

Para actualizar a una versión nueva: `git pull && .venv/bin/pip install -r requirements.txt && sudo systemctl restart adviento`.

## Cómo está hecho

- `app/main.py`: rutas web y API (FastAPI)
- `app/logic.py`: apertura por fecha, generador del cuestionario y lo que se envía a quien abre
- `app/media.py`: subida y procesado de fotos, audio y vídeo
- `app/security.py`: contraseñas (scrypt), cookies firmadas y límite de intentos
- `app/db.py`: SQLite, sin ORM
- `app/templates/` y `app/static/`: HTML, CSS y JavaScript sin librerías ni dependencias externas; las fuentes (Gloock e Instrument Sans, licencia OFL) van incluidas

Seguridad: el enlace de edición es un token aleatorio de 192 bits; la cabecera `Referrer-Policy: no-referrer` evita que se filtre a YouTube o Spotify; contraseñas y acertijos tienen límite de intentos; los nombres de archivo los genera el servidor.
