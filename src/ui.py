import os
import sys
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import List, Optional, Callable

import customtkinter as ctk

from src.config import config
from src.utils import AppStatistics, AppLogger, QueueItem, LogEntry

# ─── Asset resolver (works for both .py and compiled .exe) ──────────────────
def _asset_path(filename: str) -> str:
    """Return absolute path to a file in the assets/ folder.
    Works in development, PyInstaller, and cx_Freeze environments."""
    if getattr(sys, "frozen", False):
        if hasattr(sys, "_MEIPASS"):
            # PyInstaller bundles
            return os.path.join(sys._MEIPASS, "assets", filename)
        else:
            # cx_Freeze bundles
            return os.path.join(os.path.dirname(sys.executable), "assets", filename)
    else:
        # Development mode
        return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", filename)


# ─── Palette ────────────────────────────────────────
BG          = "#FAFAFA"
PANEL       = "#FFFFFF"
SURFACE     = "#F4F4F5"
BORDER      = "#E4E4E7"
ACCENT      = "#7C3AED"        # Obsidian purple
ACCENT_HOV  = "#6D28D9"
TEXT        = "#18181B"
TEXT_2      = "#52525B"
TEXT_3      = "#A1A1AA"
GREEN       = "#16A34A"
RED         = "#DC2626"
BLUE        = "#2563EB"
AMBER       = "#D97706"

STATUS_FG = {
    "CREATED": GREEN,
    "UPDATED": ACCENT,
    "LINKED":  BLUE,
    "INFO":    TEXT_3,
    "ERROR":   RED,
}

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

FONT        = "Segoe UI"
FONT_MONO   = "Consolas"


# ─── Helpers ────────────────────────────────────────
def label(parent, text, size=13, weight="normal", color=TEXT, **kw):
    return ctk.CTkLabel(parent, text=text, text_color=color,
                        font=ctk.CTkFont(family=FONT, size=size, weight=weight), **kw)

def divider(parent, padx=0, pady=0):
    ctk.CTkFrame(parent, fg_color=BORDER, height=1).pack(fill="x", padx=padx, pady=pady)


# ─── Sidebar nav button ──────────────────────────────
class NavButton(ctk.CTkButton):
    def __init__(self, master, text, **kw):
        super().__init__(
            master, text=text, anchor="w",
            height=36, corner_radius=6,
            font=ctk.CTkFont(family=FONT, size=13),
            fg_color="transparent", hover_color=SURFACE,
            text_color=TEXT_2, border_width=0, **kw
        )

    def set_active(self, active: bool):
        self.configure(
            fg_color=SURFACE if active else "transparent",
            text_color=TEXT if active else TEXT_2,
            font=ctk.CTkFont(family=FONT, size=13, weight="bold" if active else "normal")
        )


# ─── Queue card ─────────────────────────────────────
class QueueCard(ctk.CTkFrame):
    STATUS_DOT = {
        "Queued": TEXT_3, "Processing": ACCENT, "Completed": GREEN,
        "Failed": RED, "Awaiting user conflict decision...": AMBER
    }

    def __init__(self, master, item: QueueItem, **kw):
        super().__init__(master, fg_color=PANEL, corner_radius=8,
                         border_width=1, border_color=BORDER, **kw)
        self.item = item
        self._build()

    def _build(self):
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=(12, 6))

        # Type tag
        type_label = ctk.CTkLabel(
            row, text=self.item.type,
            font=ctk.CTkFont(family=FONT, size=10, weight="bold"),
            text_color=TEXT_3, width=40, anchor="w"
        )
        type_label.pack(side="left")

        # Name
        label(row, self.item.name, size=13, weight="bold", color=TEXT).pack(
            side="left", fill="x", expand=True, padx=(4, 8)
        )

        # Status
        self.status_lbl = label(row, self.item.status, size=11, color=TEXT_3)
        self.status_lbl.pack(side="right")

        # Progress bar
        self.bar = ctk.CTkProgressBar(
            self, height=3, corner_radius=2,
            fg_color=SURFACE, progress_color=ACCENT
        )
        self.bar.set(self.item.progress)
        self.bar.pack(fill="x", padx=14, pady=(0, 11))

    def refresh(self):
        self.status_lbl.configure(text=self.item.status)
        self.bar.set(self.item.progress)
        if "Completed" in self.item.status:
            self.status_lbl.configure(text_color=GREEN)
            self.bar.configure(progress_color=GREEN)
        elif "Failed" in self.item.status:
            self.status_lbl.configure(text_color=RED)
            self.bar.configure(progress_color=RED)
        elif "Awaiting" in self.item.status:
            self.status_lbl.configure(text_color=AMBER)
        elif "Processing" in self.item.status or "Extracting" in self.item.status:
            self.status_lbl.configure(text_color=ACCENT)
        else:
            self.status_lbl.configure(text_color=TEXT_3)


# ─── Stat chip ──────────────────────────────────────
class StatChip(ctk.CTkFrame):
    def __init__(self, master, label_text, color, **kw):
        super().__init__(master, fg_color=PANEL, corner_radius=8,
                         border_width=1, border_color=BORDER, **kw)
        self.val = ctk.CTkLabel(
            self, text="0",
            font=ctk.CTkFont(family=FONT, size=22, weight="bold"),
            text_color=color
        )
        self.val.pack(pady=(12, 2))
        ctk.CTkLabel(
            self, text=label_text,
            font=ctk.CTkFont(family=FONT, size=11),
            text_color=TEXT_3
        ).pack(pady=(0, 10))

    def set(self, n: int):
        self.val.configure(text=str(n))


# ─── Settings dialog ────────────────────────────────
class SettingsDialog(ctk.CTkToplevel):
    def __init__(self, master, on_save=None):
        super().__init__(master)
        self.on_save = on_save
        self._bvars: dict = {}
        self.title("Settings")
        self.geometry("560x600")
        self.resizable(False, False)
        self.configure(fg_color=BG)
        self.grab_set()
        self.protocol("WM_DELETE_WINDOW", self._save_and_close)
        self._build()

    def _build(self):
        # Simple plain title bar
        title_row = ctk.CTkFrame(self, fg_color=PANEL, corner_radius=0, height=52)
        title_row.pack(fill="x")
        title_row.pack_propagate(False)
        label(title_row, "Settings", size=15, weight="bold").pack(side="left", padx=20)

        divider(self)

        scroll = ctk.CTkScrollableFrame(self, fg_color=BG, scrollbar_button_color=BORDER)
        scroll.pack(fill="both", expand=True)

        # API Key
        self._group(scroll, "Gemini API Key")
        self.api_entry = ctk.CTkEntry(
            scroll, placeholder_text="Paste your API key here…",
            height=38, corner_radius=7,
            fg_color=PANEL, border_color=BORDER, text_color=TEXT,
            font=ctk.CTkFont(family=FONT_MONO, size=12), show="•"
        )
        self.api_entry.pack(fill="x", padx=20, pady=(0, 4))
        if config.get("gemini_api_key"):
            self.api_entry.insert(0, config.get("gemini_api_key"))
        ctk.CTkButton(
            scroll, text="Show / Hide", height=26, width=90, corner_radius=6,
            fg_color="transparent", hover_color=SURFACE,
            border_width=1, border_color=BORDER,
            font=ctk.CTkFont(family=FONT, size=11), text_color=TEXT_2,
            command=self._toggle_key
        ).pack(anchor="e", padx=20, pady=(0, 16))

        # Vault path
        self._group(scroll, "Obsidian Vault Path")
        row = ctk.CTkFrame(scroll, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=(0, 16))
        self.vault_entry = ctk.CTkEntry(
            row, placeholder_text="Select vault folder…",
            height=38, corner_radius=7,
            fg_color=PANEL, border_color=BORDER, text_color=TEXT,
            font=ctk.CTkFont(family=FONT, size=12)
        )
        self.vault_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        if config.get("vault_path"):
            self.vault_entry.insert(0, config.get("vault_path"))
        ctk.CTkButton(
            row, text="Browse", width=80, height=38, corner_radius=7,
            fg_color=ACCENT, hover_color=ACCENT_HOV, text_color="#FFFFFF",
            font=ctk.CTkFont(family=FONT, size=12),
            command=self._browse
        ).pack(side="right")

        # Toggles
        self._group(scroll, "Behaviour")
        tog_card = ctk.CTkFrame(scroll, fg_color=PANEL, corner_radius=8,
                                border_width=1, border_color=BORDER)
        tog_card.pack(fill="x", padx=20, pady=(0, 16))
        self._toggle_row(tog_card, "Auto-link related concepts", "auto_linking")
        divider(tog_card, padx=14)
        self._toggle_row(tog_card, "Auto-merge duplicate notes", "auto_merge_duplicates")

        # Template
        self._group(scroll, "Note Template")
        label(scroll, "Variables: {concept}  {definition}  {key_points}  {example}  {related}",
              size=11, color=TEXT_3).pack(anchor="w", padx=20, pady=(0, 6))
        self.tmpl = ctk.CTkTextbox(
            scroll, height=160, corner_radius=7,
            fg_color=PANEL, border_color=BORDER, border_width=1,
            text_color=TEXT, font=ctk.CTkFont(family=FONT_MONO, size=11)
        )
        self.tmpl.pack(fill="x", padx=20, pady=(0, 16))
        self.tmpl.insert("1.0", config.get("note_template"))

        # Save button + toast
        bot = ctk.CTkFrame(scroll, fg_color="transparent")
        bot.pack(fill="x", padx=20, pady=(0, 20))
        ctk.CTkButton(
            bot, text="Save", height=40, corner_radius=8,
            fg_color=ACCENT, hover_color=ACCENT_HOV, text_color="#FFFFFF",
            font=ctk.CTkFont(family=FONT, size=13, weight="bold"),
            command=self._save
        ).pack(fill="x")
        self._toast = label(bot, "Saved.", size=11, color=GREEN)

    def _group(self, parent, text):
        label(parent, text, size=12, weight="bold", color=TEXT).pack(
            anchor="w", padx=20, pady=(16, 6)
        )

    def _toggle_row(self, parent, text, key):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=10)
        label(row, text, size=13, color=TEXT).pack(side="left")
        bv = tk.BooleanVar(value=bool(config.get(key)))
        self._bvars[key] = bv
        ctk.CTkSwitch(row, text="", width=44,
                      fg_color=BORDER, progress_color=ACCENT,
                      variable=bv, onvalue=True, offvalue=False).pack(side="right")

    def _toggle_key(self):
        self._show = not getattr(self, "_show", False)
        self.api_entry.configure(show="" if self._show else "•")

    def _browse(self):
        p = filedialog.askdirectory(title="Select Obsidian Vault")
        if p:
            self.vault_entry.delete(0, "end")
            self.vault_entry.insert(0, p)

    def _save(self) -> bool:
        key = self.api_entry.get().strip()
        vault = self.vault_entry.get().strip()
        if not key:
            messagebox.showerror("Missing API Key", "Enter your Gemini API key.", parent=self)
            return False
        if not vault:
            messagebox.showerror("Missing Vault", "Select your Obsidian vault folder.", parent=self)
            return False
        config.set("gemini_api_key", key)
        config.set("vault_path", vault)
        config.set("note_template", self.tmpl.get("1.0", "end"))
        for k, bv in self._bvars.items():
            config.set(k, bool(bv.get()))
        if self.on_save:
            self.on_save()
        self._toast.pack(pady=(8, 0))
        self.after(1600, self._close)
        return True

    def _close(self):
        try:
            if self.winfo_exists():
                self.destroy()
        except Exception:
            pass

    def _save_and_close(self):
        if self.api_entry.get().strip() and self.vault_entry.get().strip():
            self._save()
        else:
            self.destroy()


# ─── Conflict dialog ────────────────────────────────
class ConflictDialog(ctk.CTkToplevel):
    def __init__(self, master, new_concept, candidates, result_holder):
        super().__init__(master)
        self.result_holder = result_holder
        self.new_concept = new_concept
        self.candidates = candidates
        self.title("Possible Duplicate")
        self.geometry("460x360")
        self.resizable(False, False)
        self.configure(fg_color=BG)
        self.grab_set()
        self._build()

    def _build(self):
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=24, pady=20)

        label(body, "Possible Duplicate", size=15, weight="bold").pack(anchor="w")
        label(body, f'"{self.new_concept}" may already exist in your vault.',
              size=12, color=TEXT_2).pack(anchor="w", pady=(4, 16))

        label(body, "Merge into:", size=12, color=TEXT_2).pack(anchor="w", pady=(0, 6))

        card = ctk.CTkFrame(body, fg_color=PANEL, corner_radius=8,
                            border_width=1, border_color=BORDER)
        card.pack(fill="x", pady=(0, 16))
        self.sel = tk.StringVar(value=self.candidates[0] if self.candidates else "")
        for c in self.candidates:
            ctk.CTkRadioButton(
                card, text=c, variable=self.sel, value=c,
                font=ctk.CTkFont(family=FONT, size=12), text_color=TEXT,
                fg_color=ACCENT, hover_color=ACCENT_HOV
            ).pack(anchor="w", padx=16, pady=8)

        btns = ctk.CTkFrame(body, fg_color="transparent")
        btns.pack(fill="x")

        for txt, cmd, fg, hov, tc in [
            ("Merge",         self._merge,    ACCENT,  ACCENT_HOV, "#FFFFFF"),
            ("Keep Separate", self._separate, PANEL,   SURFACE,    TEXT),
            ("Skip",          self._skip,     PANEL,   SURFACE,    TEXT_3),
        ]:
            ctk.CTkButton(
                btns, text=txt, height=38, corner_radius=7, width=120,
                fg_color=fg, hover_color=hov, text_color=tc,
                border_width=0 if fg == ACCENT else 1, border_color=BORDER,
                font=ctk.CTkFont(family=FONT, size=13),
                command=cmd
            ).pack(side="left", padx=(0, 8))

    def _merge(self):
        self.result_holder.append(f"merge:{self.sel.get()}"); self.destroy()
    def _separate(self):
        self.result_holder.append("separate"); self.destroy()
    def _skip(self):
        self.result_holder.append("skip"); self.destroy()


# ─── Small input dialogs ─────────────────────────────
class _SimpleInputDialog(ctk.CTkToplevel):
    def __init__(self, master, title, label_text, placeholder, btn_text, btn_color, btn_hov, on_submit):
        super().__init__(master)
        self.on_submit = on_submit
        self.title(title)
        self.geometry("480x170")
        self.resizable(False, False)
        self.configure(fg_color=BG)
        self.grab_set()
        self._build(label_text, placeholder, btn_text, btn_color, btn_hov)

    def _build(self, lbl, placeholder, btn_text, fg, hov):
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=24, pady=20)
        label(body, lbl, size=12, color=TEXT_2).pack(anchor="w", pady=(0, 6))
        self.entry = ctk.CTkEntry(
            body, placeholder_text=placeholder,
            height=38, corner_radius=7,
            fg_color=PANEL, border_color=BORDER, text_color=TEXT,
            font=ctk.CTkFont(family=FONT, size=12)
        )
        self.entry.pack(fill="x", pady=(0, 12))
        self.entry.bind("<Return>", lambda e: self._submit())
        ctk.CTkButton(
            body, text=btn_text, height=38, corner_radius=7,
            fg_color=fg, hover_color=hov, text_color="#FFFFFF",
            font=ctk.CTkFont(family=FONT, size=13, weight="bold"),
            command=self._submit
        ).pack(fill="x")

    def _submit(self):
        val = self.entry.get().strip()
        if not val:
            messagebox.showerror("Error", "Please enter a value.", parent=self); return
        self.on_submit(val)
        self.destroy()


class WebDialog(_SimpleInputDialog):
    def __init__(self, master, on_submit):
        super().__init__(master, "Web Article", "Article URL",
                         "https://…", "Add to Queue", BLUE, "#1D4ED8", on_submit)


class PasteTextDialog(ctk.CTkToplevel):
    def __init__(self, master, on_submit):
        super().__init__(master)
        self.on_submit = on_submit
        self.title("Paste Text")
        self.geometry("660x480")
        self.resizable(True, True)
        self.configure(fg_color=BG)
        self.grab_set()
        self._build()

    def _build(self):
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=20, pady=16)
        label(body, "Paste text, notes, or Markdown below", size=13, color=TEXT_2).pack(
            anchor="w", pady=(0, 8)
        )
        self.tb = ctk.CTkTextbox(
            body, corner_radius=8,
            fg_color=PANEL, border_color=BORDER, border_width=1,
            text_color=TEXT, font=ctk.CTkFont(family=FONT, size=12)
        )
        self.tb.pack(fill="both", expand=True, pady=(0, 12))
        ctk.CTkButton(
            body, text="Extract Concepts", height=40, corner_radius=8,
            fg_color=ACCENT, hover_color=ACCENT_HOV, text_color="#FFFFFF",
            font=ctk.CTkFont(family=FONT, size=13, weight="bold"),
            command=self._submit
        ).pack(fill="x")

    def _submit(self):
        text = self.tb.get("1.0", "end").strip()
        if not text:
            messagebox.showerror("Error", "Please paste some text.", parent=self); return
        self.on_submit(text)
        self.destroy()


# ─── Main window ────────────────────────────────────
class KnowledgeCuratorApp(ctk.CTk):
    def __init__(self, task_queue: queue.Queue, stats: AppStatistics, logger: AppLogger):
        super().__init__()
        self.task_queue = task_queue
        self.stats = stats
        self.logger = logger
        self.queue_cards: dict[str, QueueCard] = {}

        self.title("Curio")
        self.geometry("1240x780")
        self.minsize(1000, 640)
        self.configure(fg_color=BG)

        # Set window icon (works on both .py and bundled .exe)
        _ico = _asset_path("curio.ico")
        if os.path.exists(_ico):
            try:
                self.iconbitmap(_ico)
            except Exception:
                pass

        self.logger.register_callback(self._on_log)
        self._build()
        self._tick()


    def _build(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._sidebar()
        self._center()
        self._right()
        self._statusbar()

    # ── Sidebar ─────────────────────────────────────
    def _sidebar(self):
        sb = ctk.CTkFrame(self, width=200, fg_color=PANEL, corner_radius=0,
                          border_width=0)
        sb.grid(row=0, column=0, sticky="nsew", rowspan=2)
        sb.grid_propagate(False)

        # App name
        name_row = ctk.CTkFrame(sb, fg_color="transparent", height=56)
        name_row.pack(fill="x")
        name_row.pack_propagate(False)
        label(name_row, "Curio", size=16, weight="bold", color=ACCENT).pack(
            side="left", padx=20, pady=16
        )

        divider(sb)

        # Nav
        sp = ctk.CTkFrame(sb, fg_color="transparent")
        sp.pack(fill="x", padx=12, pady=(12, 0))

        label(sp, "Import", size=10, weight="bold", color=TEXT_3).pack(
            anchor="w", padx=8, pady=(4, 2)
        )

        self._nav_btns = {}
        items = [
            ("pdf",     "PDF",          self._import_pdf),
            ("folder",  "Folder",       self._import_folder),
            ("web",     "Web Article",  self._add_web),
            ("text",    "Paste Text",   self._paste_text),
        ]
        for key, name, cmd in items:
            btn = NavButton(sp, text=name, command=cmd)
            btn.pack(fill="x", pady=1)
            self._nav_btns[key] = btn

        divider(sb, padx=12, pady=12)

        ctk.CTkButton(
            sb, text="Settings", height=36, corner_radius=6,
            fg_color="transparent", hover_color=SURFACE,
            font=ctk.CTkFont(family=FONT, size=13), text_color=TEXT_2,
            anchor="w", border_width=0,
            command=self._settings
        ).pack(fill="x", padx=12)

        # Vault path at bottom
        self.vault_lbl = label(sb, self._vault_name(), size=11, color=TEXT_3)
        self.vault_lbl.pack(side="bottom", padx=16, pady=14, anchor="w")

    def _vault_name(self):
        p = config.get("vault_path") or ""
        name = os.path.basename(p) if p else "No vault set"
        return f"Vault: {name}"

    # ── Center ──────────────────────────────────────
    def _center(self):
        self._center_frame = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        self._center_frame.grid(row=0, column=1, sticky="nsew")
        self._center_frame.grid_rowconfigure(2, weight=1)
        self._center_frame.grid_columnconfigure(0, weight=1)

        # Header
        hdr = ctk.CTkFrame(self._center_frame, fg_color=PANEL, corner_radius=0, height=52)
        hdr.grid(row=0, column=0, sticky="ew")
        hdr.grid_propagate(False)
        label(hdr, "Queue", size=14, weight="bold").pack(side="left", padx=20, pady=0)
        self._count_lbl = label(hdr, "0 items", size=12, color=TEXT_3)
        self._count_lbl.pack(side="right", padx=20)

        # Separator — gridded, no pack/grid mix
        ctk.CTkFrame(self._center_frame, fg_color=BORDER, height=1).grid(
            row=1, column=0, sticky="ew"
        )

        # Scrollable list
        self._scroll = ctk.CTkScrollableFrame(
            self._center_frame, fg_color=BG,
            scrollbar_button_color=BORDER, corner_radius=0
        )
        self._scroll.grid(row=2, column=0, sticky="nsew", padx=14, pady=14)

        self._empty = label(
            self._scroll,
            "Nothing here yet.\nImport a file, YouTube video, or paste some text.",
            size=13, color=TEXT_3
        )
        self._empty.configure(justify="center")
        self._empty.pack(expand=True, pady=80)

    # ── Right (log) ──────────────────────────────────
    def _right(self):
        right = ctk.CTkFrame(self, width=320, fg_color=PANEL, corner_radius=0)
        right.grid(row=0, column=2, sticky="nsew", rowspan=2)
        right.grid_propagate(False)
        right.grid_rowconfigure(2, weight=1)
        right.grid_columnconfigure(0, weight=1)

        hdr = ctk.CTkFrame(right, fg_color=PANEL, corner_radius=0, height=52)
        hdr.grid(row=0, column=0, sticky="ew")
        hdr.grid_propagate(False)
        label(hdr, "Log", size=14, weight="bold").pack(side="left", padx=20)
        ctk.CTkButton(
            hdr, text="Clear", width=50, height=26, corner_radius=6,
            fg_color=SURFACE, hover_color=SURFACE,
            border_width=1, border_color=BORDER,
            font=ctk.CTkFont(family=FONT, size=11), text_color=TEXT_3,
            command=self._clear_log
        ).pack(side="right", padx=16)

        # Separator on its own row
        ctk.CTkFrame(right, fg_color=BORDER, height=1).grid(row=1, column=0, sticky="ew")

        self._log = ctk.CTkTextbox(
            right, corner_radius=0, fg_color=PANEL, border_width=0,
            text_color=TEXT, font=ctk.CTkFont(family=FONT_MONO, size=11),
            wrap="word", state="disabled"
        )
        self._log.grid(row=2, column=0, sticky="nsew")

        for tag, color in STATUS_FG.items():
            self._log._textbox.tag_configure(tag, foreground=color)

    # ── Status bar ───────────────────────────────────
    def _statusbar(self):
        bar = ctk.CTkFrame(self, fg_color=PANEL, height=90, corner_radius=0)
        bar.grid(row=1, column=1, sticky="ew")
        bar.grid_propagate(False)
        ctk.CTkFrame(bar, fg_color=BORDER, height=1).pack(fill="x")

        row = ctk.CTkFrame(bar, fg_color="transparent")
        row.pack(fill="both", expand=True, padx=14, pady=8)
        row.grid_columnconfigure((0, 1, 2, 3), weight=1)

        self._chips: dict[str, StatChip] = {}
        defs = [
            ("Extracted",   ACCENT, "extracted"),
            ("Created",     GREEN,  "created"),
            ("Updated",     BLUE,   "updated"),
            ("Links",       AMBER,  "links"),
        ]
        for col, (lbl, color, key) in enumerate(defs):
            chip = StatChip(row, lbl, color)
            chip.grid(row=0, column=col, sticky="nsew", padx=4)
            self._chips[key] = chip

    # ── Actions ──────────────────────────────────────
    def _import_pdf(self):
        if not self._check_config(): return
        files = filedialog.askopenfilenames(title="Select PDF files",
                                            filetypes=[("PDF", "*.pdf")])
        for p in files:
            self._enqueue(QueueItem("PDF", p, os.path.basename(p)))

    def _import_folder(self):
        if not self._check_config(): return
        folder = filedialog.askdirectory(title="Select a folder")
        if not folder: return
        for fname in os.listdir(folder):
            ext = os.path.splitext(fname)[1].lower()
            if ext not in {".pdf", ".docx", ".md", ".txt"}: continue
            full = os.path.join(folder, fname)
            t = {".pdf": "PDF", ".docx": "DOCX"}.get(ext, "TEXT")
            if t == "TEXT":
                content = open(full, encoding="utf-8", errors="ignore").read()
                self._enqueue(QueueItem("TEXT", content, fname))
            else:
                self._enqueue(QueueItem(t, full, fname))

    def _add_web(self):
        if not self._check_config(): return
        WebDialog(self, on_submit=lambda url: self._enqueue(QueueItem("WEB", url, url[:50])))

    def _paste_text(self):
        if not self._check_config(): return
        PasteTextDialog(self, on_submit=lambda txt: self._enqueue(
            QueueItem("TEXT", txt, f"Pasted text · {len(txt):,} chars")
        ))

    def _settings(self):
        SettingsDialog(self, on_save=self._on_settings_saved)

    def _on_settings_saved(self):
        self.vault_lbl.configure(text=self._vault_name())
        self.logger.log("INFO", "Settings saved.")

    # ── Queue ────────────────────────────────────────
    def _enqueue(self, item: QueueItem):
        self._empty.pack_forget()
        card = QueueCard(self._scroll, item)
        card.pack(fill="x", pady=4)
        self.queue_cards[item.id] = card
        self.task_queue.put(item)
        n = len(self.queue_cards)
        self._count_lbl.configure(text=f"{n} item{'s' if n != 1 else ''}")
        self.logger.log("INFO", f"Queued: {item.name}")

    # ── Log ──────────────────────────────────────────
    def _on_log(self, entry: LogEntry):
        self.after(0, lambda: self._write_log(entry))

    def _write_log(self, entry: LogEntry):
        self._log.configure(state="normal")
        self._log._textbox.insert("end", f"{entry.timestamp}  ", ())
        self._log._textbox.insert("end", f"[{entry.level}]", (entry.level,))
        self._log._textbox.insert("end", f"  {entry.message}\n")
        self._log._textbox.see("end")
        self._log.configure(state="disabled")

    def _clear_log(self):
        self._log.configure(state="normal")
        self._log.delete("1.0", "end")
        self._log.configure(state="disabled")

    # ── Refresh ──────────────────────────────────────
    def _tick(self):
        s = self.stats.get_stats()
        self._chips["extracted"].set(s["extracted_concepts"])
        self._chips["created"].set(s["created_notes"])
        self._chips["updated"].set(s["updated_notes"])
        self._chips["links"].set(s["links_generated"])
        for card in self.queue_cards.values():
            card.refresh()
        self.after(600, self._tick)

    # ── Utility ──────────────────────────────────────
    def _check_config(self) -> bool:
        if not config.get("gemini_api_key") or not config.get("vault_path"):
            messagebox.showinfo("Setup needed",
                                "Open Settings and add your API key and vault path first.",
                                parent=self)
            self._settings()
            return False
        return True

    def show_conflict_dialog(self, new_concept: str, candidates: List[str]) -> str:
        result = []
        evt = threading.Event()

        def _show():
            dlg = ConflictDialog(self, new_concept, candidates, result)
            def _watch():
                if dlg.winfo_exists():
                    self.after(200, _watch)
                else:
                    evt.set()
            self.after(200, _watch)

        self.after(0, _show)
        evt.wait(timeout=300)
        return result[0] if result else "skip"
