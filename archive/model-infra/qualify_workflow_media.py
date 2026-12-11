"""Operator-only real inference and R2 qualification (one paid synthetic render)."""
from pathlib import Path
import subprocess
import modal

root = Path(__file__).resolve().parent.parent / "workflow-registry"
app = modal.App("renderlab-workflow-media-qualification")
image = (
    modal.Image.from_registry("node:22.12.0-bookworm-slim", add_python="3.12")
    .add_local_file(root / "package.json", "/registry/package.json", copy=True)
    .add_local_file(root / "package-lock.json", "/registry/package-lock.json", copy=True)
    .run_commands("cd /registry && npm ci --omit=dev --no-audit --no-fund")
    .add_local_file(root / "renderlab.ts", "/registry/renderlab.ts")
    .add_local_dir(root / "server", "/registry/server")
    .add_local_dir(root / "apps", "/registry/apps")
    .add_local_dir(root / "schema", "/registry/schema")
    .add_local_file(root / "test" / "qualify-archived-run.ts", "/registry/test/qualify-archived-run.ts")
    .add_local_dir(root / "models" / "fibo-2" / "tests" / "fixtures", "/registry/models/fibo-2/tests/fixtures")
)

@app.function(image=image, cpu=1, memory=2048, timeout=900,
              secrets=[
                  modal.Secret.from_name("renderlab-r2", environment_name="main",
                      required_keys=["R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET_NAME"]),
                  modal.Secret.from_name("renderlab-inference-auth", environment_name="main",
                      required_keys=["RENDERLAB_INFERENCE_TOKEN"]),
                  modal.Secret.from_name("renderlab-history-edge", environment_name="main",
                      required_keys=["MODAL_KEY", "MODAL_SECRET"]),
              ])
def qualify():
    import os
    gpu = modal.Cls.from_name("renderlab-inference", "Inference", environment_name="main")().serve
    prep = modal.Function.from_name("renderlab-inference", "prepare_workflow", environment_name="main")
    env = {**os.environ, "RENDERLAB_GPU_URL": gpu.get_web_url(), "RENDERLAB_PREP_URL": prep.get_web_url()}
    subprocess.run(["node", "--experimental-strip-types", "test/qualify-archived-run.ts"],
                   cwd="/registry", env=env, check=True)

@app.local_entrypoint()
def main():
    qualify.remote()
