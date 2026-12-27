"""Content-addressed local RSI shards. Only return evidence, never enqueue motion."""

from .tiers import Pool
from hashlib import sha256
import json
from pathlib import Path


def freeze(src, dest):
    groups = {}
    for line in Path(src).read_bytes().splitlines(keepends=True):
        family = json.loads(line)["f"]
        groups.setdefault(family, bytearray()).extend(line)
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for key, b in groups.items():
        h = sha256(b).hexdigest()
        path = dest / h
        if not path.exists():
            with path.open("xb") as f:
                f.write(b)
        if sha256(path.read_bytes()).hexdigest() != h:
            raise ValueError("bad shard")
        manifest[key] = (h, len(b))
    return manifest


class Bank:
    def __init__(self, manifest, path, budget):
        self.manifest = manifest
        self.path = Path(path)
        self.pool = Pool(budget)

    def spec(self, tag):
        h, n = self.manifest[tag]

        def load():
            b = (self.path / h).read_bytes()
            if sha256(b).hexdigest() != h:
                raise ValueError("experience changed")
            return tuple(
                (row["goal"], row["plan"]) for row in map(json.loads, b.splitlines())
            )

        return h, n, load

    def lookup(self, epoch, current, following=None, prefetch=False):
        keys = [self.manifest[current][0]]
        if following:
            keys.append(self.manifest[following][0])
        self.pool.bind(epoch, keys)
        with self.pool.lease(epoch, *self.spec(current)) as rows:
            if following and prefetch:
                self.pool.reserve(epoch, *self.spec(following))
            return rows
