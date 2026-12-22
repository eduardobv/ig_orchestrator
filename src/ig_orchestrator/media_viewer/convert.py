"""Convert images to JPEG (Pillow) and videos to MP4 (ffmpeg), feat-uc2-47. No Qt.

``produce`` only writes the new file inside the journal folder, so nothing half done appears among
the media and it can run in another thread. ``commit`` (in the thread of the database) sends the
original to the viewer's trash and puts the new file in place. Nothing is overwritten.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from ig_orchestrator.media_viewer.file_ops import (CONTENT, EXISTS, GATED, GONE, IN_USE, SUFFIXED, Batch,
                                                   FileRenamer, RenameError, Renamed, content_of)
from ig_orchestrator.media_viewer.files import Entry, file_extension, file_kind, media_id_of, path_key
from ig_orchestrator.media_viewer.trash import MANIFEST, TrashService
from ig_orchestrator.renaming.files import FILENAME_MANUAL_RE

# why a file is not converted
ALREADY, ANIMATED, NOT_MEDIA, NO_FFMPEG = "already", "animated", "not_media", "no_ffmpeg"
CHANGED, FAILED, NEEDS_ENCODING = "changed", "failed", "needs_encoding"
ALPHA = "alpha"  # warning: transparency is flattened on white

JPEG_QUALITY = 95
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class Cancelled(Exception):
    pass


@dataclass(frozen=True)
class ConvertPlan:
    source: Path
    target: Path
    kind: str = ""  # "image" or "video"
    problems: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    stamp: tuple[int, int] = (0, 0)  # size and mtime of the source when previewed
    account_id: int | None = None

    @property
    def can_run(self) -> bool:
        return not self.problems


@dataclass(frozen=True)
class Product:
    file: Path  # in the journal folder
    encoded: bool = False  # the video was encoded again


def find_ffmpeg() -> str | None:
    return shutil.which("ffmpeg")


def _stamp(path: Path) -> tuple[int, int]:
    stat = path.stat()
    return stat.st_size, stat.st_mtime_ns


def _image_flags(path: Path) -> tuple[bool, bool]:
    """``(animated, transparent)``; both false when unreadable (converting will say why)."""

    from PIL import Image

    try:
        with Image.open(path) as image:
            transparent = image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info
            return bool(getattr(image, "is_animated", False)), transparent
    except Exception:  # noqa: BLE001 - Pillow raises many kinds
        return False, False


class Converter:
    def __init__(self, renamer: FileRenamer, trash: TrashService, ffmpeg: str | None = None) -> None:
        """``renamer`` gives the root, the journal and the guards; ``trash`` keeps the originals."""

        self.renamer, self.trash = renamer, trash
        self.ffmpeg = ffmpeg or find_ffmpeg()

    # -- preview -------------------------------------------------------------
    def plan(self, sources: list[Path]) -> list[ConvertPlan]:
        running = self.renamer.running()
        taken: set[str] = set()
        plans = []
        for source in map(Path, sources):
            plan = self._plan(source, taken, running)
            if plan.can_run:
                taken.add(path_key(plan.target))
            plans.append(plan)
        return plans

    def _plan(self, source: Path, taken: set[str], running: bool) -> ConvertPlan:
        def refused(code: str, kind: str = "") -> ConvertPlan:
            return ConvertPlan(source, source, kind, (code,))

        if reason := self.renamer.blocked(source, running):
            return refused(reason)
        kind, extension = file_kind(source.name), file_extension(source.name)
        if kind not in ("image", "video"):
            return refused(NOT_MEDIA)
        content = content_of(source)
        warnings: list[str] = []
        if kind == "image":
            if content == "jpeg":
                return refused(ALREADY, kind)
            animated, transparent = _image_flags(source)
            if animated:
                return refused(ANIMATED, kind)
            if transparent:
                warnings.append(ALPHA)
            ending = extension if extension in ("jpg", "jpeg") else "jpeg"
        else:
            if content == "mp4" and extension in ("mp4", "m4v"):
                return refused(ALREADY, kind)
            if not self.ffmpeg:
                return refused(NO_FFMPEG, kind)
            ending = "mp4"
        target = source.with_name(f"{source.stem}.{ending}")

        def used(path: Path) -> bool:
            return path_key(path) in taken or (path_key(path) != path_key(source) and path.exists())

        if used(target):
            if not self.renamer.library:  # a suffix would slip past the renaming gate
                return ConvertPlan(source, target, kind, (EXISTS,))
            number = 1
            while used(target):
                target = source.with_name(f"{source.stem} ({number}).{ending}")
                number += 1
            warnings.append(SUFFIXED)
        if not self.renamer.library and FILENAME_MANUAL_RE.match(target.name) \
                and not FILENAME_MANUAL_RE.match(source.name):
            warnings.append(GATED)
        account = self.renamer.account_of(source) if self.renamer.library else None
        return ConvertPlan(source, target, kind, (), tuple(warnings), _stamp(source),
                           account[0] if account else None)

    # -- the new file (any thread) -------------------------------------------
    def start(self) -> str:
        operation = f"{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}"
        (self.renamer.journal / operation).mkdir(parents=True, exist_ok=True)
        return operation

    def produce(self, plan: ConvertPlan, operation: str, number: int, reencode: bool = True,
                cancelled: Callable[[], bool] = lambda: False) -> Product:
        """``RenameError`` or ``Cancelled``; nothing is left behind then."""

        temporary = self.renamer.journal / operation / f"{number}.part"
        try:
            if cancelled():
                raise Cancelled
            encoded = False
            if plan.kind == "image":
                self._to_jpeg(plan.source, temporary)
            else:
                encoded = self._to_mp4(plan.source, temporary, reencode, cancelled)
            if cancelled():
                raise Cancelled
            if not temporary.is_file() or not temporary.stat().st_size:
                raise RenameError(FAILED, "empty result")
            stat = plan.source.stat()  # the date of the media is kept: the app sorts by it
            os.utime(temporary, ns=(stat.st_atime_ns, stat.st_mtime_ns))
            return Product(temporary, encoded)
        except (Cancelled, RenameError):
            temporary.unlink(missing_ok=True)
            raise
        except Exception as exc:  # noqa: BLE001 - Pillow and the disk raise many kinds
            temporary.unlink(missing_ok=True)
            raise RenameError(FAILED, str(exc)) from exc

    @staticmethod
    def _to_jpeg(source: Path, target: Path) -> None:
        from PIL import Image

        with Image.open(source) as image:
            image.load()
            extra = {key: image.info[key] for key in ("exif", "icc_profile") if image.info.get(key)}
            if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
                layer = image.convert("RGBA")
                flat = Image.new("RGB", layer.size, "white")
                flat.paste(layer, mask=layer.getchannel("A"))
            else:
                flat = image if image.mode in ("RGB", "L", "CMYK") else image.convert("RGB")
            flat.save(target, "JPEG", quality=JPEG_QUALITY, **extra)

    def _to_mp4(self, source: Path, target: Path, reencode: bool, cancelled: Callable[[], bool]) -> bool:
        """Copy the streams as they are; only if MP4 cannot hold them, encode. ``True`` if it did."""

        head = [self.ffmpeg, "-nostdin", "-v", "error", "-y", "-i", str(source),
                "-map", "0:v:0", "-map", "0:a?", "-map_metadata", "0"]
        tail = ["-movflags", "+faststart", "-f", "mp4", str(target)]
        if self._run([*head, "-c", "copy", *tail], cancelled) is None:
            return False
        if not reencode:
            raise RenameError(NEEDS_ENCODING)
        encode = ["-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
                  "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-c:a", "aac", "-b:a", "192k"]
        if error := self._run([*head, *encode, *tail], cancelled):
            raise RenameError(FAILED, error)
        return True

    @staticmethod
    def _run(command: list[str], cancelled: Callable[[], bool]) -> str | None:
        """``None`` when it worked, else what ffmpeg said."""

        try:
            process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,  # noqa: S603
                                       creationflags=_NO_WINDOW)
        except OSError as exc:
            raise RenameError(FAILED, str(exc)) from exc
        while True:
            try:
                _, errors = process.communicate(timeout=0.2)
                break
            except subprocess.TimeoutExpired:
                if cancelled():
                    process.kill()
                    process.communicate()
                    raise Cancelled from None
        if process.returncode == 0:
            return None
        lines = errors.decode("utf-8", "replace").strip().splitlines()
        return lines[-1] if lines else f"ffmpeg {process.returncode}"

    # -- put in place (the thread of the database) ----------------------------
    def _manifest(self, operation: str) -> dict:
        try:
            return json.loads((self.renamer.journal / operation / MANIFEST).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"date": f"{datetime.now():%Y-%m-%d %H:%M}", "type": "convert", "items": []}

    def _write(self, operation: str, data: dict) -> None:
        (self.renamer.journal / operation / MANIFEST).write_text(
            json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def _to_trash(self, path: Path, media_of: Path) -> str:
        """The ref in the trash. Not a discard: the media stays. Folders are not pruned, the other
        file is about to take its place."""

        kept = {(media_id_of(media_of.name), file_kind(media_of.name))}
        result = self.trash.delete([Entry(path)], kept=kept, prune=False)
        if not result.refs:
            raise RenameError(result.skipped[0][1] if result.skipped else IN_USE)
        return result.refs[0]

    def commit(self, plan: ConvertPlan, operation: str, product: Product) -> Renamed:
        try:
            if reason := self.renamer.blocked(plan.source):
                raise RenameError(reason)
            if _stamp(plan.source) != plan.stamp:
                raise RenameError(CHANGED)
            if path_key(plan.target) != path_key(plan.source) and plan.target.exists():
                raise RenameError(EXISTS)
            data = self._manifest(operation)
            item = {"from": self.renamer.relative(plan.source), "to": self.renamer.relative(plan.target),
                    "size": product.file.stat().st_size, "trash": ""}
            data["items"].append(item)
            self._write(operation, data)  # before touching the media
            item["trash"] = self._to_trash(plan.source, plan.source)
            try:
                os.rename(product.file, plan.target)
            except OSError as exc:
                self.trash.restore([item["trash"]])
                raise RenameError(EXISTS if isinstance(exc, FileExistsError) else IN_USE, str(exc)) from exc
            self._write(operation, data)
        except OSError as exc:
            raise RenameError(IN_USE, str(exc)) from exc
        finally:
            product.file.unlink(missing_ok=True)
        return Renamed(operation, plan.source, plan.target, plan.account_id)

    def finish(self, operation: str) -> bool:
        """Drop the record of an operation that changed nothing. ``True`` if something remains."""

        folder = self.renamer.journal / operation
        data = self._manifest(operation)
        data["items"] = [i for i in data["items"] if i["trash"] and (self.renamer.root / i["to"]).is_file()]
        if data["items"]:
            self._write(operation, data)
            return True
        shutil.rmtree(folder, ignore_errors=True)  # only what this operation created
        return False

    def undo(self, operation: str) -> Batch:
        """The converted files to the trash and the originals back."""

        data = self._manifest(operation)
        if data.get("undone") or not data["items"]:
            raise RenameError(GONE)
        done: list[Renamed] = []
        failed: list[tuple[str, str]] = []
        left: list[dict] = []
        kept_refs = {i.ref for i in self.trash.items()}
        for item in reversed(data["items"]):
            current, original = self.renamer.root / item["to"], self.renamer.root / item["from"]
            reason = self.renamer.blocked(current)
            if not reason and current.stat().st_size != item["size"]:
                reason = CHANGED
            if not reason and item["trash"] not in kept_refs:
                reason = GONE  # the original is no longer in the trash
            if not reason and path_key(current) != path_key(original) and original.exists():
                reason = EXISTS
            account = self.renamer.account_of(current) if self.renamer.library and not reason else None
            if not reason:
                try:
                    ref = self._to_trash(current, original)
                    result = self.trash.restore([item["trash"]])
                    if not result.restored:
                        self.trash.restore([ref])
                        reason = IN_USE
                except RenameError as exc:
                    reason = exc.code
            if reason:
                failed.append((current.name, reason))
                left.insert(0, item)
                continue
            done.append(Renamed(operation, current, original, account[0] if account else None))
        data["items"], data["undone"] = left or data["items"], not left
        try:
            self._write(operation, data)
        except OSError:
            pass
        return Batch(operation, tuple(done), tuple(failed), len(left))
