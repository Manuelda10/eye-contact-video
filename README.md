# Eye Contact Video (NVIDIA Maxine NIM – Python Wrapper)

Convierte un video **MP4 H.264** aplicando corrección de mirada (*Eye Contact*) usando el modelo **NVIDIA Maxine Eye Contact NIM** vía **gRPC**.  
Funciona en **Windows** (probado con PyCharm + venv). No necesitas Docker; sólo **Python 3.10+** y **FFmpeg**.

## ✨ Características
- ✅ **Entrada → Salida MP4** con audio conservado.  
- ✅ Corrección de mirada del modelo **Maxine Eye Contact** (servicio hosted de NVCF).  
- ✅ Manejo de **VFR → CFR** automático/forzado (si instalas FFmpeg).  
- ✅ Salida con **bitrate configurable** (`--nim-bitrate`, por defecto 12 Mbps).  
- ✅ **Nombre de salida automático**: `<archivo>_eye_contact.mp4` (evita sobrescribir creando `(1)`, `(2)`, …).  
- ✅ **Streaming** activado: el servidor puede procesar mientras sube, si usas MP4 con `+faststart`.

---

## 📦 Requisitos
- **Windows 10/11**
- **Python 3.10+**
- **Git** (para clonar el cliente oficial de NVIDIA en `vendor/`)
- **FFmpeg** (recomendado; necesario para VFR y conversiones)
- **API Key** de NVIDIA (formato `nvapi-...`)

### Instalar FFmpeg rápidamente (WinGet)
```powershell
winget install ffmpeg
# luego cierra y reabre la terminal/PyCharm
ffmpeg -version
ffprobe -version
```

---

## 🧰 Instalación

Clona tu proyecto y crea el entorno:

```powershell
git clone https://github.com/<tu-usuario>/eye-contact-video.git
cd eye-contact-video
python -m venv .venv
.\.venv\Scriptsctivate
python -m pip install -r requirements.txt
```

Crea el archivo `.env` a partir de `.env.example`:

```powershell
copy .env.example .env
# Abre .env y coloca tu NVIDIA_API_KEY (nvapi-...)
```

> En el **primer run**, el script clonará el cliente oficial de NVIDIA en `vendor/nim-clients` y le instalará sus dependencias.

---

## ⚙️ Configuración de entorno

`.env.example`:

```
NVIDIA_API_KEY=pon_tu_api_key_nvapi_aqui
# No cambies esto salvo que NVIDIA lo actualice
NVIDIA_FUNCTION_ID=b75dbca7-b5a4-458c-9275-6d2effeb432a
NVIDIA_TARGET=grpc.nvcf.nvidia.com:443
```

> **No subas** tu `.env` a GitHub.

---

## 🚀 Uso básico

### Caso recomendado (entrada ya en MP4 H.264, CFR)
```powershell
python app.py --preview --input "C:\ruta\video.mp4" --vfr off
```

### Si tu video viene de celular / VFR o no sabes
```powershell
python app.py --preview --input "C:\ruta\video.mp4" --vfr auto
```
- `auto`: detecta VFR y convierte si hace falta.
- `force`: siempre convierte a CFR (y H.264).
- `off`: no convierte.

**Salida:** en la misma carpeta, `video_eye_contact.mp4` (o `... (1).mp4` si existe).

---

## 🎛️ Opciones útiles

- `--preview`  
  Requerido para el endpoint hosted de NVCF (adjunta tu API key como autorización).

- `--vfr {auto,force,off}` (default: `auto`)  
  Manejo de **frame rate variable**. Requiere `ffmpeg/ffprobe` en PATH.

- `--fps 30`  
  FPS objetivo cuando hay conversión a CFR.

- `--nim-bitrate <bps>` (default: `12000000`)  
  Bitrate de **salida del NIM** (en bits por segundo).  
  Ejemplos:  
  - 12 Mbps → `12000000` (bueno para 1080p–2K)  
  - 15–20 Mbps para 2160×3374@30 fps si quieres más calidad.

- (Automático en el script) **TLS y certificados**  
  El wrapper usa `--ssl-mode TLS` y el bundle de **`certifi`**.

- (Automático en el script) **Streaming**  
  Se envía `--streaming`. Para aprovecharlo, usa MP4 con `-movflags +faststart` (ver abajo).

---

## 🧪 Ejemplos

### 1) Aumentar la calidad de salida del NIM (bitrate)
```powershell
python app.py --preview --input "C:\ruta\video_h264_cfr.mp4" --vfr off --nim-bitrate 15000000
```

### 2) Hacer el archivo *streamable* (moov al inicio) antes de enviar
```powershell
ffmpeg -i "C:\ruta\video.mp4" -c copy -movflags +faststart "C:\ruta\video_streamable.mp4"
python app.py --preview --input "C:\ruta\video_streamable.mp4" --vfr off
```

### 3) Forzar conversión local a H.264 + CFR + faststart
*(si tu entrada es HEVC/H.265 u otro códec)*
```powershell
python app.py --preview --input "C:\ruta\video.mp4" --vfr force --fps 30
```

---

## 🧩 Cómo funciona internamente

1. El wrapper valida el entorno y, si es necesario, **clona** el cliente oficial de NVIDIA en `vendor/nim-clients/eye-contact`.
2. Opcionalmente **convierte** el video a **H.264 + CFR** (usando FFmpeg).
3. Invoca el cliente de NVIDIA con:
   - `--preview-mode`
   - `--ssl-mode TLS` + `--ssl-root-cert` (bundle `certifi`)
   - `--streaming`
   - `--bitrate` (configurable)
4. Descarga el MP4 resultante en la ruta de salida.

**Restricciones del modelo (importante):**
- Entrada soportada: **MP4 con H.264**, tamaño **≤ 1 GB**.
- No se admite **VFR** (usa `--vfr auto/force` si tu clip es VFR).

---

## 🐞 Troubleshooting

- **`UNAUTHENTICATED: no authorization was passed...`**  
  Usa `--preview` (el wrapper lo añade como `--preview-mode` al cliente).  
  Verifica que `NVIDIA_API_KEY` esté en `.env` y tenga formato `nvapi-...`.

- **`UNAVAILABLE ... timed out before receiving SETTINGS frame`**  
  Tu red/VPN/proxy bloquea **HTTP/2 (ALPN h2)** o inspecciona TLS.  
  Soluciones:
  - Habilita HTTP/2 / desactiva inspección TLS para `grpc.nvcf.nvidia.com`.  
  - Prueba fuera del VPN o con hotspot.  
  - Mantén `--ssl-mode TLS` + `--ssl-root-cert` (certifi).

- **FFmpeg/ffprobe “no encontrados”**  
  Instálalo con `winget install ffmpeg` y **reinicia PyCharm** / terminal.  
  Prueba `ffmpeg -version` en una consola nueva.

- **Calidad baja / archivo muy pequeño**  
  Sube `--nim-bitrate` (p. ej., `15000000` o `20000000`).  
  En pre-conversión local, baja `-crf` (mejor calidad) y usa preset más lento:
  ```powershell
  ffmpeg -i in.mp4 -vf "fps=30" -c:v libx264 -preset slow -crf 16 -pix_fmt yuv420p -c:a aac -b:a 192k -movflags +faststart out.mp4
  ```

- **Input no es H.264 (por ej. HEVC/H.265)**  
  Usa `--vfr force` (reencodea a H.264 + CFR) antes de enviar.

---

## 🗂️ Estructura del proyecto (sugerida)

```
eye-contact-video/
├─ app.py
├─ requirements.txt
├─ .env.example
├─ .env                   # (no subir a GitHub)
├─ vendor/
│  └─ nim-clients/        # (se clona en el primer run)
└─ install-ffmpeg.bat/.ps1 (opcional)
```

---

## 🔐 Seguridad
- **No compartas** tu `NVIDIA_API_KEY`.  
- Mantén `.env` fuera del control de versiones.

---

## 📜 Licencias y avisos
- Este proyecto invoca el **cliente oficial** de NVIDIA (clonado en `vendor/`).  
- Revisa la licencia del repositorio de NVIDIA si decides empaquetar su código.

---

## 🧑‍💻 PyCharm (tips)
- Configura el intérprete a `.venv\Scripts\python.exe`.  
- En **Run Configuration** pon **Working directory** en la raíz del proyecto (donde está `.env`).  
- Si instalaste FFmpeg durante la sesión, **reinicia PyCharm** para que tome el PATH.

---

## ✅ Ejemplo final
```powershell
python app.py --preview --input "C:\Users\manue\Downloads\videos\video_politai_candidatos_h264_cfr.mp4" --vfr off --nim-bitrate 15000000
```
