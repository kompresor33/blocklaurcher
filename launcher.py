"""Block Launcher: dodaje instalację do oficjalnego Minecraft Launchera."""
import json
import os
import random
import shutil
import subprocess
import tkinter as tk
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from tkinter import messagebox, ttk

MC_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / ".minecraft"
BG, PANEL, TEXT, GREEN = "#1b2330", "#253044", "#eef2f7", "#4c9a3f"


def get_json(url):
    request = urllib.request.Request(url, headers={"User-Agent": "BlockLauncher"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)


def install_fabric(version):
    """Zapisuje opis wersji Fabric. Pliki gry pobierze oficjalny launcher."""
    base = f"https://meta.fabricmc.net/v2/versions/loader/{version}"
    loaders = get_json(base)
    if not loaders:
        raise ValueError(f"Fabric nie obsługuje wersji {version}.")
    stable = [x for x in loaders if x["loader"].get("stable")] or loaders
    profile = get_json(f"{base}/{stable[0]['loader']['version']}/profile/json")
    folder = MC_DIR / "versions" / profile["id"]
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{profile['id']}.json").write_text(json.dumps(profile), encoding="utf-8")
    return profile["id"]


def add_profile(version_id, ram):
    files = [MC_DIR / name for name in
             ("launcher_profiles.json", "launcher_profiles_microsoft_store.json")]
    files = [f for f in files if f.exists()]
    if not files:
        raise FileNotFoundError(
            "Uruchom raz oficjalny Minecraft Launcher, zaloguj się i zamknij go.")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    for file in files:
        data = json.loads(file.read_text(encoding="utf-8"))
        shutil.copy(file, str(file) + ".bak")  # kopia zapasowa
        data.setdefault("profiles", {})["block-launcher"] = {
            "name": "Block Launcher", "type": "custom", "icon": "Grass",
            "lastVersionId": version_id, "created": now, "lastUsed": now,
            "javaArgs": f"-Xmx{ram}G",
        }
        file.write_text(json.dumps(data, indent=2), encoding="utf-8")


def open_minecraft_launcher():
    exe = Path(os.environ.get("ProgramFiles(x86)", "")) / "Minecraft Launcher" / "MinecraftLauncher.exe"
    if exe.exists():
        subprocess.Popen([str(exe)])
    else:  # wersja z Microsoft Store / Xbox
        subprocess.Popen(["explorer.exe",
                          r"shell:AppsFolder\Microsoft.4297127D64EC6_8wekyb3d8bbwe!Minecraft"])


def create():
    try:
        version_id = version.get()
        if fabric.get():
            version_id = install_fabric(version_id)
        add_profile(version_id, ram.get())
        messagebox.showinfo("Gotowe", "Dodano instalację „Block Launcher”.\n"
                            "W Minecraft Launcher wybierz ją obok przycisku Graj.")
        open_minecraft_launcher()
    except Exception as error:
        messagebox.showerror("Błąd", str(error))


W, H, PURPLE = 960, 560, "#8b6cf0"
window = tk.Tk()
window.title("Block Launcher")
canvas = tk.Canvas(window, width=W, height=H, highlightthickness=0)
canvas.pack()
rng = random.Random(3)


def box(x1, y1, x2, y2, color, **extra):
    return canvas.create_rectangle(x1, y1, x2, y2, fill=color, width=0, **extra)


def text(x, y, value, size=11, color="white", **extra):
    return canvas.create_text(x, y, text=value, fill=color,
                              font=("Segoe UI", size, "bold"), **extra)


def clickable(tag, action):
    canvas.tag_bind(tag, "<Button-1>", lambda e: action())
    canvas.tag_bind(tag, "<Enter>", lambda e: canvas.config(cursor="hand2"))
    canvas.tag_bind(tag, "<Leave>", lambda e: canvas.config(cursor=""))


# Tło: niebo, zorza, góry ze śniegiem, choinki
for y in range(0, H, 8):
    t = y / H
    box(0, y, W, y + 8, f"#{int(18+40*t):02x}{int(24+60*t):02x}{int(52+80*t):02x}")
for x in range(0, W, 12):
    top = 90 + int(50 * abs((x % 320) / 160 - 1)) + rng.randrange(0, 24, 8)
    for i, color in enumerate(("#3fd9b0", "#3aa6a8", "#4c6f9e")):
        box(x, top + i * 24, x + 12, top + i * 24 + 24, color, stipple="gray50")
for x in range(0, W, 8):
    ground = 390 + int(30 * abs((x % 480) / 240 - 1)) // 8 * 8
    box(x, ground, x + 8, H, "#dbe8fb")
for x in range(20, W, 62):
    if 340 < x < 620:
        continue
    base = 390 + rng.randrange(0, 40, 8)
    box(x - 4, base, x + 4, base + 16, "#4a3326")
    for level in range(6):
        half, y = 30 - level * 4, base - level * 14
        box(x - half, y - 14, x + half, y, "#1f4d4a")
        box(x - half, y - 14, x + half, y - 10, "#cfe3f5")

# Bałwan (grafika z kwadratów)
for x1, y1, x2, y2 in ((440, 340, 520, 410), (452, 288, 508, 340), (460, 248, 500, 288)):
    box(x1, y1, x2, y2, "#f4f8ff")
box(456, 240, 504, 250, "#222")
box(466, 216, 494, 240, "#222")
box(468, 260, 474, 266, "#222")
box(486, 260, 492, 266, "#222")
box(478, 270, 498, 276, "#f08a2c")
box(452, 286, 508, 298, "#c0392b")

# Górny pasek i lampki
box(0, 0, W, 56, "#121829")
text(24, 28, "Block Launcher", 15, anchor="w")
for i in range(0, W, 28):
    box(i + 10, 60, i + 18, 70, ("#ff5d5d", "#ffd35d", "#5dff9b", "#5db8ff")[i // 28 % 4])

version = ttk.Combobox(window, width=16)
fabric = tk.BooleanVar(value=False)
ram = tk.Scale(window, from_=2, to=16, orient="horizontal", label="RAM (GB)")
ram.set(4)


def settings():
    mods = MC_DIR / "mods"
    mods.mkdir(parents=True, exist_ok=True)
    os.startfile(mods)


text(720, 28, "Folder modów", tags="mods")
clickable("mods", settings)
canvas.create_window(860, 28, window=tk.Checkbutton(window, text="Fabric", variable=fabric))

# Przycisk GRAJ, wersja i RAM
box(250, 454, 550, 534, PURPLE, tags="play")
for x in range(250, 550, 20):
    box(x, 450, x + 20, 460 + rng.choice((0, 4, 8)), "white", tags="play")
text(400, 496, "GRAJ", 28, tags="play")
clickable("play", create)
box(550, 454, 730, 534, "#1b2238")
text(640, 476, "Wersja Minecraft")
canvas.create_window(640, 510, window=version)
canvas.create_window(840, 494, window=ram)
text(24, 540, "Zamknij Minecraft Launcher przed kliknięciem GRAJ.", 10, "#1b2238", anchor="w")

flakes = [box(x, y, x + 3, y + 3, "white") for x, y in
          ((rng.randrange(W), rng.randrange(70, H)) for _ in range(90))]


def snow():
    for flake in flakes:
        canvas.move(flake, 0, 2)
        x, y = canvas.coords(flake)[:2]
        if y > size[1]:
            canvas.move(flake, 0, 70 * size[1] / H - y)
    window.after(60, snow)


try:
    manifest = get_json("https://piston-meta.mojang.com/mc/game/version_manifest_v2.json")
    version["values"] = [v["id"] for v in manifest["versions"] if v["type"] == "release"]
    version.set(manifest["latest"]["release"])
except Exception:
    messagebox.showwarning("Brak sieci", "Nie pobrano listy wersji. Wpisz wersję ręcznie.")

# Dopasowanie do rozmiaru okna
size = [W, H]
fonts = {i: window.tk.splitlist(canvas.itemcget(i, "font"))
         for i in canvas.find_all() if canvas.type(i) == "text"}


def resize(event):
    canvas.scale("all", 0, 0, event.width / size[0], event.height / size[1])
    size[0], size[1] = event.width, event.height
    k = min(event.width / W, event.height / H)
    for item, (family, points, weight) in fonts.items():
        canvas.itemconfig(item, font=(family, max(6, int(int(points) * k)), weight))
    for item in canvas.find_all():
        if canvas.type(item) == "window":
            widget = window.nametowidget(canvas.itemcget(item, "window"))
            widget.config(font=("Segoe UI", max(6, int(10 * k))))
    ram.config(length=int(110 * k), width=int(14 * k))


canvas.pack_configure(fill="both", expand=True)
canvas.bind("<Configure>", resize)
window.state("zoomed")  # start na całym ekranie

snow()
window.mainloop()
