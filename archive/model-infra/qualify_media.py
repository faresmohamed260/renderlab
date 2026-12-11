"""Operator-only CPU R2 qualification. Credentials remain in the Modal secret."""
from pathlib import Path
import subprocess
import modal

root = Path(__file__).resolve().parent.parent / "workflow-registry"
app = modal.App("renderlab-media-qualification")
image = (
    modal.Image.from_registry("node:22.12.0-bookworm-slim", add_python="3.12")
    .add_local_file(root / "package.json", "/registry/package.json", copy=True)
    .add_local_file(root / "package-lock.json", "/registry/package-lock.json", copy=True)
    .run_commands("cd /registry && npm ci --omit=dev --no-audit --no-fund")
    .add_local_dir(root / "server", "/registry/server")
    .add_local_file(root / "renderlab.ts", "/registry/renderlab.ts")
    .add_local_dir(root / "apps", "/registry/apps")
    .add_local_dir(root / "schema", "/registry/schema")
    .add_local_file(root / "test" / "qualify-r2.ts", "/registry/test/qualify-r2.ts")
    .add_local_dir(root / "models" / "fibo-2" / "tests" / "fixtures", "/registry/models/fibo-2/tests/fixtures")
)

@app.function(image=image, cpu=1, memory=1024, timeout=600,
              secrets=[modal.Secret.from_name("renderlab-r2", environment_name="main",
                       required_keys=["R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET_NAME"])])
def qualify(prolonged: bool = False, aged_offline: bool = False):
    subprocess.run(["node", "--experimental-strip-types", "test/qualify-r2.ts"] + (["--prolonged"] if prolonged else []) + (["--aged-offline"] if aged_offline else []),
                   cwd="/registry", check=True)

@app.local_entrypoint()
def main(prolonged: bool = False, aged_offline: bool = False):
    qualify.remote(prolonged, aged_offline)