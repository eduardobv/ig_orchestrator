"""Mixin: right-click «Completar por bot…» on an account with failed URLs (feat-gui-37).

Reopens the chosen failed URLs and runs the normal bot flow for that one account
(``run_continue --accounts``), optionally stopping after N failed URLs in a row. The result of each
URL (OK / media not found / other) shows in the bottom status bar; «Parar ejecución cuenta» stops it.
Works on any instance (MAIN or WORKER); publishing the result is a separate step (block C).
"""

from __future__ import annotations

import threading
import tkinter as tk
from tkinter import messagebox, ttk

from ig_orchestrator.gui.batches.bot_complete import (
    finish_bot_completion,
    list_failed_candidates,
    reset_failed_urls,
)
from ig_orchestrator.gui.i18n import t
from ig_orchestrator.gui.shared.helpers import bind_escape_close, center_modal_on_parent

def _promote_batch_after_completion(app, batch_id) -> None:
    """If every account is COMPLETED, the batch becomes «Por renombrar» and Rename is enabled."""

    from ig_orchestrator.gui.batches.resume import (
        is_batch_ready_for_rename,
        promote_batch_if_ready,
    )

    try:
        bid = int(batch_id if batch_id is not None else app.active_batch_id)
        promoted = promote_batch_if_ready(app.connection, bid)
        if bid == getattr(app, "active_batch_id", None):
            app.batch_ready_for_rename = is_batch_ready_for_rename(app.connection, bid)
            app.rename_button.configure(
                state="normal" if app.batch_ready_for_rename else "disabled"
            )
        if promoted:
            app._write_console(f"Lote {bid}: todas las cuentas completadas -> POR RENOMBRAR.\n")
    except Exception:  # noqa: BLE001 - never break the completion flow
        pass


DEFAULT_STOP_AFTER = 3
_STORY_LIKE = {"STORY", "HIGHLIGHTS"}


def failure_label(detail: str | None) -> str:
    """Short text for a failed attempt (``media not found`` or the error code)."""

    if not detail:
        return "error"
    if detail.startswith("MEDIA_NOT_FOUND"):
        return "media not found"
    return detail.lower().replace("_", " ")


class BotCompleteMixin:
    _bot_complete_ctx: dict | None = None
    _bot_complete_summary: str = ""

    # ----------------------------------------------------------------- modal
    def _complete_selected_by_bot(self) -> None:
        if not self._account_action_states().bot_complete:
            return
        thread = getattr(self, "_complete_http_thread", None)
        if isinstance(thread, threading.Thread) and thread.is_alive():
            messagebox.showinfo(t("botc.title"), t("complete_http.running"))
            return
        runtime = self._selected_runtime_progress()
        if runtime is None or self.selected_index is None or self.active_batch_id is None:
            return
        username = self.accounts[self.selected_index].username
        candidates = list_failed_candidates(self.connection, runtime.account_id)
        if not candidates:
            messagebox.showinfo(t("botc.title"), t("botc.none", user=username))
            return
        job_ids = [c.job_id for c in candidates]
        stories = sum(1 for c in candidates if c.publication_type in _STORY_LIKE)

        dialog = tk.Toplevel(self.root)
        dialog.title(f"{t('botc.title')} · @{username}")
        dialog.transient(self.root)
        dialog.resizable(False, False)
        dialog.grab_set()
        body = ttk.Frame(dialog, padding=14)
        body.grid(row=0, column=0)
        ttk.Label(
            body,
            text=t("botc.available", n=len(job_ids), user=username, stories=stories),
            wraplength=380,
            justify="left",
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))
        all_var = tk.BooleanVar(value=True)
        count_var = tk.StringVar(value=str(len(job_ids)))
        stop_var = tk.StringVar(value=str(DEFAULT_STOP_AFTER))
        count_entry = ttk.Spinbox(body, from_=1, to=len(job_ids), textvariable=count_var, width=8)

        def sync_count_state() -> None:
            count_entry.configure(state="disabled" if all_var.get() else "normal")

        ttk.Checkbutton(
            body, text=t("complete_http.all"), variable=all_var, command=sync_count_state
        ).grid(row=1, column=0, columnspan=2, sticky="w")
        ttk.Label(body, text=t("complete_http.first_n")).grid(row=2, column=0, sticky="w", pady=(6, 0))
        count_entry.grid(row=2, column=1, sticky="w", padx=(8, 0), pady=(6, 0))
        ttk.Label(body, text=t("botc.stop_after")).grid(row=3, column=0, sticky="w", pady=(6, 0))
        ttk.Spinbox(body, from_=0, to=999, textvariable=stop_var, width=8).grid(
            row=3, column=1, sticky="w", padx=(8, 0), pady=(6, 0)
        )
        ttk.Label(
            body, text=t("botc.note"), foreground="#57606a", wraplength=380, justify="left"
        ).grid(row=4, column=0, columnspan=2, sticky="w", pady=(10, 0))
        sync_count_state()

        def start() -> None:
            try:
                count = len(job_ids) if all_var.get() else int(count_var.get())
                stop_after = int(stop_var.get())
            except ValueError:
                messagebox.showerror(t("botc.title"), t("botc.invalid"), parent=dialog)
                return
            if count < 1 or stop_after < 0:
                messagebox.showerror(t("botc.title"), t("botc.invalid"), parent=dialog)
                return
            dialog.destroy()
            self._start_bot_complete(username, runtime.account_id, job_ids[:count], stop_after)

        buttons = ttk.Frame(body)
        buttons.grid(row=5, column=0, columnspan=2, sticky="e", pady=(12, 0))
        ttk.Button(buttons, text=t("complete_http.cancel"), command=dialog.destroy).pack(side=tk.RIGHT)
        ttk.Button(buttons, text=t("botc.start"), command=start).pack(side=tk.RIGHT, padx=(0, 8))
        center_modal_on_parent(dialog, self.root, self.root.state() == "zoomed")
        bind_escape_close(dialog, on_close=dialog.destroy)

    # ----------------------------------------------------------------- run
    def _start_bot_complete(
        self, username: str, account_id: int, job_ids: list[int], stop_after: int
    ) -> None:
        batch_id = self.active_batch_id
        try:
            reopened = reset_failed_urls(
                self.connection, batch_id=batch_id, account_id=account_id, job_ids=job_ids
            )
        except ValueError as exc:
            messagebox.showerror(t("botc.title"), str(exc))
            return
        self._bot_complete_ctx = {
            "account_id": account_id,
            "username": username,
            "batch_id": batch_id,
            "job_ids": list(job_ids),
            "total": reopened,
            "done": 0,
            "ok": 0,
            "not_found": 0,
            "other": 0,
            "last": "",
            "stopped_at": 0,
        }
        self._write_console(
            t("botc.console_start", user=username, n=reopened, stop=stop_after or "-")
        )
        self.paused_batch_id = None
        self._set_pause_button_mode(False)
        self._start_batch(
            batch_id, account_ids=frozenset({account_id}), stop_after_failures=stop_after
        )
        if not self.process_runner.is_running():
            # The run never started: leave the URLs as they were.
            self._finish_bot_complete()

    # ------------------------------------------------------- live status
    def _handle_url_result(self, match) -> None:
        """One ``[GUI_URL_RESULT]`` line: update the counters and the status bar."""

        ctx = self._bot_complete_ctx
        if ctx is None or match.group("username").strip().casefold() != ctx["username"].casefold():
            return
        retry = bool(match.group("retry"))
        if not retry:
            ctx["done"] += 1
        if match.group("result") == "OK":
            ctx["ok"] += 1
            ctx["last"] = "ok"
        else:
            label = failure_label(match.group("detail"))
            ctx["last"] = label
            ctx["not_found" if label == "media not found" else "other"] += 1
        text = t(
            "botc.status",
            user=ctx["username"],
            done=min(ctx["done"], ctx["total"]),
            total=ctx["total"],
            ok=ctx["ok"],
            not_found=ctx["not_found"],
            other=ctx["other"],
            last=ctx["last"],
        )
        self._run_notice = text
        self._write_console(
            f"[Bot] @{ctx['username']}: {min(ctx['done'], ctx['total'])}/{ctx['total']} · "
            f"{ctx['last']}{' (reintento)' if retry else ''}\n"
        )
        if getattr(self, "run_monitor", None) is not None:
            self._apply_run_snapshot()
        else:
            self._set_status(text)

    def _handle_run_stop(self, count: int) -> None:
        ctx = self._bot_complete_ctx
        if ctx is not None:
            ctx["stopped_at"] = count
        message = t("botc.stopped_failures", n=count)
        self._run_notice = message
        self._write_console(message + "\n")

    # ------------------------------------------------------------ closing
    def _finish_bot_complete(self) -> None:
        """After the process ended: close what was not reached and report the outcome."""

        ctx = self._bot_complete_ctx
        if ctx is None:
            return
        self._bot_complete_ctx = None
        try:
            result = finish_bot_completion(
                self.connection, account_id=ctx["account_id"], job_ids=ctx["job_ids"]
            )
        except Exception as exc:  # noqa: BLE001 - reported; the run result is already stored
            self._write_console(t("botc.finish_error", error=str(exc)) + "\n")
            return
        _promote_batch_after_completion(self, ctx.get("batch_id"))
        stopped = bool(ctx["stopped_at"]) or bool(getattr(self, "cancel_requested", False))
        summary = t(
            "botc.done",
            user=ctx["username"],
            ok=result.completed,
            failed=result.still_failed + result.restored,
        )
        if stopped:
            summary += " " + t("botc.done_stopped")
        self._bot_complete_summary = summary
        self._write_console(summary + "\n")
        if result.needs_rename:
            self._write_console(t("botc.needs_rename", user=ctx["username"]) + "\n")
        if result.completed:
            # feat-gui-38: WORKER only; asks whether to add the new files to the published package.
            self.root.after(
                300, lambda: self._offer_publish_update(ctx.get("batch_id"), str(ctx["username"]))
            )
