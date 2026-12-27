"""Block Launcher: dodaje instalację do oficjalnego Minecraft Launchera."""
import hashlib
import json
import os
import random
import shutil
import socket
import struct
import subprocess
import threading
import time
import tkinter as tk
import urllib.parse
import urllib.request
import uuid
import zipfile
import zlib
from datetime import datetime, timezone
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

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


def launcher_files():
    files = [MC_DIR / name for name in
             ("launcher_profiles.json", "launcher_profiles_microsoft_store.json")]
    return [f for f in files if f.exists()]


def add_profile(key, name, version_id, ram, game_dir):
    files = launcher_files()
    if not files:
        raise FileNotFoundError(
            "Uruchom raz oficjalny Minecraft Launcher, zaloguj się i zamknij go.")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    for file in files:
        data = json.loads(file.read_text(encoding="utf-8"))
        shutil.copy(file, str(file) + ".bak")  # kopia zapasowa
        data.setdefault("profiles", {})["block-" + key] = {
            "name": name, "gameDir": str(game_dir), "type": "custom", "icon": "Grass",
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


STORE = MC_DIR / "block_launcher.json"
try:
    profiles = json.loads(STORE.read_text(encoding="utf-8"))
except (OSError, ValueError):
    profiles = {}
current = next(iter(profiles), None)


def game_dir():
    return MC_DIR / "block_profiles" / current


def save():
    profiles[current].update(version=version.get(), fabric=fabric.get(), ram=ram.get())
    MC_DIR.mkdir(parents=True, exist_ok=True)
    STORE.write_text(json.dumps(profiles), encoding="utf-8")


def show(key):
    global current
    current = key
    data = profiles[key]
    version.set(data["version"])
    fabric.set(data["fabric"])
    ram.set(data["ram"])
    chooser["values"] = [x["name"] for x in profiles.values()]
    chooser.current(list(profiles).index(key))


def switch(event=None):
    index = chooser.current()
    save()
    show(list(profiles)[index])


def panel(title, entry=True, ok="Zapisz", ok_color="#4c9a3f"):
    """Okienko w środku launchera. Zwraca wpisany tekst, True albo None."""
    answer = [None]
    top = tk.Frame(window, bg=BG, highlightthickness=4, highlightbackground="#8b6cf0")
    top.place(relx=0.5, rely=0.5, relwidth=0.6, anchor="center")
    header = tk.Frame(top, bg="#121829")
    header.pack(fill="x")
    tk.Label(header, text=title, bg="#121829", fg="white", wraplength=520,
             font=("Segoe UI", 20, "bold")).pack(padx=16, pady=16)
    field = tk.Entry(top, font=("Segoe UI", 22), bg=PANEL, fg=TEXT,
                     insertbackground=TEXT, relief="flat", justify="center")
    if entry:
        field.pack(fill="x", padx=30, pady=(30, 0), ipady=12)

    def done(accept):
        if accept:
            answer[0] = field.get() if entry else True
        top.destroy()

    buttons = tk.Frame(top, bg=BG)
    buttons.pack(pady=30)
    round_button(buttons, ok, ok_color, lambda: done(True), 200).pack(side="left", padx=8)
    round_button(buttons, "Anuluj", "#2b3656", lambda: done(False), 200).pack(side="left", padx=8)
    field.bind("<Return>", lambda e: done(True))
    field.bind("<Escape>", lambda e: done(False))
    top.wait_visibility()
    top.grab_set()
    field.focus_set()
    window.wait_window(top)
    return answer[0]


def new_profile():
    name = panel("Nowy profil: podaj nazwę", ok="Utwórz")
    if name and name.strip():
        save()
        key = uuid.uuid4().hex[:8]
        profiles[key] = dict(profiles[current], name=name.strip())
        show(key)
        save()


def rename_profile():
    name = panel("Nowa nazwa profilu")
    if name and name.strip():
        profiles[current]["name"] = name.strip()
        save()
        show(current)


def delete_profile():
    if len(profiles) == 1:
        messagebox.showinfo("Profil", "Musi zostać przynajmniej jeden profil.")
        return
    if not panel("Usunąć profil? Światy i mody zostaną.", entry=False,
                 ok="Usuń", ok_color="#c0392b"):
        return
    for file in launcher_files():
        data = json.loads(file.read_text(encoding="utf-8"))
        data.get("profiles", {}).pop("block-" + current, None)
        file.write_text(json.dumps(data, indent=2), encoding="utf-8")
    del profiles[current]
    show(next(iter(profiles)))
    save()


def mods_folder():
    folder = game_dir() / "mods"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def add_mods():
    if not fabric.get():
        messagebox.showinfo("Mody", "Najpierw zaznacz Fabric dla tego profilu.")
        return
    chosen = filedialog.askopenfilenames(title="Wybierz mody",
                                         filetypes=[("Mody", "*.jar")])
    for path in chosen:
        shutil.copy(path, mods_folder())
    if chosen:
        save()
        messagebox.showinfo("Mody", f"Dodano mody: {len(chosen)}")


API = "https://api.modrinth.com/v2"


def query(**params):
    return urllib.parse.urlencode({k: json.dumps(v) if isinstance(v, list) else v
                                   for k, v in params.items()})


def search_mods(phrase, game):
    facets = [["project_type:mod"], ["categories:fabric"], [f"versions:{game}"]]
    return get_json(f"{API}/search?{query(query=phrase, facets=facets, limit=20)}")["hits"]


def download_mod(project, game, folder, done):
    """Pobiera mod i mody, których wymaga (np. Fabric API)."""
    if project in done:
        return
    done.add(project)
    found = get_json(f"{API}/project/{project}/version?"
                     f"{query(loaders=['fabric'], game_versions=[game])}")
    if not found:
        raise ValueError(f"Brak wymaganego moda dla wersji {game}.")
    file = next((f for f in found[0]["files"] if f["primary"]), found[0]["files"][0])
    target = folder / Path(file["filename"]).name
    if not target.exists():
        request = urllib.request.Request(file["url"], headers={"User-Agent": "BlockLauncher"})
        with urllib.request.urlopen(request, timeout=60) as response:
            data = response.read()
        if hashlib.sha1(data).hexdigest() != file["hashes"]["sha1"]:
            raise ValueError("Plik pobrał się uszkodzony. Spróbuj ponownie.")
        target.write_bytes(data)
    for need in found[0]["dependencies"]:
        if need["dependency_type"] == "required" and need["project_id"]:
            download_mod(need["project_id"], game, folder, done)


def browse_mods():
    fabric.set(True)  # mody z tej wyszukiwarki wymagają Fabric
    game = version.get()
    top = tk.Frame(window, bg=BG, highlightthickness=4, highlightbackground="#8b6cf0")
    top.place(relx=0.5, rely=0.5, relwidth=0.72, relheight=0.82, anchor="center")
    top.grab_set()  # profil nie zmieni się, gdy panel jest otwarty
    header = tk.Frame(top, bg="#121829")
    header.pack(fill="x")
    tk.Label(header, text=f"Mody dla Minecraft {game}", bg="#121829", fg="white",
             font=("Segoe UI", 18, "bold")).pack(side="left", padx=14, pady=10)
    round_button(header, "✕ Zamknij", "#c0392b", top.destroy, 130).pack(
        side="right", padx=14)
    phrase = tk.Entry(top, font=("Segoe UI", 15), bg=PANEL, fg=TEXT,
                      insertbackground=TEXT, relief="flat")
    phrase.pack(fill="x", padx=14, pady=12, ipady=6)
    phrase.focus_set()
    buttons = tk.Frame(top, bg=BG)
    buttons.pack(side="bottom", fill="x")
    results = tk.Listbox(top, font=("Segoe UI", 13), bg=PANEL, fg=TEXT, relief="flat",
                         highlightthickness=0, activestyle="none",
                         selectbackground="#8b6cf0", selectforeground="white")
    results.pack(fill="both", expand=True, padx=14)
    hits = []

    def run(action):
        top.config(cursor="watch")
        top.update()
        try:
            action()
        except Exception as error:
            messagebox.showerror("Błąd", str(error))
        if top.winfo_exists():
            top.config(cursor="")

    def find():
        hits[:] = search_mods(phrase.get(), game)
        results.delete(0, "end")
        for hit in hits:
            results.insert("end", f"{hit['title']}  (pobrania: {hit['downloads']})")
        if not hits:
            results.insert("end", "Brak modów dla tej wersji.")

    def install():
        chosen = results.curselection()
        if not chosen or not hits:
            return
        done = set()
        download_mod(hits[chosen[0]]["project_id"], game, mods_folder(), done)
        save()
        messagebox.showinfo("Gotowe", f"Zainstalowano (z wymaganymi): {len(done)}")

    phrase.bind("<Return>", lambda e: run(find))
    for caption, color, command in (
            ("Szukaj", "#2f7fd1", lambda: run(find)),
            ("Pobierz zaznaczony", GREEN, lambda: run(install)),
            ("Dodaj z pliku", "#8b6cf0", add_mods)):
        width = 210 if caption.startswith("Pobierz") else 160
        round_button(buttons, caption, color, command, width).pack(
            side="left", padx=(14, 0), pady=12)
    run(find)  # na start najpopularniejsze mody


def rounded(cv, x1, y1, x2, y2, r, color, **extra):
    """Prostokąt z zaokrąglonymi rogami."""
    points = [x1+r, y1, x1+r, y1, x2-r, y1, x2-r, y1, x2, y1, x2, y1+r, x2, y1+r,
              x2, y2-r, x2, y2-r, x2, y2, x2-r, y2, x2-r, y2, x1+r, y2, x1+r, y2,
              x1, y2, x1, y2-r, x1, y2-r, x1, y1+r, x1, y1+r, x1, y1]
    return cv.create_polygon(points, smooth=True, fill=color, outline="", **extra)


def round_button(parent, caption, color, command, width):
    button = tk.Canvas(parent, width=width, height=40, bg=parent["bg"],
                       highlightthickness=0, cursor="hand2")
    rounded(button, 0, 0, width, 40, 18, color)
    button.create_text(width / 2, 20, text=caption, fill="white",
                       font=("Segoe UI", 12, "bold"))
    button.bind("<Button-1>", lambda e: command())
    return button


SERVERS = ["hypixel.net", "anarchia.gg", "minestar.gg", "mcpvp.club",
           "minemen.club", "craftcube.pl", "craftmc.pl"]
SERVER_FILE = MC_DIR / "block_servers.json"


def varint(number):
    number &= 0xFFFFFFFF
    out = b""
    while number > 0x7F:
        out += bytes([number & 0x7F | 0x80])
        number >>= 7
    return out + bytes([number])


def read_varint(stream):
    result = 0
    for shift in range(0, 35, 7):
        byte = stream.read(1)[0]
        result |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return result
    raise ValueError("Zła odpowiedź serwera")


def ping(address):
    """Zwraca (graczy online, ping w ms) albo None."""
    host, _, port = address.partition(":")
    try:
        port = int(port or 25565)
        start = time.monotonic()
        with socket.create_connection((host, port), timeout=4) as sock:
            delay = int((time.monotonic() - start) * 1000)
            hello = (b"\x00" + varint(-1) + varint(len(host.encode())) + host.encode()
                     + struct.pack(">H", port) + b"\x01")
            sock.sendall(varint(len(hello)) + hello + b"\x01\x00")
            with sock.makefile("rb") as stream:
                read_varint(stream)
                read_varint(stream)
                data = json.loads(stream.read(read_varint(stream)))
        return data["players"]["online"], delay
    except (OSError, ValueError, KeyError, IndexError):
        return None


def nbt_string(value):
    raw = value.encode("utf-8")
    return struct.pack(">H", len(raw)) + raw


def add_server(folder, address):
    """Dopisuje serwer do listy w grze (servers.dat), nie kasując innych."""
    file = folder / "servers.dat"
    head = b"\x09" + nbt_string("servers")
    entry = (b"\x08" + nbt_string("name") + nbt_string(address)
             + b"\x08" + nbt_string("ip") + nbt_string(address) + b"\x00")
    folder.mkdir(parents=True, exist_ok=True)
    if not file.exists():
        file.write_bytes(b"\x0a\x00\x00" + head + b"\x0a" + struct.pack(">i", 1)
                         + entry + b"\x00")
        return
    data = file.read_bytes()
    if nbt_string("ip") + nbt_string(address) in data:
        return
    at = data.index(head) + len(head)
    count = struct.unpack(">i", data[at + 1:at + 5])[0]
    shutil.copy(file, str(file) + ".bak")
    file.write_bytes(data[:at] + b"\x0a" + struct.pack(">i", count + 1) + entry
                     + data[at + 5:])


def browse_servers():
    top = tk.Frame(window, bg="#14141c", highlightthickness=2,
                   highlightbackground="#8b6cf0")
    top.place(relx=0.5, rely=0.5, relwidth=0.82, relheight=0.92, anchor="center")
    top.grab_set()
    try:
        own = json.loads(SERVER_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        own = []
    results, state = {}, {"own": False}
    bar = tk.Frame(top, bg="#14141c")
    bar.pack(fill="x", padx=16, pady=10)
    tk.Label(bar, text="Serwery", bg="#14141c", fg="white",
             font=("Segoe UI", 22, "bold")).pack(side="left")
    round_button(bar, "✕ Zamknij", "#c0392b", top.destroy, 130).pack(side="right")
    tabs = tk.Frame(top, bg="#14141c")
    tabs.pack(fill="x", padx=16)
    rows = tk.Frame(top, bg="#14141c")

    def join(address):
        try:
            save()
            add_server(game_dir(), address)
        except Exception as error:
            messagebox.showerror("Błąd", str(error))
            return
        top.destroy()
        create()

    def draw():
        for child in rows.winfo_children():
            child.destroy()
        names = own if state["own"] else SERVERS
        names = sorted(names, key=lambda n: -(results.get(n) or (0, 0))[0])
        if not names:
            tk.Label(rows, text="Wpisz adres poniżej i dodaj swój serwer.",
                     bg="#14141c", fg=TEXT, font=("Segoe UI", 13)).pack(pady=20)
        for place, name in enumerate(names[:7], 1):
            row = tk.Frame(rows, bg="#20202c")
            row.pack(fill="x", pady=3)
            color = {1: "#c9a6ff", 2: "#8fc7ff", 3: "#8fe0b0"}.get(place, "#9aa8bd")
            tk.Label(row, text=f"#{place}", width=4, bg="#20202c", fg=color,
                     font=("Segoe UI", 18, "bold")).pack(side="left")
            tk.Label(row, text=name, bg="#20202c", fg="white",
                     font=("Segoe UI", 14, "bold")).pack(side="left")
            round_button(row, "Dołącz", "#8b6cf0", lambda n=name: join(n), 110).pack(
                side="right", padx=10, pady=4)
            found = results.get(name, "wait")
            info = ("sprawdzam…" if found == "wait" else "brak odpowiedzi" if not found
                    else f"{found[0]} online, {found[1]} ms")
            tk.Label(row, text=info, bg="#20202c", fg="#9aa8bd",
                     font=("Segoe UI", 12)).pack(side="right", padx=10)

    def check(names):
        for name in names:
            threading.Thread(target=lambda n=name: results.update({n: ping(n)}),
                             daemon=True).start()

    def refresh(seen=-1):
        if top.winfo_exists():
            if len(results) != seen:
                draw()
            top.after(500, refresh, len(results))

    def tab(show_own):
        state["own"] = show_own
        draw()

    def add_own():
        address = entry.get().strip().lower()
        if address and address not in own:
            own.insert(0, address)
            MC_DIR.mkdir(parents=True, exist_ok=True)
            SERVER_FILE.write_text(json.dumps(own), encoding="utf-8")
            check([address])
        tab(True)

    round_button(tabs, "Topka serwerów", "#2b3656", lambda: tab(False), 170).pack(side="left")
    round_button(tabs, "Twoje serwery", "#2b3656", lambda: tab(True), 170).pack(
        side="left", padx=8)
    bottom = tk.Frame(top, bg="#14141c")
    bottom.pack(side="bottom", fill="x", padx=16, pady=10)
    entry = tk.Entry(bottom, font=("Segoe UI", 13), bg="#20202c", fg="white",
                     insertbackground="white", relief="flat")
    entry.pack(side="left", fill="x", expand=True, ipady=7)
    round_button(bottom, "Dodaj serwer", GREEN, add_own, 160).pack(side="left", padx=(10, 0))
    rows.pack(fill="both", expand=True, padx=16, pady=8)
    check(SERVERS + own)
    refresh()


class Dropdown(tk.Canvas):
    """Zaokrąglona lista, która wysuwa się z animacją."""

    def __init__(self, parent, width, up=False):
        super().__init__(parent, highlightthickness=0, cursor="hand2")
        self.base, self.up, self.k = width, up, 1.0
        self.items, self.value, self.popup = [], "", None
        self.bind("<Button-1>", lambda e: self.close() if self.popup else self.open())
        parent.bind("<Button-1>", self.outside, add="+")
        parent.bind("<Escape>", lambda e: self.close(), add="+")
        self.draw()

    def draw(self):
        w, h = int(self.base * self.k), int(34 * self.k)
        tk.Canvas.config(self, width=w, height=h)
        self.delete("all")
        rounded(self, 0, 0, w, h, int(14 * self.k), "#8b6cf0")
        font = ("Segoe UI", max(6, int(11 * self.k)), "bold")
        shown = self.value if len(self.value) <= 13 else self.value[:12] + "…"
        self.create_text(12 * self.k, h / 2, text=shown, fill="white",
                         font=font, anchor="w")
        self.create_text(w - 14 * self.k, h / 2, text="▲" if self.popup else "▼",
                         fill="white", font=font)

    def config(self, font=None, **options):
        if font:  # skalowanie razem z oknem
            self.k = font[1] / 10
            self.close()
            self.draw()

    def __setitem__(self, key, values):
        self.items = list(values)

    def get(self):
        return self.value

    def set(self, value):
        self.value = value
        self.draw()

    def current(self, index=None):
        if index is None:
            return self.items.index(self.value)
        self.set(self.items[index])

    def open(self):
        if not self.items:
            return
        root = self.winfo_toplevel()
        x = self.winfo_rootx() - root.winfo_rootx()
        y = self.winfo_rooty() - root.winfo_rooty()
        width, rows = self.winfo_width(), min(8, len(self.items))
        self.popup = tk.Frame(root, bg="#8b6cf0")
        choices = tk.Listbox(self.popup, bg="#1b2238", fg="white", relief="flat",
                             highlightthickness=0, activestyle="none", height=rows,
                             selectbackground="#8b6cf0",
                             font=("Segoe UI", max(6, int(11 * self.k))))
        choices.insert("end", *self.items)
        choices.place(x=2, y=2, width=width - 4, height=choices.winfo_reqheight())
        full = choices.winfo_reqheight() + 4
        if self.value in self.items:
            index = self.items.index(self.value)
            choices.selection_set(index)
            choices.see(index)
        choices.bind("<ButtonRelease-1>", lambda e: self.pick(choices.nearest(e.y)))
        self.draw()
        self.slide(self.popup, x, y, width, full, 1)

    def slide(self, popup, x, y, width, full, step):
        if popup is not self.popup:
            return
        height = max(1, int(full * (1 - (1 - step / 12) ** 3)))  # zwalnia pod koniec
        top = y - height if self.up else y + self.winfo_height()
        popup.place(x=x, y=top, width=width, height=height)
        popup.lift()
        if step < 12:
            self.after(14, self.slide, popup, x, y, width, full, step + 1)

    def pick(self, index):
        self.value = self.items[index]
        self.close()
        self.event_generate("<<ComboboxSelected>>")

    def close(self):
        if self.popup:
            self.popup.destroy()
            self.popup = None
            self.draw()

    def outside(self, event):
        if self.popup and event.widget is not self \
                and not str(event.widget).startswith(str(self.popup)):
            self.close()


FPS_MODS = ["sodium", "lithium", "ferrite-core", "immediatelyfast", "entityculling"]


def fps_boost():
    """Instaluje w profilu sprawdzone mody zwiększające wydajność."""
    fabric.set(True)
    window.config(cursor="watch")
    window.update()
    done, ok, failed = set(), [], []
    for mod in FPS_MODS:
        try:
            download_mod(mod, version.get(), mods_folder(), done)
            ok.append(mod)
        except Exception:
            failed.append(mod)
    window.config(cursor="")
    save()
    message = "Zainstalowano: " + (", ".join(ok) or "nic")
    if failed:
        message += "\nNie udało się: " + ", ".join(failed)
    messagebox.showinfo("FPS Boost", message)


def button_png(fill, border):
    """Obrazek zaokrąglonego przycisku 200x20 w formacie PNG."""
    rows = b""
    for y in range(20):
        rows += b"\x00"
        for x in range(200):
            dx, dy = min(x, 199 - x), min(y, 19 - y)
            if dx + dy < 2:
                rows += bytes(4)  # przezroczysty róg
            else:
                edge = dx == 0 or dy == 0 or dx + dy == 2
                rows += bytes(border if edge else fill) + b"\xff"

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data)))

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 200, 20, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def resource_format(game):
    jar = MC_DIR / "versions" / game / f"{game}.jar"
    if not jar.exists():
        raise ValueError(f"Najpierw uruchom raz wersję {game} (kliknij GRAJ, wejdź do "
                         "gry i ją zamknij), a potem kliknij Styl menu.")
    with zipfile.ZipFile(jar) as archive:
        info = json.loads(archive.read("version.json"))["pack_version"]
    return info.get("resource_major", info.get("resource"))


def menu_style():
    try:
        number = resource_format(version.get())
        pack = game_dir() / "resourcepacks" / "BlockLauncherMenu"
        assets = pack / "assets" / "minecraft"
        sprites = assets / "textures" / "gui" / "sprites" / "widget"
        for folder in (sprites, assets / "texts", assets / "lang"):
            folder.mkdir(parents=True, exist_ok=True)
        meta = {"description": "Block Launcher by kompresor33"}
        if number >= 65:
            meta.update(min_format=number, max_format=number)
        else:
            meta["pack_format"] = number
        (pack / "pack.mcmeta").write_text(json.dumps({"pack": meta}), encoding="utf-8")
        scaling = json.dumps({"gui": {"scaling": {
            "type": "nine_slice", "width": 200, "height": 20, "border": 3}}})
        for name, fill, border in (
                ("button", (58, 48, 110), (139, 108, 240)),
                ("button_highlighted", (139, 108, 240), (255, 255, 255)),
                ("button_disabled", (40, 42, 56), (80, 84, 100))):
            (sprites / f"{name}.png").write_bytes(button_png(fill, border))
            (sprites / f"{name}.png.mcmeta").write_text(scaling, encoding="utf-8")
        (assets / "texts" / "splashes.txt").write_text(
            "by kompresor33!\nBlock Launcher!\n", encoding="utf-8")
        (assets / "lang" / "pl_pl.json").write_text(json.dumps({
            "menu.game": "Block Launcher", "menu.returnToGame": "Graj dalej",
            "menu.singleplayer": "Twoje światy", "menu.multiplayer": "Serwery"}),
            encoding="utf-8")
        enable_pack(game_dir() / "options.txt", "file/BlockLauncherMenu")
        messagebox.showinfo("Styl menu", "Gotowe. Uruchom grę ponownie, kliknij GRAJ.")
    except Exception as error:
        messagebox.showerror("Styl menu", str(error))


def enable_pack(options, pack):
    lines = (options.read_text(encoding="utf-8").splitlines()
             if options.exists() else ["lang:pl_pl"])
    packs = ["vanilla"]
    for line in lines:
        if line.startswith("resourcePacks:"):
            packs = json.loads(line.split(":", 1)[1])
    if pack not in packs:
        packs.append(pack)
    lines = [x for x in lines if not x.startswith("resourcePacks:")]
    lines.append("resourcePacks:" + json.dumps(packs, separators=(",", ":")))
    options.parent.mkdir(parents=True, exist_ok=True)
    options.write_text("\n".join(lines) + "\n", encoding="utf-8")


def create():
    try:
        save()
        version_id = version.get()
        if fabric.get():
            version_id = install_fabric(version_id)
        folder = game_dir()
        folder.mkdir(parents=True, exist_ok=True)
        options = folder / "options.txt"
        if not options.exists():
            options.write_text("lang:pl_pl\n", encoding="utf-8")  # gra po polsku
        name = profiles[current]["name"]
        add_profile(current, name, version_id, ram.get(), folder)
        messagebox.showinfo("Gotowe", f"W Minecraft Launcher wybierz „{name}” obok Graj.")
        open_minecraft_launcher()
    except Exception as error:
        messagebox.showerror("Błąd", str(error))


W, H, PURPLE = 960, 560, "#8b6cf0"
window = tk.Tk()
window.title("Block Launcher")
icon = tk.PhotoImage(width=16, height=16)  # ikona okna: trawa ze śniegiem
for color, top, bottom in (("#f4f8ff", 0, 5), ("#4c9a3f", 5, 7), ("#79553a", 7, 16)):
    icon.put(color, to=(0, top, 16, bottom))
window.iconphoto(True, icon)
canvas = tk.Canvas(window, width=W, height=H, highlightthickness=0)
canvas.pack()
rng = random.Random(3)


def box(x1, y1, x2, y2, color, **extra):
    return canvas.create_rectangle(x1, y1, x2, y2, fill=color, width=0, **extra)


def text(x, y, value, size=11, color="white", **extra):
    return canvas.create_text(x, y, text=value, fill=color,
                              font=("Segoe UI", size, "bold"), **extra)


editing = [False]  # tryb przesuwania elementów


def clickable(tag, action):
    canvas.tag_bind(tag, "<Button-1>", lambda e: None if editing[0] and tag != "layout" else action())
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

version = Dropdown(window, 140, up=True)
tk.Canvas.configure(version, bg="#1b2238")
fabric = tk.BooleanVar(value=False)
ram = tk.Scale(window, from_=2, to=16, orient="horizontal", label="RAM (GB)")
ram.set(4)


rounded(canvas, 50, 464, 210, 520, 28, "#2b3656", tags="servers")
text(130, 492, "Serwery", 15, tags="servers")
clickable("servers", browse_servers)

rounded(canvas, 50, 406, 210, 454, 24, GREEN, tags="fps")
text(130, 430, "⚡ FPS Boost", 13, tags="fps")
clickable("fps", fps_boost)

rounded(canvas, 50, 348, 210, 396, 24, PURPLE, tags="style")
text(130, 372, "Styl menu", 13, tags="style")
clickable("style", menu_style)

chooser = Dropdown(window, 130)
tk.Canvas.configure(chooser, bg="#121829")
chooser.bind("<<ComboboxSelected>>", switch)
canvas.create_window(270, 28, window=chooser)
for x, caption, tag, action in (
        (380, "Nowy", "new", new_profile),
        (470, "Zmień nazwę", "rename", rename_profile),
        (550, "Usuń", "delete", delete_profile),
        (640, "Dodaj mod", "add", browse_mods),
        (760, "Folder modów", "folder", lambda: os.startfile(mods_folder()))):
    half = {"new": 28, "rename": 50, "delete": 28, "add": 46, "folder": 62}[tag]
    rounded(canvas, x - half, 12, x + half, 44, 16,
            "#c0392b" if tag == "delete" else "#2b3656", tags=tag)
    text(x, 28, caption, tags=tag)
    clickable(tag, action)
rounded(canvas, 834, 12, 926, 44, 16, "#2b3656")
canvas.create_window(880, 28, window=tk.Checkbutton(
    window, text="Fabric", variable=fabric, bg="#2b3656", fg="white",
    selectcolor="#121829", activebackground="#2b3656", activeforeground="white",
    highlightthickness=0))

# Przycisk GRAJ, wersja i RAM
rounded(canvas, 250, 450, 544, 534, 30, PURPLE, tags="play")
rounded(canvas, 266, 455, 528, 465, 5, "#b9a6ff", tags="play")  # połysk
text(400, 496, "GRAJ", 28, tags="play")
clickable("play", create)
rounded(canvas, 552, 450, 730, 534, 30, "#1b2238")
rounded(canvas, 778, 456, 902, 532, 24, "#1b2238")  # tło RAM
text(640, 476, "Wersja Minecraft")
canvas.create_window(640, 510, window=version)
ram.config(bg="#1b2238", fg="white", troughcolor=PURPLE, highlightthickness=0,
           borderwidth=0)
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
    version["values"] = ["1.21.4"]
    version.set("1.21.4")
    messagebox.showwarning("Brak sieci", "Nie pobrano listy wersji.")

rounded(canvas, 718, 536, 950, 558, 11, "#8b6cf0")  # fioletowa ramka
rounded(canvas, 720, 538, 948, 556, 9, "#0b0b10")
text(834, 547, "BLOCKLAUNCHER  by kompresor33", 8, "#b9a6ff")

# Własny układ: przeciąganie elementów
LAYOUT_FILE = MC_DIR / "block_layout.json"
BUTTONS = ("polygon", "text", "window")
GROUPS = {  # nazwa: (obszar na ekranie, typy elementów)
    "style": ((48, 346, 212, 398), BUTTONS), "fps": ((48, 404, 212, 456), BUTTONS),
    "servers": ((48, 462, 212, 522), BUTTONS), "play": ((248, 448, 546, 536), BUTTONS),
    "version": ((550, 448, 732, 536), BUTTONS), "ram": ((776, 454, 904, 534), BUTTONS),
    "badge": ((716, 534, 952, 560), BUTTONS), "snowman": ((430, 214, 530, 412), ("rectangle",)),
}
for name, ((x1, y1, x2, y2), kinds) in GROUPS.items():
    for item in canvas.find_all():
        points = canvas.coords(item)
        if (item not in flakes and canvas.type(item) in kinds
                and x1 <= min(points[0::2]) and max(points[0::2]) <= x2
                and y1 <= min(points[1::2]) and max(points[1::2]) <= y2):
            canvas.addtag_withtag("move-" + name, item)
try:
    offsets = json.loads(LAYOUT_FILE.read_text(encoding="utf-8"))
except (OSError, ValueError):
    offsets = {}
for name, (dx, dy) in offsets.items():
    canvas.move("move-" + name, dx, dy)
drag = {}


def start_drag(event):
    drag.clear()
    if not editing[0]:
        return
    for item in reversed(canvas.find_overlapping(event.x, event.y, event.x, event.y)):
        for tag in canvas.gettags(item):
            if tag.startswith("move-"):
                drag.update(name=tag[5:], x=event.x, y=event.y)
                return


def do_drag(event):
    if not drag:
        return
    dx, dy = event.x - drag["x"], event.y - drag["y"]
    canvas.move("move-" + drag["name"], dx, dy)
    old = offsets.get(drag["name"], (0, 0))
    offsets[drag["name"]] = (old[0] + dx * W / size[0], old[1] + dy * H / size[1])
    drag.update(x=event.x, y=event.y)


def save_layout():
    MC_DIR.mkdir(parents=True, exist_ok=True)
    LAYOUT_FILE.write_text(json.dumps(offsets), encoding="utf-8")


def toggle_layout():
    editing[0] = not editing[0]
    canvas.itemconfig(layout_text, text="Zapisz układ" if editing[0] else "Układ")
    canvas.itemconfig("reset", state="normal" if editing[0] else "hidden")
    if not editing[0]:
        save_layout()


def reset_layout():
    for name, (dx, dy) in offsets.items():
        canvas.move("move-" + name, -dx * size[0] / W, -dy * size[1] / H)
    offsets.clear()
    save_layout()


canvas.bind("<ButtonPress-1>", start_drag, add="+")
canvas.bind("<B1-Motion>", do_drag)
rounded(canvas, 50, 290, 210, 338, 24, "#2b3656", tags="layout")
layout_text = text(130, 314, "Układ", 13, tags="layout")
clickable("layout", toggle_layout)
rounded(canvas, 50, 236, 210, 280, 22, "#c0392b", tags="reset", state="hidden")
text(130, 258, "Reset", 13, tags="reset", state="hidden")
canvas.tag_bind("reset", "<Button-1>", lambda e: reset_layout())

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

if not profiles:
    current = "main"
    profiles[current] = {"name": "Block Launcher", "version": version.get(),
                         "fabric": False, "ram": 4}
show(current)

snow()
window.mainloop()
