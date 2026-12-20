"""The replay launcher installs this before any test module or pytest plugin."""

import os
import sys
from urllib.parse import urlsplit


def guard(event, args):
    if event == "socket.connect":
        address = args[1]
        if isinstance(address, tuple) and address[:2] != (peer.hostname, peer.port):
            raise PermissionError("Only the synthetic SDK peer is available")
    if event == "socket.getaddrinfo" and args[0] not in ("127.0.0.1", "localhost", None):
        raise PermissionError("External DNS is disabled in synthetic evaluation")


if "OPENEVALS_FIXTURE" in os.environ:
    peer = urlsplit(os.environ["OPENEVALS_FIXTURE"])
    if peer.hostname == "127.0.0.1" and peer.port:
        sys.addaudithook(guard)
        sys._synthetic_guard = True
