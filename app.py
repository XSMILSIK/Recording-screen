import ctypes, datetime, pathlib, re, subprocess, time, tkinter as tk
from tkinter import messagebox
import imageio_ffmpeg

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
FOLDER = pathlib.Path.home() / "Videos" / "ScreenForge"
FOLDER.mkdir(parents=True, exist_ok=True)
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
NO_MIC = "Без микрофона"
proc = log = out = None
started = 0

def run(args):
    r = subprocess.run([FFMPEG, "-hide_banner", *args], stdin=subprocess.DEVNULL,
                       capture_output=True, creationflags=NOWIN)
    return r.stderr.decode("utf-8", "replace")

def microphones():
    text = run(["-list_devices", "true", "-f", "dshow", "-i", "dummy"])
    return re.findall(r'"([^"]+)" \(audio\)', text)

def start():
    global proc, log, out, started
    out = FOLDER / f"{datetime.datetime.now():%Y-%m-%d_%H-%M-%S}.mp4"
    cmd = [FFMPEG, "-y", "-thread_queue_size", "512",
           "-f", "gdigrab", "-framerate", "10000", "-i", "desktop"]
    if mic.get() != NO_MIC:
        cmd += ["-thread_queue_size", "512", "-f", "dshow",
                "-i", f"audio={mic.get()}", "-c:a", "aac", "-b:a", "160k"]
    cmd += ["-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264",
            "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
            "-g", "60",
            # фрагментированный MP4: файл читается даже после сбоя
            "-movflags", "+frag_keyframe+empty_moov+default_base_moof",
            "-flush_packets", "1", str(out)]
    log = open(out.with_suffix(".log"), "wb")
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                            stderr=log, creationflags=NOWIN)
    started = time.time()
    button.config(text="■ Стоп")
    tick()

def stop():
    global proc
    p, proc = proc, None
    try:
        p.communicate(b"q", timeout=15)
    except (subprocess.TimeoutExpired, OSError):
        p.kill()
        p.wait()
    log.close()
    button.config(text="● Запись")
    info = run(["-i", str(out)]) if out.exists() else ""
    found = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", info)
    ok = found and "Video:" in info and any(float(x) > 0 for x in found.groups())
    if ok:
        status.config(text=f"Сохранено: {out.name}", fg="green")
    else:
        status.config(text="Ошибка записи", fg="red")
        messagebox.showerror("ScreenForge", f"Видео не записалось. Лог:\n{log.name}")

def tick():
    if proc is None:
        return
    if proc.poll() is not None:
        stop()
        return
    s = int(time.time() - started)
    status.config(text=f"● Идёт запись {s // 60:02}:{s % 60:02}", fg="red")
    root.after(500, tick)

def close():
    if proc:
        stop()
    root.destroy()

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except (AttributeError, OSError):
    pass
root = tk.Tk()
root.title("ScreenForge")
mic = tk.StringVar(value=NO_MIC)
tk.OptionMenu(root, mic, NO_MIC, *microphones()).pack(padx=30, pady=10)
button = tk.Button(root, text="● Запись", font=("Segoe UI", 18),
                   command=lambda: stop() if proc else start())
button.pack(padx=30, pady=10)
status = tk.Label(root, text="Готово к записи")
status.pack(padx=30)
tk.Button(root, text="Открыть папку",
          command=lambda: __import__("os").startfile(FOLDER)).pack(pady=10)
root.protocol("WM_DELETE_WINDOW", close)
root.mainloop()
