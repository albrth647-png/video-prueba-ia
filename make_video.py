import subprocess, wave, sys, pathlib, json
ROOT = pathlib.Path(__file__).parent
OUT = ROOT / "salida"; OUT.mkdir(exist_ok=True)
IMG = ROOT / "assets/producto.jpg"
# Texto sin tildes: la voz gratis las lee mejor asi. Los subtitulos si llevan acentos.
TEXTO_VOZ = "Electrodomesticos en Holguin. Calidad y confianza local. Yurislay, equipos y mas. Visitanos hoy."
FRASES = ["Electrodomésticos en Holguín.", "Calidad y confianza local.", "Yurislay, equipos y más.", "¡Visítanos hoy!"]

def run(cmd, inp=None):
    print("+", " ".join(cmd[:5]), "...", flush=True)
    r = subprocess.run(cmd, input=inp, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-1000:]); print(r.stderr[-1000:])
        sys.exit(f"FALLO {cmd[0]} codigo {r.returncode}")
    return r

# 1) Voz con Piper (CPU, gratis, sin GPU)
wav = OUT / "voz.wav"
run(["./piper/piper", "--model", "voz/es_ES-davefx-medium.onnx",
     "--output_file", str(wav)], inp=TEXTO_VOZ)

# 2) Duracion de la voz
with wave.open(str(wav)) as w:
    dur = w.getnframes() / w.getframerate()
print(f"voz dura {dur:.2f} s", flush=True)

# 3) Subtitulos .srt (reparto parejo entre frases)
srt = OUT / "subtitulos.srt"
paso = dur / max(len(FRASES), 1)
lineas = []
for i, f in enumerate(FRASES, 1):
    def ts(s):
        m = int(s // 60); ss = s - m * 60
        return f"00:{m:02d}:{ss:06.3f}".replace(".", ",")
    lineas.append(f"{i}\n{ts((i-1)*paso)} --> {ts(min(i*paso, dur))}\n{f}\n")
srt.write_text("\n".join(lineas), encoding="utf-8")

# 4) Video vertical 1080x1920: fondo difuminado + foto centrada con zoom suave (Ken Burns)
frames = max(int(dur * 30), 1)
vf = (f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
      f"gblur=sigma=40[bg];[0:v]scale=8000:-1,"
      f"zoompan=z='1+0.0015*on':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1080x1920:fps=30,format=yuv420p[fg];"
      f"[bg][fg]overlay=(W-w)/2:100,drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:"
      f"text='YURISLAY - EQUIPOS Y MAS':fontcolor=white:fontsize=64:x=(w-text_w)/2:y=60:"
      f"box=1:boxcolor=black@0.5:boxborderw=12,subtitles={{srt}}[v]")
srt_esc = str(srt.resolve()).replace('\\', '/').replace(':', '\\:')
run(["ffmpeg","-y","-loop","1","-i",str(IMG),"-i",str(wav),
     "-filter_complex",vf.replace("{srt}", srt_esc),"-map","[v]","-map","1:a","-shortest",
     "-c:v","libx264","-preset","fast","-c:a","aac","-b:a","128k",
     str(OUT/"video.mp4")])

# 5) Resumen legible para el log de Actions
info = {}
r = subprocess.run(["ffprobe","-v","quiet","-print_format","json",
                    "-show_format","-show_streams",str(OUT/"video.mp4")],
                   capture_output=True, text=True)
if r.returncode == 0:
    d = json.loads(r.stdout)
    info["formato"] = d.get("format", {}).get("format_name")
    info["duracion_s"] = round(float(d.get("format", {}).get("duration", 0)), 2)
    for s in d.get("streams", []):
        if s.get("codec_type") == "video":
            info["video"] = f'{s.get("codec_name")} {s.get("width")}x{s.get("height")}'
(OUT/"resumen.txt").write_text(json.dumps(info, indent=2), encoding="utf-8")
print(json.dumps(info, indent=2), flush=True)
print("OK video generado en salida/video.mp4", flush=True)
