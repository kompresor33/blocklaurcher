"""Launcher Minecraft: Java Edition z logowaniem przez konto Microsoft."""
import json
import os
import random
import subprocess
import threading
import time
import tkinter as tk
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tkinter import messagebox, ttk

import minecraft_launcher_lib as mll

# Wpisz identyfikator swojej aplikacji Azure (patrz README.md)
CLIENT_ID = "WPISZ-SWOJ-CLIENT-ID"
PORT = 8765
REDIRECT = f"http://localhost:{PORT}"

MC_DIR = mll.utils.get_minecraft_directory()
CONFIG = Path.home() / ".block_launcher.json"
BG, PANEL, TEXT, MUTED, GREEN = "#1b2330", "#253044", "#eef2f7", "#9aa8bd", "#4c9a3f"


def load_config():
    try:
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_config(data):
    CONFIG.write_text(json.dumps(data), encoding="utf-8")
    os.chmod(CONFIG, 0o600)  # token logowania: tylko dla właściciela


def wait_for_redirect():
    """Czeka (maks. 3 min) na przekierowanie z logowania Microsoft."""
    result = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if "code=" in self.path or "error=" in self.path:
                result["url"] = REDIRECT + self.path
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write("Gotowe. Wróć do launchera.".encode())

        def log_message(self, *args):
            pass

    with HTTPServer(("localhost", PORT), Handler) as server:
        server.timeout = 1
        deadline = time.monotonic() + 180
        while "url" not in result:
            if time.monotonic() > deadline:
                raise TimeoutError("Nie ukończono logowania. Spróbuj ponownie.")
            server.handle_request()
    return result["url"]


class Launcher(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Block Launcher")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.config_data = load_config()
        self.account = None
        self.busy = False
        self.maximum = 1
        self.build_ui()
        self.run_task(self.load_versions)

    def build_ui(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TCombobox", fieldbackground=PANEL, background=PANEL,
                        foreground=TEXT, arrowcolor=TEXT, padding=6)
        style.map("TCombobox", fieldbackground=[("readonly", PANEL)],
                  foreground=[("readonly", TEXT)])
        style.configure("TProgressbar", background=GREEN, troughcolor=PANEL)

        # Pasek z bloków trawy i ziemi
        banner = tk.Canvas(self, width=520, height=80, bg=BG, highlightthickness=0)
        banner.pack()
        rng = random.Random(7)
        for x in range(0, 520, 8):
            for y in range(0, 80, 8):
                grass = y < 24 + rng.choice((0, 0, 8))
                color = rng.choice(("#4c9a3f", "#5aad49", "#438a37") if grass
                                   else ("#79553a", "#6b4a32", "#866043"))
                banner.create_rectangle(x, y, x + 8, y + 8, fill=color, width=0)

        box = tk.Frame(self, bg=BG, padx=32, pady=20)
        box.pack(fill="x")

        def label(text, size=10, color=MUTED):
            widget = tk.Label(box, text=text, bg=BG, fg=color, anchor="w",
                              font=("Segoe UI", size), wraplength=450, justify="left")
            widget.pack(fill="x", pady=(8, 2))
            return widget

        label("Block Launcher", 22, TEXT)
        self.user_label = label("Nie zalogowano")
        self.login_btn = self.button(box, "Zaloguj przez Microsoft", self.login, PANEL)

        label("Wersja gry")
        self.version = ttk.Combobox(box, state="readonly")
        self.version.pack(fill="x")

        self.fabric = tk.BooleanVar(value=self.config_data.get("fabric", False))
        tk.Checkbutton(box, text="Użyj Fabric (mody)", variable=self.fabric, bg=BG,
                       fg=TEXT, selectcolor=PANEL, activebackground=BG,
                       activeforeground=TEXT).pack(anchor="w", pady=6)

        label("Pamięć RAM (GB)")
        self.ram = tk.Scale(box, from_=2, to=16, orient="horizontal", bg=BG, fg=TEXT,
                            troughcolor=PANEL, highlightthickness=0)
        self.ram.set(self.config_data.get("ram", 4))
        self.ram.pack(fill="x")

        self.play_btn = self.button(box, "Graj", self.play, GREEN, size=16)
        self.progress = ttk.Progressbar(box)
        self.progress.pack(fill="x", pady=(8, 0))
        self.status = label("Wczytywanie listy wersji…")

    def button(self, parent, text, command, color, size=11):
        btn = tk.Button(parent, text=text, command=command, bg=color, fg=TEXT,
                        activebackground=GREEN, activeforeground=TEXT, relief="flat",
                        font=("Segoe UI", size, "bold"), pady=6, cursor="hand2")
        btn.pack(fill="x", pady=6)
        return btn

    # Wątki: Tkinter wolno zmieniać tylko z wątku głównego (stąd self.after)
    def ui(self, func, *args):
        self.after(0, func, *args)

    def set_status(self, text):
        self.ui(lambda: self.status.config(text=text))

    def set_busy(self, busy):
        self.busy = busy
        for btn in (self.login_btn, self.play_btn):
            btn.config(state="disabled" if busy else "normal")

    def run_task(self, task, *args):
        if self.busy:
            return
        self.set_busy(True)

        def worker():
            try:
                task(*args)
            except mll.exceptions.AzureAppNotPermitted:
                self.fail("Aplikacja Azure nie ma jeszcze zgody na API Minecraft.")
            except mll.exceptions.AccountNotOwnMinecraft:
                self.fail("To konto nie ma kupionego Minecraft: Java Edition.")
            except Exception as error:
                self.fail(f"{type(error).__name__}: {error}")
            finally:
                self.ui(self.set_busy, False)

        threading.Thread(target=worker, daemon=True).start()

    def fail(self, message):
        self.set_status("Operacja nieudana.")
        self.ui(messagebox.showerror, "Błąd", message)

    def load_versions(self):
        versions = [v["id"] for v in mll.utils.get_version_list() if v["type"] == "release"]
        last = self.config_data.get("version")

        def fill():
            self.version["values"] = versions
            self.version.set(last if last in versions else versions[0])

        self.ui(fill)
        token = self.config_data.get("refresh_token")
        if token:
            try:
                self.set_account(mll.microsoft_account.complete_refresh(
                    CLIENT_ID, None, REDIRECT, token))
            except mll.exceptions.InvalidRefreshToken:
                self.set_status("Sesja wygasła. Zaloguj się ponownie.")
                return
        self.set_status("Gotowe.")

    def set_account(self, account):
        self.account = account
        self.config_data["refresh_token"] = account["refresh_token"]
        save_config(self.config_data)
        self.ui(lambda: self.user_label.config(text=f"Zalogowano jako {account['name']}"))

    def login(self):
        if CLIENT_ID.startswith("WPISZ"):
            messagebox.showinfo("Konfiguracja", "Najpierw wpisz CLIENT_ID (patrz README.md).")
            return
        self.run_task(self.do_login)

    def do_login(self):
        auth = mll.microsoft_account
        url, state, verifier = auth.get_secure_login_data(CLIENT_ID, REDIRECT)
        self.set_status("Dokończ logowanie w przeglądarce…")
        webbrowser.open(url)
        code = auth.parse_auth_code_url(wait_for_redirect(), state)
        self.set_account(auth.complete_login(CLIENT_ID, None, REDIRECT, code, verifier))
        self.set_status("Zalogowano.")

    def play(self):
        if not self.account:
            messagebox.showinfo("Logowanie", "Najpierw zaloguj się przez Microsoft.")
            return
        if self.version.get():
            self.run_task(self.launch, self.version.get(), self.fabric.get(), self.ram.get())

    def launch(self, version, use_fabric, ram):
        self.config_data.update(version=version, fabric=use_fabric, ram=ram)
        save_config(self.config_data)

        def set_max(value):
            self.maximum = value
            self.ui(lambda: self.progress.config(maximum=value))

        callback = {
            "setStatus": self.set_status,
            "setMax": set_max,
            "setProgress": lambda v: self.ui(lambda: self.progress.config(value=v)),
        }
        mll.install.install_minecraft_version(version, MC_DIR, callback=callback)
        launch_id = version

        if use_fabric:
            if not mll.fabric.is_minecraft_version_supported(version):
                raise ValueError(f"Fabric nie obsługuje wersji {version}.")
            loader = mll.fabric.get_latest_loader_version()
            runtime = mll.runtime.get_version_runtime_information(version, MC_DIR)
            java = mll.runtime.get_executable_path(runtime["name"], MC_DIR) if runtime else None
            mll.fabric.install_fabric(version, MC_DIR, loader, callback=callback, java=java)
            launch_id = f"fabric-loader-{loader}-{version}"

        options = {
            "username": self.account["name"],
            "uuid": self.account["id"],
            "token": self.account["access_token"],
            "jvmArguments": [f"-Xmx{ram}G", "-Xms1G"],
            "launcherName": "BlockLauncher",
        }
        command = mll.command.get_minecraft_command(launch_id, MC_DIR, options)
        self.set_status("Gra uruchomiona.")
        subprocess.run(command, cwd=MC_DIR, check=True)
        self.set_status("Gra zamknięta.")


if __name__ == "__main__":
    Launcher().mainloop()
