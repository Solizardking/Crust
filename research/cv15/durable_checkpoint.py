"""Durable local checkpoint publication for ordinary research fixtures only."""
import json
import os
from pathlib import Path
import tempfile


def publish(path, state):
    """Publish a complete JSON checkpoint atomically on a local filesystem."""
    path = Path(path)
    payload = json.dumps(state, sort_keys=True, separators=(",", ":")).encode("utf-8")
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".checkpoint-", delete=False) as stream:
        pending = Path(stream.name)
        try:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            pending.unlink(missing_ok=True)
            raise
    try:
        os.replace(pending, path)
        fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        pending.unlink(missing_ok=True)


def load(path):
    return json.loads(Path(path).read_bytes())
