"""Block Launcher: dodaje instalację do oficjalnego Minecraft Launchera."""
import json
import os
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


window = tk.Tk()
window.title("Block Launcher")
window.configure(bg=BG, padx=32, pady=20)
window.resizable(False, False)


def label(text, size=10):
    tk.Label(window, text=text, bg=BG, fg=TEXT,
             font=("Segoe UI", size)).pack(anchor="w", pady=(8, 2))


label("Block Launcher", 22)
label("Zamknij Minecraft Launcher przed kliknięciem przycisku.")
label("Wersja gry")
version = ttk.Combobox(window, width=40)
version.pack(fill="x")
fabric = tk.BooleanVar(value=False)
tk.Checkbutton(window, text="Użyj Fabric (mody)", variable=fabric, bg=BG, fg=TEXT,
               selectcolor=PANEL, activebackground=BG,
               activeforeground=TEXT).pack(anchor="w", pady=6)
label("Pamięć RAM (GB)")
ram = tk.Scale(window, from_=2, to=16, orient="horizontal", bg=BG, fg=TEXT,
               troughcolor=PANEL, highlightthickness=0)
ram.set(4)
ram.pack(fill="x")
tk.Button(window, text="Dodaj i otwórz Minecraft", command=create, bg=GREEN, fg=TEXT,
          relief="flat", font=("Segoe UI", 14, "bold"), pady=8).pack(fill="x", pady=(16, 0))

try:
    manifest = get_json("https://piston-meta.mojang.com/mc/game/version_manifest_v2.json")
    version["values"] = [v["id"] for v in manifest["versions"] if v["type"] == "release"]
    version.set(manifest["latest"]["release"])
except Exception:
    messagebox.showwarning("Brak sieci", "Nie pobrano listy wersji. Wpisz wersję ręcznie.")

window.mainloop()
