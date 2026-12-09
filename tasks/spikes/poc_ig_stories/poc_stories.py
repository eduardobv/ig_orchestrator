"""POC: stories de una cuenta (incluso con punto en el username) vía API interna de Instagram.

Uso:
    set IG_SESSIONID=...   (cookie sessionid de Chrome; NO guardar en el repo)
    set IG_CSRFTOKEN=...   (opcional)
    python poc_stories.py lau.barreirooo [carpeta_salida] [--download] [--uid=<id>]

Aislado: no importa nada de ig_orchestrator. Solo 2 peticiones (+ descargas CDN con --download).
Nunca imprime la cookie.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import requests

IG_APP_ID = "936619743392459"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/156.0.0.0 Safari/537.36"
)
HOST = "https://i.instagram.com"


def session() -> requests.Session:
    s = requests.Session()
    s.cookies.set("sessionid", os.environ["IG_SESSIONID"], domain=".instagram.com")
    if os.environ.get("IG_CSRFTOKEN"):
        s.cookies.set("csrftoken", os.environ["IG_CSRFTOKEN"], domain=".instagram.com")
    s.headers.update(
        {
            "accept": "*/*",
            "origin": "https://www.instagram.com",
            "referer": "https://www.instagram.com/",
            "user-agent": UA,
            "x-ig-app-id": IG_APP_ID,
        }
    )
    return s


def user_id(s: requests.Session, username: str) -> str:
    r = s.get(f"{HOST}/api/v1/users/web_profile_info/", params={"username": username}, timeout=30)
    print(f"web_profile_info -> HTTP {r.status_code}")
    r.raise_for_status()
    return r.json()["data"]["user"]["id"]


def reel_items(s: requests.Session, uid: str) -> list[dict]:
    r = s.get(f"{HOST}/api/v1/feed/reels_media/", params={"reel_ids": uid}, timeout=30)
    print(f"reels_media -> HTTP {r.status_code}")
    r.raise_for_status()
    data = r.json()
    reel = (data.get("reels") or {}).get(uid)
    return (reel or {}).get("items", [])


def best(item: dict) -> tuple[str, str]:
    if item.get("video_versions"):
        v = max(item["video_versions"], key=lambda x: x.get("width", 0) * x.get("height", 0))
        return v["url"], "mp4"
    c = max(item["image_versions2"]["candidates"], key=lambda x: x.get("width", 0) * x.get("height", 0))
    return c["url"], "jpg"


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    username = args[0]
    out = Path(args[1] if len(args) > 1 else "out")
    s = session()
    uid = next((a.split("=",1)[1] for a in sys.argv if a.startswith("--uid=")), None) or user_id(s, username)
    time.sleep(2)
    items = reel_items(s, uid)
    print(f"{username}: user_id={uid} stories={len(items)}")
    out.mkdir(parents=True, exist_ok=True)
    for it in items:
        url, ext = best(it)
        pk = str(it["pk"])
        print(f"  pk={pk} {'video' if ext == 'mp4' else 'foto '} taken_at={it.get('taken_at')} ext={ext}")
        if "--download" in sys.argv:
            r = requests.get(url, headers={"user-agent": UA}, timeout=60)  # CDN: sin cookies
            r.raise_for_status()
            (out / f"{pk}.{ext}").write_bytes(r.content)
            print(f"    guardado {pk}.{ext} {len(r.content)} bytes")
            time.sleep(1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
