"""API käivitaja Railwayle: kuulab pordil $PORT (vaikimisi 8000) ja hostil "::" nii, et võtab vastu
nii IPv6 (Railway privaatvõrk, *.railway.internal) kui ka IPv4 ühendusi (tervisekontroll, kohalik arendus).

Uvicorn/asyncio seab `--host ::` korral IPV6_V6ONLY=1 ja IPv4 jääks välja, seepärast luuakse kahe pere (dual-stack)
pesa siin ise ja antakse uvicornile `sockets=` kaudu. Kui IPv6 pole saadaval, kuulatakse 0.0.0.0.
"""
from __future__ import annotations

import os
import socket

import uvicorn


def make_socket(port: int) -> socket.socket:
    try:
        s = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
        s.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("::", port))
    except OSError:  # IPv6 puudub
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("0.0.0.0", port))
    return s


def main(app: str = "lawdb.api:app") -> None:
    sock = make_socket(int(os.environ.get("PORT", "8000")))
    print(f"kuulab {sock.getsockname()}", flush=True)
    config = uvicorn.Config(app, proxy_headers=True, forwarded_allow_ips="*")
    uvicorn.Server(config).run(sockets=[sock])


if __name__ == "__main__":
    main(os.environ.get("LAWDB_APP", "lawdb.api:app"))
