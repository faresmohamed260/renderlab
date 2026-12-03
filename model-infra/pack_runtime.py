"""Freefield-derived pack runtime helpers; MIT b9540bc7 infra/common.py.
Only checked-in packs are accepted. Revision pins are mandatory.
"""
import json
import hashlib
import re
from pathlib import Path, PurePosixPath

MODEL_DIRS = frozenset(("diffusion_models", "text_encoders", "vae", "loras", "checkpoints",
    "clip_vision", "latent_upscale_models", "upscale_models", "model_patches",
    "geometry_estimation", "background_removal", "frame_interpolation", "audio_encoders",
    "embeddings", "detection", "controlnet"))
# Do not enable pickle-based checkpoints merely because an importer found them.
EXTENSIONS = frozenset((".safetensors", ".gguf", ".onnx", ".json", ".model", ".txt", ".tiktoken"))
PIN = re.compile(r"[0-9a-f]{40}")
REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
BUNDLE_DIR = re.compile(r"bundles/[a-z0-9]+(?:-[a-z0-9]+)*(?:/[A-Za-z0-9_-]+)*")
NODE_REPO = re.compile(r"https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?")

def custom_node_specs(packs):
    """Upstream discovery with strict pins, collision detection and safe clone URLs."""
    out, names = {}, {}
    for path in sorted(Path(packs).glob("*.json")):
        if path.name == "index.json":
            continue
        for c in json.loads(path.read_text(encoding="utf-8")).get("custom_nodes", []):
            repo, commit = c["repo"], c["commit"]
            hit = NODE_REPO.fullmatch(repo)
            if not hit or not PIN.fullmatch(commit) or hit[2] in (".", "..") or hit[1] in (".", ".."):
                raise ValueError("Custom nodes require a pinned HTTPS GitHub repository")
            canonical = f"https://github.com/{hit[1]}/{hit[2]}.git"
            name = hit[2].lower()
            subdir=c.get("subdirectory")
            if subdir is not None and (not isinstance(subdir,str) or not re.fullmatch(r"[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*",subdir)):raise ValueError("Invalid custom-node subdirectory")
            spec=(commit,subdir)
            if (canonical in out and out[canonical] != spec) or (name in names and names[name] != canonical):
                raise ValueError("Conflicting custom-node pins or directory names")
            out[canonical], names[name] = spec, canonical
    return out

def custom_nodes(packs):
    return {repo:spec[0] for repo,spec in custom_node_specs(packs).items()}

def checksum(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda:stream.read(4*1024*1024),b''):h.update(block)
    return h.hexdigest()

def model_spec(m):
    repo, file, revision, folder = (m[k] for k in ("repo", "file", "revision", "dir"))
    if not REPO.fullmatch(repo) or any(x in (".","..") for x in repo.split("/")) or not PIN.fullmatch(revision):
        raise ValueError("Model repository and commit must be pinned")
    p = PurePosixPath(file)
    if p.is_absolute() or any(x in ("..", ".") for x in p.parts) or "\\" in file or p.suffix.lower() not in EXTENSIONS or (folder not in MODEL_DIRS and not BUNDLE_DIR.fullmatch(folder)):
        raise ValueError("Unsupported model file or directory")
    if not re.fullmatch(r"[A-Za-z0-9_. /+()@-]+", file):
        raise ValueError("Unsupported model filename")
    if folder.startswith("bundles/"):
        # Preserve the repository-relative tree under exactly one named bundle.
        parts=folder.split("/")[2:]
        if parts!=list(p.parts[:-1]) or not re.fullmatch(r"[a-f0-9]{64}",m.get("sha256","")):raise ValueError("Nested bundle path and SHA-256 pin required")
    return folder, p.name

def load_pack(packs, name):
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) or name == "index":
        raise ValueError("Invalid pack")
    pack = json.loads((Path(packs) / (name + ".json")).read_text(encoding="utf-8"))
    seen=set()
    for m in pack["models"]:
        dest=model_spec(m)
        if dest in seen:raise ValueError("Duplicate pack destination")
        seen.add(dest)
    return pack

def inspect_pack(pack, model_root, check_hub=False, token=None):
    """Use the mounted model volume; no GPU. Optional pinned HF access probes."""
    from pathlib import Path
    files = []
    for m in pack["models"]:
        folder, name = model_spec(m)
        target = Path(model_root) / folder / name
        expected = round(m["gb"] * 1e9)
        actual = target.stat().st_size if target.is_file() else 0
        status = "installed" if actual == expected else ("size_mismatch" if actual else "missing")
        result = {**m, "status": status, "bytes": actual, "expected_bytes": expected}
        if check_hub:
            from huggingface_access import access
            result["access"] = access(m["repo"], m["file"], token or "", m["revision"])
        files.append(result)
    return {"pack": pack["pack"], "ready": all(f["status"] == "installed" for f in files), "files": files}

def ensure_models(pack, model_root, token=None, commit=lambda: None, progress=lambda *args: None):
    """Freefield's per-file staging approach; pin revisions and verify bytes before moving."""
    import shutil
    import time
    import tempfile
    from huggingface_hub import hf_hub_download
    fetched, failed = [], {}
    for m in inspect_pack(pack, model_root)["files"]:
        folder, name = model_spec(m)
        key = folder + "/" + name
        if m["status"] == "installed":
            if m.get("sha256") and checksum(Path(model_root)/folder/name)!=m["sha256"]:
                failed[m["file"]]="Existing file checksum mismatch; refusing to overwrite"
                progress(key,"failed","checksum_mismatch");continue
            progress(key, "installed")
            print("Already present:", m["file"], flush=True)
            continue
        dest = Path(model_root) / folder / name
        if dest.exists():
            failed[m["file"]] = "Existing file size mismatch; refusing to overwrite"
            progress(key, "failed", "size_mismatch")
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        start = time.monotonic()
        progress(key, "downloading")
        try:
            path = hf_hub_download(repo_id=m["repo"], filename=m["file"],
                                   revision=m["revision"], token=token or False)
            if Path(path).stat().st_size != m["expected_bytes"]:
                raise ValueError("Downloaded size mismatch")
            fd, temp = tempfile.mkstemp(dir=dest.parent, suffix=".partial")
            import os
            os.close(fd)
            try:
                shutil.copyfile(path, temp)
                if m.get("sha256") and checksum(temp)!=m["sha256"]:raise ValueError("Downloaded SHA-256 mismatch")
                Path(temp).replace(dest)
                commit()
            finally:
                Path(temp).unlink(missing_ok=True)
            fetched.append(m["file"])
            progress(key, "installed")
            print(f"Staged {name} in {time.monotonic()-start:.1f}s", flush=True)
        except Exception as exc:
            failed[m["file"]] = type(exc).__name__
            progress(key, "failed", type(exc).__name__)
            print(f"Failed {name}: {type(exc).__name__}", flush=True)
    return {"fetched": fetched, "failed": failed, "inventory": inspect_pack(pack, model_root)}
