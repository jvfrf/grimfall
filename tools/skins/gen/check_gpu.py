"""What this PC's GPU can do, as one line of JSON (used by setup_skin_gen.ps1)."""
import json

import torch

r = {"torch": torch.__version__, "cuda": torch.version.cuda, "available": torch.cuda.is_available()}
if r["available"]:
    major, minor = torch.cuda.get_device_capability(0)
    r["device"] = torch.cuda.get_device_name(0)
    r["capability"] = f"{major}.{minor}"
    r["vram_gb"] = round(torch.cuda.get_device_properties(0).total_memory / 2**30, 1)
    archs = torch.cuda.get_arch_list()
    r["arch_list"] = archs
    r["arch_ok"] = f"sm_{major}{minor}" in archs
    try:
        a = torch.randn(512, 512, device="cuda", dtype=torch.float16)
        r["fp16_ok"] = bool(torch.isfinite((a @ a).float()).all())
    except Exception as e:  # noqa: BLE001
        r["fp16_ok"] = False
        r["fp16_error"] = str(e)[:200]
    try:
        x = torch.randint(-127, 127, (64, 64), dtype=torch.int8, device="cuda")
        torch._int_mm(x, x)
        torch.cuda.synchronize()
        r["int8_ok"] = True
    except Exception as e:  # noqa: BLE001
        r["int8_ok"] = False
        r["int8_error"] = str(e)[:200]
print(json.dumps(r))
