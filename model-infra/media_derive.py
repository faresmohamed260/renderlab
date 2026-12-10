"""B3 media derivatives: WebP thumbnails (256 px) and previews (1280 px) beside each archived image.

Runs in its own parallel Modal function, never in the single history writer. Originals are only read
(checksum-verified) and never changed. Idempotent: existing derivatives are skipped. Writes only its own
table (renderlab_library.derivatives) under its own role.

Deletion safety: the derivative object is stored first, then the run row is re-checked; if the run is gone
or being deleted, the object is removed again and no row is written. A run deleted later removes the
derivatives with the rest of its R2 prefix, and the rows cascade with the run row.
"""
import hashlib
import io
import re

from library_index import MEDIA_FILE, RUN_ID, _Database

MEDIA_ROLE = "renderlab_media_writer"
SIZES = (("thumb", 256, 78), ("preview", 1280, 85))
DERIVED_KEY = re.compile(r"v1/history/\d{8}-\d{9}-[0-9a-f]{4}/(input|out)-[a-z0-9_-]+_(thumb|preview)\.webp")


def derived_key(run_id, file, kind):
    return f"v1/history/{run_id}/{file.rsplit('.', 1)[0]}_{kind}.webp"


def render(data, max_side, quality):
    """Return (webp bytes, width, height, source max side). Keeps transparency and orientation."""
    from PIL import Image, ImageOps
    with Image.open(io.BytesIO(data)) as im:
        im.load()
        im = ImageOps.exif_transpose(im)
        source = max(im.size)
        alpha = im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info)
        im = im.convert("RGBA" if alpha else "RGB")
        im.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        im.save(out, "WEBP", quality=quality, method=4)
        return out.getvalue(), im.size[0], im.size[1], source


class MediaIndex(_Database):
    def run(self, run_id):
        with self.transaction() as db:
            row = db.execute("SELECT id, status, objects FROM runs WHERE id=%s", (run_id,)).fetchone()
            if not row:
                return None
            have = db.execute("SELECT file, kind FROM derivatives WHERE run_id=%s", (run_id,)).fetchall()
        return row, {(h["file"], h["kind"]) for h in have}

    def alive(self, run_id):
        with self.transaction() as db:
            row = db.execute("SELECT status FROM runs WHERE id=%s", (run_id,)).fetchone()
        return bool(row) and row["status"] != "deleting"

    def record(self, run_id, file, kind, key, width, height, size):
        with self.transaction() as db:
            db.execute("INSERT INTO derivatives (run_id, file, kind, key, width, height, bytes) "
                       "VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (run_id, file, kind) DO UPDATE SET "
                       "key=EXCLUDED.key, width=EXCLUDED.width, height=EXCLUDED.height, bytes=EXCLUDED.bytes",
                       (run_id, file, kind, key, width, height, size))

    def missing(self, limit=500):
        """Runs with an archived image that has no thumbnail yet (newest first)."""
        with self.transaction() as db:
            rows = db.execute(
                "SELECT r.id FROM runs r WHERE r.status <> 'deleting' AND EXISTS ("
                "SELECT 1 FROM jsonb_object_keys(r.objects) f WHERE f ~ '\\.(png|jpe?g|webp)$' AND NOT EXISTS ("
                "SELECT 1 FROM derivatives d WHERE d.run_id = r.id AND d.file = f AND d.kind = 'thumb')) "
                "ORDER BY r.id DESC LIMIT %s", (limit,)).fetchall()
        return [r["id"] for r in rows]


def derive(run_id, index, storage, log=print):
    """Create missing derivatives for one run. Returns counts; never raises for one bad file."""
    if not isinstance(run_id, str) or not RUN_ID.fullmatch(run_id):
        raise ValueError("Invalid run ID")
    found = index.run(run_id)
    counts = {"made": 0, "skipped": 0, "notReady": 0, "failed": 0}
    if not found:
        return counts
    row, have = found
    if row["status"] == "deleting":
        return counts
    for file, key in sorted((row["objects"] or {}).items()):
        if not MEDIA_FILE.fullmatch(file):
            continue
        todo = [s for s in SIZES if (file, s[0]) not in have]
        if not todo:
            counts["skipped"] += 1
            continue
        status, data, headers = storage.request("GET", key)
        if status == 404:
            counts["notReady"] += 1  # not archived yet; the daily sweep retries
            continue
        expected = (headers.get("x-amz-meta-sha256") or "") if headers else ""
        if status != 200 or (expected and hashlib.sha256(data).hexdigest() != expected):
            counts["failed"] += 1
            log("derive: original unreadable " + run_id + "/" + file)
            continue
        for kind, side, quality in todo:
            try:
                webp, w, h, source = render(data, side, quality)
            except Exception as exc:
                counts["failed"] += 1
                log("derive: decode failed " + run_id + "/" + file + " " + type(exc).__name__)
                break
            if kind == "preview" and source <= side:
                continue  # original is already preview-sized; links fall back to it
            dkey = derived_key(run_id, file, kind)
            put, _, _ = storage.request("PUT", dkey, webp, "image/webp", {"sha256": hashlib.sha256(webp).hexdigest()})
            if put != 200:
                counts["failed"] += 1
                continue
            try:
                ok = index.alive(run_id)
                if ok:
                    index.record(run_id, file, kind, dkey, w, h, len(webp))
            except Exception:
                ok = False
            if not ok:
                storage.request("DELETE", dkey)
                return counts
            counts["made"] += 1
    return counts
