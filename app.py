import argparse
import json
import os
import shutil
import statistics
import subprocess
import sys
import certifi
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

REPO_URL = "https://github.com/NVIDIA-Maxine/nim-clients.git"
EYE_DIR = BASE_DIR / "vendor" / "nim-clients" / "eye-contact" / "scripts"
CLIENT_SCRIPT = EYE_DIR / "eye-contact.py"

def run(cmd, check=True, capture_output=False, text=True):
    print(">>", " ".join(cmd))
    return subprocess.run(cmd, check=check, capture_output=capture_output, text=text)

def ensure_repo():
    if EYE_DIR.exists() and CLIENT_SCRIPT.exists():
        return
    check_git_available()
    print("Clonando cliente oficial de NVIDIA (una sola vez)...")
    dest = Path("vendor/nim-clients")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        shutil.rmtree(dest)
    run(["git", "clone", REPO_URL, str(dest.parent / "nim-clients")])
    if not CLIENT_SCRIPT.exists():
        print("No se encontró el script del cliente después del clone.")
        sys.exit(1)
    # Instalar requirements del cliente oficial en el mismo venv
    req = EYE_DIR.parent / "requirements.txt"
    if req.exists():
        run([sys.executable, "-m", "pip", "install", "-r", str(req)])

def have_ffmpeg():
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None

def check_git_available():
    if shutil.which("git") is None:
        print("No se encontró 'git' en PATH. Instala Git para Windows y vuelve a intentar.")
        sys.exit(1)

def validate_input_file(path: Path, max_gb=1):
    # tamaño
    size_gb = path.stat().st_size / (1024**3)
    if size_gb > max_gb:
        print(f"El archivo pesa {size_gb:.2f} GB (> {max_gb} GB). Recórtalo o recomprímelo antes de enviarlo.")
        sys.exit(1)

def validate_mp4_h264(path: Path):
    if not have_ffmpeg():
        return  # sin ffprobe, no validamos
    try:
        info = ffprobe_stream_info(path)
        codec = (info.get("codec_name") or "").lower()
        if codec != "h264":
            print(f"Aviso: el video no es H.264 (detectado: {codec}). Convierte a H.264 o usa --vfr force (que reencodea).")
    except subprocess.CalledProcessError:
        pass

def ffprobe_stream_info(path: Path):
    """Devuelve info del stream de video (codec, framerate, pix_fmt, etc.)."""
    cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=codec_name,avg_frame_rate,r_frame_rate,nb_frames,pix_fmt,profile",
        "-of", "json",
        str(path)
    ]
    res = run(cmd, capture_output=True)
    data = json.loads(res.stdout)
    return (data.get("streams") or [{}])[0]

def ffprobe_frame_times(path: Path, max_frames=500):
    """Devuelve lista de timestamps (segundos) de hasta max_frames para calcular variación."""
    cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "frame=pkt_pts_time,best_effort_timestamp_time",
        "-of", "csv=p=0",
        str(path)
    ]
    res = run(cmd, capture_output=True)
    times = []
    for line in res.stdout.strip().splitlines():
        parts = [p for p in line.split(",") if p and p != "N/A"]
        if not parts:
            continue
        try:
            t = float(parts[-1])
        except ValueError:
            continue
        times.append(t)
        if len(times) >= max_frames:
            break
    return times

def is_h264(path: Path) -> bool:
    try:
        info = ffprobe_stream_info(path)
        codec = (info.get("codec_name") or "").lower()
        return codec == "h264"
    except subprocess.CalledProcessError:
        return False

def is_vfr(path: Path, sample_frames=500, jitter_threshold=0.0015):
    """
    Heurística de VFR:
      1) Compara avg_frame_rate vs r_frame_rate.
      2) Calcula stdev de deltas de timestamps; si > ~1.5 ms, lo consideramos VFR.
    """
    try:
        info = ffprobe_stream_info(path)
        afr = info.get("avg_frame_rate", "0/0")
        rfr = info.get("r_frame_rate", "0/0")

        def parse_fr(fr):
            if fr and "/" in fr:
                num, den = fr.split("/")
                try:
                    num, den = float(num), float(den)
                    return num / den if den != 0 else 0.0
                except Exception:
                    return 0.0
            return float(fr) if fr else 0.0

        afr_f = parse_fr(afr)
        rfr_f = parse_fr(rfr)
        rate_mismatch = (afr_f > 0 and rfr_f > 0 and abs(afr_f - rfr_f) > 0.2)

        times = ffprobe_frame_times(path, max_frames=sample_frames)
        if len(times) < 5:
            return rate_mismatch

        deltas = [b - a for a, b in zip(times, times[1:]) if b >= a]
        if not deltas:
            return rate_mismatch

        stdev = statistics.pstdev(deltas)
        vfr_detected = stdev > jitter_threshold
        return vfr_detected or rate_mismatch
    except subprocess.CalledProcessError:
        return False

def convert_to_cfr(input_path: Path, fps: int, out_path: Path):
    """
    Convierte a H.264 + CFR + yuv420p + faststart.
    -crf 18: muy buena calidad (sube a 20–22 si quieres archivos más chicos)
    """
    cmd = [
        "ffmpeg", "-y",
        "-i", str(input_path),
        "-vf", f"fps={fps}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart",
        str(out_path)
    ]
    run(cmd)

def make_output_path(input_path: Path, user_out: str | None) -> Path:
    """Genera un path de salida. Si no se provee, usa '<input>_eye_contact.mp4' en la misma carpeta."""
    if user_out:
        return Path(user_out).expanduser().resolve()

    stem = input_path.stem
    if stem.endswith("_eye_contact"):
        base_name = stem
    else:
        base_name = f"{stem}_eye_contact"
    candidate = input_path.with_name(base_name + ".mp4")

    # Evitar sobrescribir: agrega (1), (2), ...
    i = 1
    while candidate.exists():
        candidate = input_path.with_name(f"{base_name}({i}).mp4")
        i += 1
    return candidate.resolve()

def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description="NVIDIA Eye Contact NIM (hosted) – wrapper con VFR auto/force/off")
    parser.add_argument("--input", required=True, help="Ruta al video de entrada (MP4 H.264)")
    parser.add_argument("--output", required=False, help="Ruta de salida (MP4). Si se omite, se genera *_eye_contact.mp4")
    parser.add_argument("--vfr", choices=["auto", "force", "off"], default="auto",
                        help="Manejo de VFR: auto (detecta y convierte), force (siempre convierte), off (nunca convierte)")
    parser.add_argument("--fps", type=int, default=30, help="FPS objetivo si se convierte a CFR (default: 30)")
    parser.add_argument("--preview", action="store_true", help="Usar --preview-mode del cliente oficial")
    parser.add_argument("--nim-bitrate", type=int, default=12000000,
                        help="Bitrate de salida NIM en bps (ej. 12000000 = 12 Mbps)")
    args = parser.parse_args()

    api_key = os.getenv("NVIDIA_API_KEY")
    function_id = os.getenv("NVIDIA_FUNCTION_ID", "b75dbca7-b5a4-458c-9275-6d2effeb432a")
    target = os.getenv("NVIDIA_TARGET", "grpc.nvcf.nvidia.com:443")

    if not api_key:
        print("Falta NVIDIA_API_KEY en .env")
        sys.exit(1)

    in_path = Path(args.input).expanduser().resolve()
    if not in_path.exists():
        print(f"No existe el archivo de entrada: {in_path}")
        sys.exit(1)

    validate_input_file(in_path, max_gb=1)
    validate_mp4_h264(in_path)
    out_path = make_output_path(in_path, args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Decidir conversión VFR → CFR
    send_path = in_path
    need_ff = args.vfr in ("auto", "force")
    if need_ff:
        if not have_ffmpeg():
            if args.vfr == "force":
                print("ffmpeg/ffprobe no encontrados y --vfr=force requiere conversión.")
                sys.exit(1)
            else:
                print("Aviso: ffmpeg/ffprobe no encontrados; continúo sin conversión (VFR podría fallar en el servicio).")
        else:
            do_convert = args.vfr == "force"
            if args.vfr == "auto" and not do_convert:
                print("Detectando si el archivo es VFR...")
                if is_vfr(in_path):
                    print("Detectado VFR → convertir a CFR antes de enviar.")
                    do_convert = True
                else:
                    print("No parece VFR → envío sin conversión.")

            if do_convert:
                tmp = out_path.with_suffix(".cfr.mp4")
                convert_to_cfr(in_path, args.fps, tmp)
                send_path = tmp

    # Asegurar cliente oficial
    ensure_repo()

    # Invocar cliente NVIDIA
    cmd = [
        sys.executable, str(CLIENT_SCRIPT),
        "--ssl-mode", "TLS",
        "--ssl-root-cert", certifi.where(),
        "--target", target,
        "--function-id", function_id,
        "--api-key", api_key,
        "--bitrate", str(args.nim_bitrate),
        "--input", str(send_path),
        "--output", str(out_path)
    ]
    if args.preview:
        cmd.insert(2, "--preview-mode")
    run(cmd)

    print(f"\n✅ Listo. Archivo generado: {out_path}")

if __name__ == "__main__":
    main()
