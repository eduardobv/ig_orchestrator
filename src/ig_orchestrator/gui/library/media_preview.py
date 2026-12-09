"""Catalog > right click > Preview > last post / last reel (feat-uc2-30).

Read-only: shows the last downloaded file of an account (photo, or a video frame with a Play button)
with its name, size, path and date, to find it again on Instagram. ``<`` / ``>`` (and the Left / Right
keys) walk through the other files in file-name order. Disk and decoding run in worker threads,
never in the Tk thread.
"""

from __future__ import annotations

import os
import queue
import subprocess
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from ig_orchestrator.gui.i18n import t
from ig_orchestrator.gui.library.catalog_advanced import human_size
from ig_orchestrator.gui.shared.helpers import bind_escape_close
from ig_orchestrator.gui.text_edit import bind_edit_context_menu
from ig_orchestrator.library.fsops import FsOpsError
from ig_orchestrator.library.last_media import (
    KIND_POST,
    KIND_REEL,
    LastMedia,
    list_media,
    media_folder,
)

MAX_W, MAX_H = 560, 520


def load_still(path: str, is_video: bool):
    """Return (PIL image fitted to the box, fps) or raise RuntimeError with a readable reason."""

    try:
        from PIL import Image
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise RuntimeError(t("preview.no_pillow")) from exc
    if not is_video:
        image = Image.open(path)
        image.load()
        return _fit(image.convert("RGB")), 0.0
    cv2 = _import_cv2()
    capture = cv2.VideoCapture(path)
    try:
        ok, frame = capture.read()
        fps = float(capture.get(cv2.CAP_PROP_FPS) or 0.0)
    finally:
        capture.release()
    if not ok:
        raise RuntimeError(t("preview.video_unreadable"))
    return _fit(Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))), fps


def _import_cv2():
    try:
        import cv2
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise RuntimeError(t("preview.no_opencv")) from exc
    return cv2


def _fit(image):
    from PIL import Image

    image.thumbnail((MAX_W, MAX_H), Image.LANCZOS)
    return image


class MediaPreviewMixin:
    def _catalog_preview(self, kind: str) -> None:
        ids = self._selected_catalog_account_ids()
        if not ids:
            return
        row = self.connection.execute(
            "SELECT username, rel_path FROM catalog_accounts WHERE id = ?", (ids[0],)
        ).fetchone()
        if not row or not row[1]:
            messagebox.showinfo(t("plan.title"), t("card.no_path"), parent=self.root)
            return
        username = str(row[0])
        try:
            account_dir = self._fsops_service().abs(str(row[1]))
        except FsOpsError:
            messagebox.showinfo(t("plan.title"), t("fsops.offline"), parent=self.root)
            return
        window = tk.Toplevel(self.root)
        window.transient(self.root)
        window.geometry("700x880")
        frame = ttk.Frame(window, padding=12)
        frame.pack(fill=tk.BOTH, expand=True)
        frame.columnconfigure(1, weight=1)
        # items = media in navigation order (oldest first); gen discards loads of files already left
        state = {"closed": False, "playing": False, "stop": threading.Event(), "items": [], "index": -1, "gen": 0, "kind": kind}

        def set_title() -> None:
            window.title(t("preview.title_post" if state["kind"] == KIND_POST else "preview.title_reel", username=username))

        set_title()

        carousel = ttk.Frame(frame)
        carousel.grid(row=0, column=0, columnspan=3, sticky="nsew", pady=(0, 4))
        carousel.columnconfigure(1, weight=1)
        carousel.rowconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)
        prev_button = ttk.Button(carousel, text="<", width=3, state="disabled", command=lambda: step(-1))
        prev_button.grid(row=0, column=0, sticky="ns", padx=(0, 6))
        image_label = ttk.Label(carousel, text=t("preview.loading"), anchor="center")
        image_label.grid(row=0, column=1, sticky="nsew")
        next_button = ttk.Button(carousel, text=">", width=3, state="disabled", command=lambda: step(1))
        next_button.grid(row=0, column=2, sticky="ns", padx=(6, 0))
        counter = tk.StringVar(value="")
        ttk.Label(frame, textvariable=counter, anchor="center").grid(row=1, column=0, columnspan=3, sticky="ew")
        vars_ = {name: tk.StringVar(value="-") for name in ("date", "name", "size", "path", "note")}

        def copy(value: str) -> None:
            window.clipboard_clear()
            window.clipboard_append(value)
            self._set_status(t("card.copied", value=value[:60]))

        def field(row_idx: int, label: str, var: tk.StringVar, *, big: bool = False) -> None:
            ttk.Label(frame, text=label).grid(row=row_idx, column=0, sticky="w", pady=2)
            entry = ttk.Entry(
                frame, textvariable=var, state="readonly", font=("Segoe UI", 12, "bold") if big else None
            )
            entry.grid(row=row_idx, column=1, sticky="ew", pady=2)
            bind_edit_context_menu(entry)
            ttk.Button(frame, text=t("card.copy"), width=8, command=lambda: copy(var.get())).grid(
                row=row_idx, column=2, padx=(6, 0), pady=2
            )

        field(2, t("preview.date"), vars_["date"], big=True)
        field(3, t("preview.name"), vars_["name"])
        field(4, t("preview.size"), vars_["size"])
        field(5, t("preview.path"), vars_["path"])
        ttk.Label(frame, textvariable=vars_["note"], foreground="#666666", wraplength=640).grid(
            row=6, column=0, columnspan=3, sticky="w", pady=(4, 0)
        )
        buttons = ttk.Frame(frame)
        buttons.grid(row=7, column=0, columnspan=3, sticky="ew", pady=(10, 0))
        play_button = ttk.Button(buttons, text=t("preview.play"), state="disabled")
        play_button.pack(side=tk.LEFT)
        external_button = ttk.Button(buttons, text=t("preview.open_player"), state="disabled")
        external_button.pack(side=tk.LEFT, padx=(6, 0))
        folder_button = ttk.Button(buttons, text=t("preview.open_folder"), state="disabled")
        folder_button.pack(side=tk.LEFT, padx=(6, 0))
        switch_button = ttk.Button(buttons, text="", command=lambda: switch_kind())
        switch_button.pack(side=tk.LEFT, padx=(18, 0))

        def close() -> None:
            state["closed"] = True
            state["stop"].set()
            window.destroy()

        ttk.Button(buttons, text=t("preview.close"), command=close).pack(side=tk.RIGHT)
        window.protocol("WM_DELETE_WINDOW", close)
        bind_escape_close(window, on_close=close)

        def stop_playback() -> None:
            state["stop"].set()
            state["playing"] = False
            play_button.configure(text=t("preview.play"))

        def show_photo(photo_image) -> None:
            image_label.configure(image=photo_image, text="")
            image_label.image = photo_image  # keep a reference

        def step(delta: int) -> None:
            target = state["index"] + delta
            if 0 <= target < len(state["items"]):
                show(target)

        def on_key(delta: int) -> str:
            step(delta)
            return "break"

        window.bind("<Left>", lambda _e: on_key(-1))
        window.bind("<Right>", lambda _e: on_key(1))

        def show(index: int) -> None:
            """Show item ``index``: its data right away, the picture from a worker thread."""

            stop_playback()
            state["index"] = index
            state["gen"] += 1
            gen = state["gen"]
            media = state["items"][index]
            total = len(state["items"])
            counter.set(f"{index + 1} / {total}")
            prev_button.configure(state="normal" if index > 0 else "disabled")
            next_button.configure(state="normal" if index < total - 1 else "disabled")
            vars_["date"].set(media.taken_at.strftime("%Y-%m-%d"))
            vars_["name"].set(media.path.name)
            vars_["size"].set(f"{human_size(media.size)} ({media.size:,} B)")
            vars_["path"].set(str(media.path))
            vars_["note"].set("" if media.from_name else t("preview.by_mtime"))
            folder_button.configure(state="normal", command=lambda: reveal(media))
            external_button.configure(state="normal", command=lambda: os.startfile(str(media.path)))  # noqa: S606
            play_button.configure(state="disabled")
            image_label.configure(image="", text=t("preview.loading"))
            image_label.image = None

            def worker() -> None:
                still = None
                fps = 0.0
                error = ""
                try:
                    still, fps = load_still(str(media.path), media.is_video)
                except Exception as exc:  # noqa: BLE001 - shown in the modal
                    error = str(exc)
                if not state["closed"]:
                    try:
                        self.root.after(0, lambda: apply_still(gen, media, still, fps, error))
                    except (tk.TclError, RuntimeError):
                        pass

            threading.Thread(target=worker, daemon=True).start()

        def apply_still(gen: int, media: LastMedia, still, fps: float, error: str) -> None:
            if state["closed"] or gen != state["gen"]:
                return  # the user already moved to another file
            if still is None:
                image_label.configure(text=error or t("preview.video_unreadable"))
                return
            from PIL import ImageTk

            show_photo(ImageTk.PhotoImage(still))
            if media.is_video and fps > 0:
                play_button.configure(state="normal", command=lambda: toggle_play(media, fps))

        def reveal(media: LastMedia) -> None:
            if media.path.exists():
                subprocess.Popen(["explorer", "/select,", str(media.path)])  # noqa: S603,S607
            else:
                messagebox.showinfo(t("plan.title"), t("fsops.offline"), parent=window)

        def toggle_play(media: LastMedia, fps: float) -> None:
            if state["playing"]:
                stop_playback()
                return
            state["stop"] = stop = threading.Event()
            state["playing"] = True
            play_button.configure(text=t("preview.stop"))
            frames: queue.Queue = queue.Queue(maxsize=4)
            threading.Thread(target=decode, args=(str(media.path), stop, frames), daemon=True).start()
            pump(frames, stop, max(15, int(1000 / fps)))

        def decode(path: str, stop: threading.Event, frames: queue.Queue) -> None:
            try:
                cv2 = _import_cv2()
                from PIL import Image

                capture = cv2.VideoCapture(path)
                try:
                    while not stop.is_set():
                        ok, bgr = capture.read()
                        if not ok:
                            break
                        item = _fit(Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)))
                        while not stop.is_set():
                            try:
                                frames.put(item, timeout=0.1)
                                break
                            except queue.Full:
                                continue
                finally:
                    capture.release()
            except Exception:  # noqa: BLE001 - playback is best-effort
                pass
            finally:
                while not stop.is_set():
                    try:
                        frames.put(None, timeout=0.1)  # end marker
                        break
                    except queue.Full:
                        continue

        def pump(frames: queue.Queue, stop: threading.Event, delay: int) -> None:
            if state["closed"] or stop.is_set():
                return
            from PIL import ImageTk

            try:
                item = frames.get_nowait()
            except queue.Empty:
                window.after(10, lambda: pump(frames, stop, delay))
                return
            if item is None:
                state["playing"] = False
                play_button.configure(text=t("preview.play"))
                return
            show_photo(ImageTk.PhotoImage(item))
            window.after(delay, lambda: pump(frames, stop, delay))

        def switch_label() -> None:
            switch_button.configure(text=t("preview.switch_to_reel" if state["kind"] == KIND_POST else "preview.switch_to_post"))

        def switch_kind() -> None:
            """Swap post <-> reel inside the same window and open on the last file of the other kind."""

            stop_playback()
            state["kind"] = KIND_REEL if state["kind"] == KIND_POST else KIND_POST
            state["items"] = []
            state["index"] = -1
            state["gen"] += 1
            set_title()
            switch_label()
            counter.set("")
            for var in vars_.values():
                var.set("-")
            prev_button.configure(state="disabled")
            next_button.configure(state="disabled")
            play_button.configure(state="disabled")
            external_button.configure(state="disabled")
            folder_button.configure(state="disabled")
            image_label.configure(image="", text=t("preview.loading"))
            image_label.image = None
            start_listing()

        def listing_worker(listed_kind: str) -> None:
            try:
                items = list_media(account_dir, listed_kind)
            except Exception:  # noqa: BLE001 - treated as "nothing found"
                items = []
            if not state["closed"]:
                try:
                    self.root.after(0, lambda: loaded(items, listed_kind))
                except (tk.TclError, RuntimeError):
                    pass

        def loaded(items: list[LastMedia], listed_kind: str) -> None:
            if state["closed"] or listed_kind != state["kind"]:
                return  # the user already switched to the other kind
            if not items:
                image_label.configure(text=t("preview.none", folder=media_folder(account_dir, listed_kind)))
                return
            state["items"] = items
            show(len(items) - 1)  # open on the last one
            window.focus_set()

        def start_listing() -> None:
            threading.Thread(target=listing_worker, args=(state["kind"],), daemon=True).start()

        switch_label()
        start_listing()


__all__ = ["MediaPreviewMixin", "KIND_POST", "KIND_REEL"]
