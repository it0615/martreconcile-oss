"""Pause an owned repair process at a real durable boundary for the parent."""

import signal
import sys
from pathlib import Path

from martreconcile.db import Config, Store

from martreconcile.engine import read_batch


class SuspendedStore(Store):
    def _checkpoint(self, name):
        if name == boundary:
            print(name, flush=True)
            while True:
                signal.pause()


if __name__ == "__main__":
    socket, port, role, schema, boundary, source = sys.argv[1:]
    with SuspendedStore(
        Config(Path(socket), int(port), "postgres", role, schema)
    ) as repo:
        if boundary == "after_acceptance":
            repo.ingest(read_batch(Path(source)))
        else:
            repo.resume()
