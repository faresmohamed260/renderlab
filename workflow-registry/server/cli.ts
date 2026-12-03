// RenderLab operator CLI. Adapted from Freefield server/cli.ts (MIT, b9540bc7).
// Routes existing read-only and explicitly paid commands; never owns job scheduling.
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";
import { loadRegistry } from "./registry.ts";

const registry = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const root = resolve(registry, "..");
const [command, ...args] = process.argv.slice(2);
const python = process.env.RENDERLAB_PYTHON ?? (process.platform === "win32" ? "python" : "python3");

function run(script: string, params: string[]) {
  const child = spawnSync(python, [resolve(root, script), ...params], { stdio: "inherit", cwd: root });
  if (child.error) { console.error(child.error.message); process.exit(1); }
  process.exit(child.status ?? 1);
}

if (command === "validate" || command === "apps") {
  const { apps, problems } = loadRegistry();
  if (command === "apps") {
    for (const app of apps) console.log(`${app.status.padEnd(5)}  ${(app.pack ?? "").padEnd(14)}  ${app.id}`);
  } else {
    for (const p of problems) console.log(`${p.severity}: ${p.app}: ${p.message}`);
    const bad = problems.filter(p => p.severity === "error").length;
    console.log(`${apps.length} workflows; ${bad} errors; ${problems.length - bad} warnings`);
    if (bad) process.exitCode = 1;
  }
} else if (command === "doctor") run("tools/doctor.py", args);
else if (command === "pack") {
  const [pack, ...flags] = args;
  if (!pack || !/^[a-z0-9-]+$/.test(pack)) { console.error("pack NAME [--status|--check-hub|--execute]"); process.exit(2); }
  run("workflow-registry/stage-pack.py", [pack, ...(flags.length ? flags : ["--status"])]);
} else if (command === "lab") run("workflow-registry/run-lab.py", args);
else if (command === "schemas") run("workflow-registry/tools/fresh_schemas.py", args);
else {
  console.log("Usage: npm run cli -- validate | apps | doctor [--remote] | pack NAME [--status|--check-hub|--execute] | schemas [--check] | lab [--only CASE] [--execute]");
  if (command) process.exitCode = 2;
}

