"""RenderLab: ComfyUI's native interrupt, extended to every PyTorch module (R7 / O1, owner 2026-12-13).

Installed as ComfyUI/custom_nodes/renderlab_module_interrupt.py in the render image (render_pool_app.py). It adds
no nodes. ComfyUI checks its interrupt flag before each node and on every layer of models built on its own layer
classes (comfy/ops.py run_every_op, pinned revision dea870e). Models built on plain PyTorch modules, such as the
Kandinsky ImageSR pipeline (custom node 328b8a2, which checks only between images), never see the flag while they
draw. This hook runs ComfyUI's own check before every module forward, so a native ComfyUI cancel stops them
mid-image too, at the next layer, exactly the way ComfyUI stops its own models.

- It sets nothing and decides nothing: the flag is ComfyUI's, set only by its own /interrupt or job cancel, and
  cleared by ComfyUI at the start of every job (execution.py execute_async), so it cannot leak into the next job.
- It raises ComfyUI's own InterruptProcessingException (a BaseException), which ComfyUI's executor already turns
  into a normal "execution_interrupted" result; plain `except Exception` handlers in model code do not swallow it.
- Skipped while torch.compile traces (the same rule as ComfyUI's run_every_op); our workflows compile nothing.
- Cost when nothing is interrupted: one attribute read per module call plus PyTorch's hook path. Measured at P7.
"""
import torch

import comfy.model_management as model_management


def stop_if_interrupted(module, args):
    if not model_management.interrupt_processing:  # cheap unlocked read; the locked check decides
        return None
    if torch.compiler.is_compiling():
        return None
    model_management.throw_exception_if_processing_interrupted()
    return None


HOOK = torch.nn.modules.module.register_module_forward_pre_hook(stop_if_interrupted)

NODE_CLASS_MAPPINGS = {}
NODE_DISPLAY_NAME_MAPPINGS = {}
