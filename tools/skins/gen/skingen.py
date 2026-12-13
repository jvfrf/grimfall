"""
Grimfall skin generator: the parts the trial (and later Skin Studio) share.

Runs on the PC with the GPU, from the skin_gen venv that setup_skin_gen.ps1 makes
(C:\\Users\\<you>\\skin_gen). It drives a local ComfyUI server over its HTTP API:
uploads a sprite sheet, sends an edit graph, waits, downloads the render. Then the
guards: lock every frame to the original outline, and score each frame for drift.

Models (all in ComfyUI/models, downloaded by the setup script):
  klein2  FLUX.2 [klein] 4B, fp8 weights (Apache 2.0): fast, runs in fp16 on an RTX 20.
  klein3  FLUX 3 Image Klein, int8 (FLUX Kommunity licence, gated; optional).
(Qwen-Image-Edit-2511 was tried and dropped: blurry and slow on this card.)
"""
from __future__ import annotations

import io
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parents[3]
SKINS_DIR = REPO / "art" / "skins"
KITS_DIR = REPO / "art" / "character-sheet"
DATA_DIR = REPO / "data"
GEN_DIR = Path(os.environ.get("SKIN_GEN_DIR", str(Path.home() / "skin_gen")))
COMFY_DIR = GEN_DIR / "ComfyUI"
VENV_PY = GEN_DIR / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
HOST = os.environ.get("SKIN_GEN_HOST", "127.0.0.1")
PORT = int(os.environ.get("SKIN_GEN_PORT", "8188"))
BASE = f"http://{HOST}:{PORT}"


def settings() -> dict:
    """What the setup script found and downloaded (skin_gen.json)."""
    p = GEN_DIR / "skin_gen.json"
    return json.loads(p.read_text("utf-8-sig")) if p.exists() else {}  # PowerShell 5 writes a BOM


MODELS = {
    "klein2": {
        "unet": "flux-2-klein-4b-fp8.safetensors",
        "clip": "qwen_3_4b.safetensors",
        "clip_type": "flux2",
        "vae": "flux2-vae.safetensors",
        "steps": 4,
    },
    "klein3": {
        "unet": "flux3-image-klein-int8-convrot.safetensors",
        "clip": "qwen3vl_4b_int8_convrot.safetensors",
        "clip_type": "flux3",
        "vae": "flux2-vae.safetensors",
        "steps": 16,
    },
    "sdxl": {  # SDXL base (CreativeML Open RAIL++-M) + ControlNet union promax (Apache 2.0) + IP-Adapter plus ViT-H (Apache 2.0)
        "ckpt": "sd_xl_base_1.0.safetensors",
        "controlnet": "controlnet-union-sdxl-promax.safetensors",
        "ipadapter": "ip-adapter-plus_sdxl_vit-h.safetensors",
        "clip_vision": "CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors",
        "steps": 24,
    }
}


def model_files(name: str) -> dict:
    return dict(MODELS[name])


def model_ready(name: str) -> bool:
    m = model_files(name)
    folders = {"unet": "diffusion_models", "clip": "text_encoders", "vae": "vae", "lora": "loras", "ckpt": "checkpoints",
               "controlnet": "controlnet", "ipadapter": "ipadapter", "clip_vision": "clip_vision"}
    return all((COMFY_DIR / "models" / folders[k] / m[k]).exists() for k in folders if k in m)


# ---------------------------------------------------------------- the ComfyUI server

def install_nodes() -> None:
    """Copy our own ComfyUI node (comfy_nodes/skingen_nodes.py) into ComfyUI/custom_nodes when it's missing or changed."""
    src = Path(__file__).resolve().parent / "comfy_nodes" / "skingen_nodes.py"
    dst = COMFY_DIR / "custom_nodes" / "skingen_nodes.py"
    if src.exists() and (not dst.exists() or dst.read_bytes() != src.read_bytes()):
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(src.read_bytes())


class Comfy:
    """A ComfyUI server: one we start (and stop), or one already running on the port."""

    def __init__(self, extra_args: list[str] | None = None, log_path: Path | None = None):
        self.extra = extra_args or []
        self.proc: subprocess.Popen | None = None
        self.log_path = log_path
        self.log_file = None

    # -- life
    def alive(self) -> bool:
        try:
            self.get("/system_stats", timeout=3)
            return True
        except Exception:
            return False

    def start(self, timeout: float = 600) -> None:
        if self.alive():
            if self.extra:
                raise RuntimeError(f"A ComfyUI is already running on port {PORT}: close it first (this step starts its own with {self.extra}).")
            return
        if not (COMFY_DIR / "main.py").exists():
            raise RuntimeError(f"ComfyUI isn't installed in {COMFY_DIR}: run setup_skin_gen.ps1 first.")
        install_nodes()
        args = [str(VENV_PY), "main.py", "--listen", HOST, "--port", str(PORT), "--disable-auto-launch",
                "--preview-method", "none", "--reserve-vram", "0.7", *self.extra]
        if self.log_path:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            self.log_file = open(self.log_path, "a", encoding="utf-8", errors="replace")
            self.log_file.write(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} {' '.join(args[1:])}\n")
            self.log_file.flush()
        flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
        self.proc = subprocess.Popen(args, cwd=COMFY_DIR, stdout=self.log_file or subprocess.DEVNULL,
                                     stderr=subprocess.STDOUT, creationflags=flags)
        end = time.time() + timeout
        while time.time() < end:
            if self.proc.poll() is not None:
                raise RuntimeError(f"ComfyUI stopped while starting (exit {self.proc.returncode}); see {self.log_path}")
            if self.alive():
                return
            time.sleep(2)
        raise RuntimeError("ComfyUI didn't start in time")

    def stop(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(30)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None
        if self.log_file:
            self.log_file.close()
            self.log_file = None

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *exc):
        self.stop()

    # -- HTTP
    def get(self, path: str, timeout: float = 60) -> bytes:
        with urllib.request.urlopen(BASE + path, timeout=timeout) as r:
            return r.read()

    def get_json(self, path: str, timeout: float = 60):
        return json.loads(self.get(path, timeout))

    def post_json(self, path: str, body: dict, timeout: float = 120):
        req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"ComfyUI refused {path}: {e.read().decode('utf-8', 'replace')[:3000]}") from None

    def upload(self, img: Image.Image, name: str) -> str:
        """Upload a picture into ComfyUI's input folder (subfolder skingen); returns the name LoadImage takes."""
        buf = io.BytesIO()
        img.save(buf, "PNG")
        boundary = uuid.uuid4().hex
        parts = []
        for key, value in (("subfolder", "skingen"), ("overwrite", "true"), ("type", "input")):
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode())
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="{name}"\r\nContent-Type: image/png\r\n\r\n'.encode())
        parts.append(buf.getvalue())
        parts.append(f"\r\n--{boundary}--\r\n".encode())
        req = urllib.request.Request(BASE + "/upload/image", data=b"".join(parts),
                                     headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        with urllib.request.urlopen(req, timeout=120) as r:
            res = json.loads(r.read())
        return f"{res['subfolder']}/{res['name']}" if res.get("subfolder") else res["name"]

    def vram(self) -> tuple[int, int]:
        """(total, free) bytes on the first device."""
        dev = self.get_json("/system_stats", timeout=5)["devices"][0]
        return int(dev.get("vram_total", 0)), int(dev.get("vram_free", 0))

    def run(self, graph: dict, timeout: float = 7200) -> tuple[list[Image.Image], dict]:
        """Queue a graph, wait, return its saved images and stats (seconds, peak VRAM in GB)."""
        res = self.post_json("/prompt", {"prompt": graph, "client_id": uuid.uuid4().hex})
        if res.get("node_errors"):
            raise RuntimeError(f"ComfyUI rejected the graph: {json.dumps(res['node_errors'])[:3000]}")
        pid = res["prompt_id"]
        start = time.time()
        peak = [0]
        stop = threading.Event()

        def watch():  # the lowest free VRAM while it runs
            while not stop.is_set():
                try:
                    total, free = self.vram()
                    peak[0] = max(peak[0], total - free)
                except Exception:
                    pass
                stop.wait(1.0)

        t = threading.Thread(target=watch, daemon=True)
        t.start()
        try:
            while True:
                if time.time() - start > timeout:
                    self.post_json("/interrupt", {})
                    raise RuntimeError("timed out")
                if self.proc and self.proc.poll() is not None:
                    raise RuntimeError("ComfyUI stopped while rendering (out of memory?); see its log")
                try:
                    hist = self.get_json(f"/history/{pid}", timeout=30)
                except (TimeoutError, OSError, urllib.error.URLError):
                    # ComfyUI can stop answering for a while when it's busy (decoding, swapping a model in or
                    # out of VRAM): keep waiting while its process is alive, up to the overall timeout
                    time.sleep(5.0)
                    continue
                if pid in hist:
                    h = hist[pid]
                    status = h.get("status", {})
                    if status.get("status_str") == "error":
                        msgs = [m for m in status.get("messages", []) if m[0] == "execution_error"]
                        detail = msgs[0][1] if msgs else status
                        if isinstance(detail, dict):
                            detail = f"{detail.get('node_type')}: {detail.get('exception_message')}"
                        raise RuntimeError(f"render failed: {str(detail)[:2000]}")
                    if status.get("completed", True):
                        break
                time.sleep(1.0)
        finally:
            stop.set()
            t.join(2)
        images = []
        for node_out in h.get("outputs", {}).values():
            for im in node_out.get("images", []):
                q = urllib.parse.urlencode({"filename": im["filename"], "subfolder": im.get("subfolder", ""), "type": im.get("type", "output")})
                for attempt in range(4):  # the server can be slow to answer while it's busy
                    try:
                        data = self.get(f"/view?{q}", timeout=120)
                        break
                    except (TimeoutError, OSError, urllib.error.URLError):
                        if attempt == 3:
                            raise
                        time.sleep(5.0)
                images.append(Image.open(io.BytesIO(data)).convert("RGB"))
        return images, {"seconds": round(time.time() - start, 1), "peak_vram_gb": round(peak[0] / 2**30, 2)}


# ---------------------------------------------------------------- edit graphs (ComfyUI API format)

class Graph:
    def __init__(self):
        self.nodes: dict[str, dict] = {}

    def add(self, cls: str, **inputs) -> str:
        nid = str(len(self.nodes) + 1)
        self.nodes[nid] = {"class_type": cls, "inputs": inputs}
        return nid


def out(nid: str, slot: int = 0) -> list:
    return [nid, slot]


def graph_klein2(image: str, prompt: str, seed: int, refs: list[str] = (), steps: int = 4, prefix: str = "skingen/klein2",
                 denoise: float = 1.0, source_as_ref: bool = True, tiled_noise: dict | None = None) -> dict:
    """FLUX.2 [klein] 4B edit, as Comfy's template: the sheet and any references as reference latents.
    With denoise below 1 it is image-to-image: sampling starts from the picture itself, part-noised, and runs only
    the last `denoise` share of the steps, so poses, outlines and positions stay and the look is repainted.
    With source_as_ref False the picture is only the starting point: the references (a look card) are the only
    reference latents, so the model draws the look rather than reconstructing the picture.
    tiled_noise (from pack_frames' packing["noise"]) gives every frame slot the same noise patch."""
    m = model_files("klein2")
    g = Graph()
    unet = g.add("UNETLoader", unet_name=m["unet"], weight_dtype="default")
    clip = g.add("CLIPLoader", clip_name=m["clip"], type=m["clip_type"], device="default")
    vae = g.add("VAELoader", vae_name=m["vae"])
    pos = g.add("CLIPTextEncode", clip=out(clip), text=prompt)
    neg = g.add("ConditioningZeroOut", conditioning=out(pos))
    src = g.add("LoadImage", image=image)
    src_lat = g.add("VAEEncode", pixels=out(src), vae=out(vae))
    for name in ([image] if source_as_ref else []) + list(refs):
        lat = src_lat if name == image else g.add("VAEEncode", pixels=out(g.add("LoadImage", image=name)), vae=out(vae))
        pos = g.add("ReferenceLatent", conditioning=out(pos), latent=out(lat))
        neg = g.add("ReferenceLatent", conditioning=out(neg), latent=out(lat))
    size = g.add("GetImageSize", image=out(src))
    sigmas = g.add("Flux2Scheduler", steps=steps, width=out(size, 0), height=out(size, 1))
    if denoise < 1.0:
        start = out(src_lat)
        sigmas = g.add("SplitSigmasDenoise", sigmas=out(sigmas), denoise=denoise)
        sig_out = out(sigmas, 1)  # the low (last) part of the schedule
    else:
        start = out(g.add("EmptyFlux2LatentImage", width=out(size, 0), height=out(size, 1), batch_size=1))
        sig_out = out(sigmas)
    sampler = g.add("KSamplerSelect", sampler_name="euler")
    noise = (g.add("SkinGenTiledNoise", noise_seed=seed, latent_factor=16, **tiled_noise) if tiled_noise
             else g.add("RandomNoise", noise_seed=seed))
    guider = g.add("CFGGuider", model=out(unet), positive=out(pos), negative=out(neg), cfg=1.0)
    lat = g.add("SamplerCustomAdvanced", noise=out(noise), guider=out(guider), sampler=out(sampler), sigmas=sig_out, latent_image=start)
    dec = g.add("VAEDecode", samples=out(lat), vae=out(vae))
    g.add("SaveImage", images=out(dec), filename_prefix=prefix)
    return g.nodes


def graph_klein2_batch(images: list[str], prompt: str, seed: int, refs: list[str] = (), steps: int = 10,
                       prefix: str = "skingen/klein2b", denoise: float = 0.7, same_noise: bool = True) -> dict:
    """FLUX.2 [klein] image-to-image over a batch of frames (one picture each), the references (a look card) shared by
    the whole batch, and, with same_noise, every frame starting from the same noise."""
    m = model_files("klein2")
    g = Graph()
    unet = g.add("UNETLoader", unet_name=m["unet"], weight_dtype="default")
    clip = g.add("CLIPLoader", clip_name=m["clip"], type=m["clip_type"], device="default")
    vae = g.add("VAELoader", vae_name=m["vae"])
    pos = g.add("CLIPTextEncode", clip=out(clip), text=prompt)
    neg = g.add("ConditioningZeroOut", conditioning=out(pos))
    for name in refs:
        lat = g.add("VAEEncode", pixels=out(g.add("LoadImage", image=name)), vae=out(vae))
        pos = g.add("ReferenceLatent", conditioning=out(pos), latent=out(lat))
        neg = g.add("ReferenceLatent", conditioning=out(neg), latent=out(lat))
    first = g.add("LoadImage", image=images[0])
    batch = first
    for name in images[1:]:
        batch = g.add("ImageBatch", image1=out(batch), image2=out(g.add("LoadImage", image=name)))
    start = g.add("VAEEncode", pixels=out(batch), vae=out(vae))
    size = g.add("GetImageSize", image=out(first))
    sigmas = g.add("Flux2Scheduler", steps=steps, width=out(size, 0), height=out(size, 1))
    sigmas = g.add("SplitSigmasDenoise", sigmas=out(sigmas), denoise=denoise)
    sampler = g.add("KSamplerSelect", sampler_name="euler")
    noise = g.add("SkinGenSameNoise", noise_seed=seed) if same_noise else g.add("RandomNoise", noise_seed=seed)
    guider = g.add("CFGGuider", model=out(unet), positive=out(pos), negative=out(neg), cfg=1.0)
    lat = g.add("SamplerCustomAdvanced", noise=out(noise), guider=out(guider), sampler=out(sampler), sigmas=out(sigmas, 1), latent_image=out(start))
    dec = g.add("VAEDecode", samples=out(lat), vae=out(vae))
    g.add("SaveImage", images=out(dec), filename_prefix=prefix)
    return g.nodes


def graph_klein3(image: str, prompt: str, seed: int, refs: list[str] = (), steps: int = 16, prefix: str = "skingen/klein3",
                 denoise: float = 1.0) -> dict:
    """FLUX 3 Image Klein (distilled) edit, as BFL's template, references kept at full size."""
    m = model_files("klein3")
    g = Graph()
    unet = g.add("UNETLoader", unet_name=m["unet"], weight_dtype="default")
    clip = g.add("CLIPLoader", clip_name=m["clip"], type=m["clip_type"], device="default")
    vae = g.add("VAELoader", vae_name=m["vae"])
    pos = g.add("CLIPTextEncode", clip=out(clip), text=prompt)
    neg = g.add("ConditioningZeroOut", conditioning=out(pos))
    ref = {"positive": out(pos), "negative": out(neg), "vae": out(vae), "resolution": "keep resolution"}
    for i, name in enumerate([image, *refs]):
        ref[f"images.image{i}"] = out(g.add("LoadImage", image=name))
    rml = g.add("ReferenceMultiLatent", **ref)
    start = out(rml, 2)
    if denoise < 1.0:
        start = out(g.add("VAEEncode", pixels=out(g.add("LoadImage", image=image)), vae=out(vae)))
    ks = g.add("KSampler", model=out(unet), seed=seed, steps=steps, cfg=1.0, sampler_name="euler", scheduler="simple",
               positive=out(rml, 0), negative=out(rml, 1), latent_image=start, denoise=denoise)
    dec = g.add("VAEDecode", samples=out(ks), vae=out(vae))
    g.add("SaveImage", images=out(dec), filename_prefix=prefix)
    return g.nodes


def graph_sdxl_batch(images: list[str], prompt: str, seed: int, refs: list[str] = (), steps: int = 24,
                     prefix: str = "skingen/sdxl", denoise: float = 0.7, same_noise: bool = True, controls: list[str] = (),
                     cn_strength: float = 0.85, cn_end: float = 0.9, ip_weight: float = 0.8, ip_type: str = "style transfer",
                     cfg: float = 5.5, negative: str = "") -> dict:
    """SDXL image-to-image over a batch of frames (one picture each): ControlNet union (canny edges of `controls`,
    the original frames, so the outline and pose are pinned), IP-Adapter plus with the look card (refs[0]) as the
    style, and the same noise for every frame."""
    m = model_files("sdxl")
    g = Graph()
    ck = g.add("CheckpointLoaderSimple", ckpt_name=m["ckpt"])
    model, clip, vae = out(ck, 0), out(ck, 1), out(ck, 2)
    if refs:
        ipa = g.add("IPAdapterModelLoader", ipadapter_file=m["ipadapter"])
        cv = g.add("CLIPVisionLoader", clip_name=m["clip_vision"])
        card = g.add("LoadImage", image=refs[0])
        model = out(g.add("IPAdapterAdvanced", model=model, ipadapter=out(ipa), image=out(card), clip_vision=out(cv),
                          weight=ip_weight, weight_type=ip_type, combine_embeds="concat", start_at=0.0, end_at=1.0,
                          embeds_scaling="V only"))
    pos = g.add("CLIPTextEncode", clip=clip, text=prompt)
    neg = g.add("CLIPTextEncode", clip=clip, text=negative)

    def batch_of(names):
        b = g.add("LoadImage", image=names[0])
        for name in names[1:]:
            b = g.add("ImageBatch", image1=out(b), image2=out(g.add("LoadImage", image=name)))
        return b

    start = g.add("VAEEncode", pixels=out(batch_of(images)), vae=vae)
    pos_c, neg_c = out(pos), out(neg)
    if controls:
        edges = g.add("Canny", image=out(batch_of(controls)), low_threshold=0.15, high_threshold=0.4)
        cn = g.add("ControlNetLoader", control_net_name=m["controlnet"])
        cn = g.add("SetUnionControlNetType", control_net=out(cn), type="canny/lineart/anime_lineart/mlsd")
        app = g.add("ControlNetApplyAdvanced", positive=pos_c, negative=neg_c, control_net=out(cn), image=out(edges),
                    strength=cn_strength, start_percent=0.0, end_percent=cn_end, vae=vae)
        pos_c, neg_c = out(app, 0), out(app, 1)
    sched = g.add("BasicScheduler", model=model, scheduler="karras", steps=steps, denoise=denoise)
    sampler = g.add("KSamplerSelect", sampler_name="dpmpp_2m")
    noise = g.add("SkinGenSameNoise", noise_seed=seed) if same_noise else g.add("RandomNoise", noise_seed=seed)
    guider = g.add("CFGGuider", model=model, positive=pos_c, negative=neg_c, cfg=cfg)
    lat = g.add("SamplerCustomAdvanced", noise=out(noise), guider=out(guider), sampler=out(sampler), sigmas=out(sched),
                latent_image=out(start))
    dec = g.add("VAEDecode", samples=out(lat), vae=vae)
    g.add("SaveImage", images=out(dec), filename_prefix=prefix)
    return g.nodes


SDXL_NEGATIVE = ("blurry, soft, deformed, extra limbs, missing limbs, extra weapon, two weapons, text, watermark, frame, border, "
                 "scenery, floor, shadow on the ground, bright background, cartoon, anime, photo")

GRAPHS = {"klein2": graph_klein2, "klein3": graph_klein3}


# ---------------------------------------------------------------- sheets, skins and prompts

def skin_folder(skin_id: str) -> Path:
    hits = sorted(SKINS_DIR.glob(f"{skin_id}_*"))
    if not hits:
        raise FileNotFoundError(f"no export folder for {skin_id} in {SKINS_DIR} (npm run skins:export {skin_id})")
    return hits[0]


def sheets_of(skin_id: str) -> list[str]:
    d = skin_folder(skin_id)
    return sorted(p.stem for p in d.glob(f"{skin_id}_*.png") if not p.stem.endswith("_guide"))


def layout_of(sheet: str) -> dict:
    """The sheet's kit layout; `cells` lists every frame square ({x, y, facing, anim, i}, `size` px wide)."""
    lay = json.loads((KITS_DIR / sheet / "layout.json").read_text("utf-8"))
    lay["cells"] = lay.get("cells") or lay["frames"]
    return lay


def skin_data(skin_id: str) -> dict:
    return json.loads((DATA_DIR / "skins.json").read_text("utf-8"))[skin_id]


def sheet_prompt_parts(skin_id: str, sheet: str) -> dict:
    """The character line and the skin's re-skin line for this sheet, from the skin's PROMPTS.md."""
    text = (skin_folder(skin_id) / "PROMPTS.md").read_text("utf-8")
    m = re.search(rf"## {re.escape(sheet)}\.png\s+```(.*?)```", text, re.S)
    if not m:
        raise KeyError(f"{sheet} isn't in PROMPTS.md")
    block = " ".join(m.group(1).split())
    char = re.search(r"The character: (.*?)\. Re-skin", block)
    reskin = re.search(r"(Re-skin this character as .*?so it still reads as the same class\.)", block)
    if not reskin:
        raise KeyError(f"no re-skin line for {sheet}")
    return {"character": char.group(1) if char else "", "reskin": reskin.group(1)}


def edit_prompt(model: str, skin_id: str, sheet: str, anchored: bool, frames: bool = False) -> str:
    p = sheet_prompt_parts(skin_id, sheet)
    sheet_ref = {"klein3": "<ref_image_0>"}.get(model, "the first image")
    anchor_ref = {"klein3": "<ref_image_1>"}.get(model, "The second image")
    what = ("a grid of animation frames of one character, every frame the same character in a different pose"
            if frames else "a sprite sheet of small animation frames of one character")
    parts = [
        f"Edit {sheet_ref}: {what}, for a dark-fantasy action RPG, painterly and gritty like Diablo II, lit from the upper left.",
        f"The character is {p['character']}." if p["character"] else "",
        p["reskin"],
        "Keep every frame exactly where it is, with the same pose, outline, size and position in every square, "
        "the same pure black background and the same gaps between squares. Apply the new look identically in every frame.",
    ]
    if anchored and frames:
        parts.append(f"{anchor_ref} shows this character already re-skinned: give every frame exactly its colours, materials, "
                     "armour pieces and details, but keep each frame's own pose and framing.")
    elif anchored:
        parts.append(f"{anchor_ref} shows this same skin already finished on another sprite sheet of the same character: "
                     "copy its colours, materials and details exactly.")
    return " ".join(x for x in parts if x)


def look_prompt(skin_id: str, sheet: str, single: bool = False) -> str:
    """For card-only renders: describe the result (the frames are only the starting point; the card is the look)."""
    p = sheet_prompt_parts(skin_id, sheet)
    reskin = p["reskin"].split(" Change only colours")[0]
    return " ".join(x for x in [
        ("One animation frame of a character for a dark-fantasy action RPG, painterly and gritty like Diablo II, "
         "lit from the upper left, on a pure black background." if single else
         "A grid of animation frames of one character for a dark-fantasy action RPG, painterly and gritty like Diablo II, "
         "lit from the upper left, every frame the same character in its own pose, on a pure black background."),
        f"The character is {p['character']}." if p["character"] else "",
        reskin,
        ("He looks exactly as in the reference image" if single else "Every frame shows him exactly as in the reference image") + ": the same colours, materials, armour pieces and details, "
        "sharp and detailed, identical from frame to frame. In every frame, whichever way he faces, he wears the reference's "
        "armour over his whole torso (never a bare chest) and the same head as the reference (the same helmet, or the same "
        "bare head), the same shoulder pieces, belt and boots.",
    ] if x)


# ---------------------------------------------------------------- tiles (the "quarters" mode)

def tile_boxes(layout: dict, cols: int = 2, rows: int = 2) -> list[tuple[int, int, int, int]]:
    """Split a sheet into cols x rows boxes along the gaps between frame squares, so no frame is cut."""
    size = layout["size"]
    W, H = layout["width"], layout["height"]
    xs = sorted({c["x"] for c in layout["cells"]})
    ys = sorted({c["y"] for c in layout["cells"]})

    def cuts(starts: list[int], total: int, n: int) -> list[int]:
        gaps = [(a + size + b) // 2 for a, b in zip(starts, starts[1:]) if b >= a + size]
        out = [0]
        for k in range(1, n):
            want = total * k / n
            out.append(min(gaps, key=lambda g: abs(g - want)) if gaps else int(want))
        return out + [total]

    cx, cy = cuts(xs, W, cols), cuts(ys, H, rows)
    return [(cx[i], cy[j], cx[i + 1], cy[j + 1]) for j in range(rows) for i in range(cols)]


def pad16(img: Image.Image) -> Image.Image:
    w, h = img.size
    W, H = -(-w // 16) * 16, -(-h // 16) * 16
    if (W, H) == (w, h):
        return img
    canvas = Image.new("RGB", (W, H), (0, 0, 0))
    canvas.paste(img, (0, 0))
    return canvas


# ---------------------------------------------------------------- frame groups (the "frames" mode)
# The models do well with big figures and badly with 96 tiny ones: so a fight sheet is cut into groups of
# frames of one facing, each frame scaled up into a grid (camp-sized figures), rendered, and shrunk back.

def frame_groups(layout: dict, group: int) -> list[list[int]]:
    """Cell indices in evenly filled groups of at most `group`, never mixing facings (consecutive frames stay together)."""
    by_facing: dict = {}
    for i, c in enumerate(layout["cells"]):
        by_facing.setdefault(c.get("facing"), []).append(i)
    out = []
    for cells in by_facing.values():
        n = -(-len(cells) // group)
        base, extra = divmod(len(cells), n)
        start = 0
        for g in range(n):
            size = base + (1 if g < extra else 0)
            out.append(cells[start:start + size])
            start += size
    return out


def figure_box(sheet: Image.Image, layout: dict, cells: list[int], margin: int = 3) -> tuple[int, int, int, int]:
    """The part of the frame square the figures of these cells use (their union), in square coordinates."""
    s = layout["size"]
    x0, y0, x1, y1 = s, s, 0, 0
    for i in cells:
        c = layout["cells"][i]
        m = figure_mask(sheet.crop((c["x"], c["y"], c["x"] + s, c["y"] + s)))
        ys, xs = np.nonzero(m)
        if xs.size:
            x0, y0, x1, y1 = min(x0, xs.min()), min(y0, ys.min()), max(x1, xs.max() + 1), max(y1, ys.max() + 1)
    if x1 <= x0:
        return (0, 0, s, s)
    return (int(max(0, x0 - margin)), int(max(0, y0 - margin)), int(min(s, x1 + margin)), int(min(s, y1 + margin)))


def pack_frames(sheet: Image.Image, layout: dict, cells: list[int], target: int = 300, gap: int = 32,
                resample=Image.LANCZOS) -> tuple[Image.Image, dict]:
    """The cells' figures cropped to the area they use, scaled up (a whole factor) so they're about `target` px tall,
    in a grid on black. Every grid slot is filled (frames repeat, the repeats are thrown away afterwards), so the
    model has no empty space to invent figures in. Slots sit on the 16 px latent grid, so the same noise can be given to
    every slot (packing["noise"], for graph_klein2's tiled_noise). Returns the picture and how to put it back."""
    bx0, by0, bx1, by1 = figure_box(sheet, layout, cells)
    bw, bh = bx1 - bx0, by1 - by0
    scale = max(2, round(target / bh))
    fw, fh = bw * scale, bh * scale
    sw, sh = -(-fw // 16) * 16, -(-fh // 16) * 16  # the slot: the frame, padded onto the latent grid
    gap = -(-gap // 16) * 16
    n = len(cells)
    cols = max(1, min(n, round((n * 1.5 * sh / sw) ** 0.5)))  # a landscape grid, about 3:2
    rows = -(-n // cols)
    W, H = cols * (sw + gap) + gap, rows * (sh + gap) + gap
    canvas = Image.new("RGB", (-(-W // 16) * 16, -(-H // 16) * 16), (0, 0, 0))
    spots = []
    for k in range(rows * cols):
        i = cells[k % n]
        c = layout["cells"][i]
        fr = sheet.crop((c["x"] + bx0, c["y"] + by0, c["x"] + bx1, c["y"] + by1)).resize((fw, fh), resample)
        x, y = gap + (k % cols) * (sw + gap), gap + (k // cols) * (sh + gap)
        canvas.paste(fr, (x + (sw - fw) // 2, y + (sh - fh) // 2))
        if k < n:
            spots.append((i, x + (sw - fw) // 2, y + (sh - fh) // 2))
    noise = {"slot_w": sw, "slot_h": sh, "step_x": sw + gap, "step_y": sh + gap, "origin_x": gap, "origin_y": gap,
             "cols": cols, "rows": rows}
    return canvas, {"spots": spots, "box": (bx0, by0, bx1, by1), "scale": scale, "noise": noise}


def unpack_frames(render: Image.Image, into: Image.Image, layout: dict, packing: dict) -> None:
    """Shrink each rendered figure back into its square in `into` (in place)."""
    bx0, by0, bx1, by1 = packing["box"]
    bw, bh, sc = bx1 - bx0, by1 - by0, packing["scale"]
    for i, x, y in packing["spots"]:
        c = layout["cells"][i]
        fr = render.crop((x, y, x + bw * sc, y + bh * sc)).resize((bw, bh), Image.LANCZOS)
        into.paste(fr, (c["x"] + bx0, c["y"] + by0))


def pack_frames_batch(sheet: Image.Image, layout: dict, cells: list[int], target: int = 300,
                      resample=Image.LANCZOS, box: tuple | None = None) -> tuple[list[Image.Image], dict]:
    """As pack_frames, but each frame its own picture (all the same size, on the latent grid), for a batch. Give the
    same `box` (figure_box over the whole sheet) to every group so all pictures share one size, and so one noise."""
    bx0, by0, bx1, by1 = box or figure_box(sheet, layout, cells)
    bw, bh = bx1 - bx0, by1 - by0
    scale = max(2, round(target / bh))
    fw, fh = bw * scale, bh * scale
    pad = 32
    sw, sh = -(-(fw + 2 * pad) // 16) * 16, -(-(fh + 2 * pad) // 16) * 16
    ox, oy = (sw - fw) // 2, (sh - fh) // 2
    pics, spots = [], []
    for i in cells:
        c = layout["cells"][i]
        fr = sheet.crop((c["x"] + bx0, c["y"] + by0, c["x"] + bx1, c["y"] + by1)).resize((fw, fh), resample)
        pic = Image.new("RGB", (sw, sh), (0, 0, 0))
        pic.paste(fr, (ox, oy))
        pics.append(pic)
        spots.append((i, ox, oy))
    return pics, {"spots": spots, "box": (bx0, by0, bx1, by1), "scale": scale}


def unpack_frames_batch(renders: list[Image.Image], into: Image.Image, layout: dict, packing: dict) -> None:
    bx0, by0, bx1, by1 = packing["box"]
    bw, bh, sc = bx1 - bx0, by1 - by0, packing["scale"]
    for img, (i, x, y) in zip(renders, packing["spots"]):
        c = layout["cells"][i]
        into.paste(img.crop((x, y, x + bw * sc, y + bh * sc)).resize((bw, bh), Image.LANCZOS), (c["x"] + bx0, c["y"] + by0))


def card_from(sheet_img: Image.Image, layout: dict, height: int = 640) -> Image.Image:
    """One big figure from a finished sheet (the first idle frame facing the viewer), as a look reference."""
    cells = layout["cells"]
    facings = list(dict.fromkeys(c.get("facing") for c in cells))
    pick = next((c for c in cells if c.get("facing") == facings[-1] and c.get("anim") == "idle"), cells[0])
    s = layout["size"]
    fr = sheet_img.crop((pick["x"], pick["y"], pick["x"] + s, pick["y"] + s))
    box = Image.eval(fr.convert("L"), lambda v: 255 if v > BLACK else 0).getbbox() or (0, 0, s, s)
    fr = fr.crop(box)
    scale = height / fr.height
    fr = fr.resize((max(16, round(fr.width * scale)), height), Image.LANCZOS)
    canvas = Image.new("RGB", (-(-(fr.width + 64) // 16) * 16, -(-(height + 64) // 16) * 16), (0, 0, 0))
    canvas.paste(fr, ((canvas.width - fr.width) // 2, (canvas.height - fr.height) // 2))
    return canvas


# ---------------------------------------------------------------- guards

BLACK = 20  # a pixel is background when no channel is above this


def figure_mask(img: Image.Image) -> np.ndarray:
    a = np.asarray(img.convert("RGB"), dtype=np.int16)
    return a.max(axis=2) > BLACK


def dilate(mask: np.ndarray, r: int) -> np.ndarray:
    out = mask.copy()
    for _ in range(r):
        m = out.copy()
        m[1:, :] |= out[:-1, :]
        m[:-1, :] |= out[1:, :]
        m[:, 1:] |= out[:, :-1]
        m[:, :-1] |= out[:, 1:]
        out = m
    return out


def lock_to_outline(render: Image.Image, original: Image.Image, radius: int = 2) -> Image.Image:
    """Keep the render only inside the original figure (grown by `radius` px); pure black elsewhere."""
    render = render.convert("RGB").resize(original.size, Image.LANCZOS) if render.size != original.size else render.convert("RGB")
    keep = dilate(figure_mask(original), radius)
    a = np.asarray(render).copy()
    a[~keep] = 0
    return Image.fromarray(a)


def _hex(c: str) -> tuple[int, int, int]:
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def score(render: Image.Image, original: Image.Image, layout: dict, palette: list[str]) -> dict:
    """How well a render kept the frames (outline overlap, edges) and how far it moved toward the skin's colours."""
    render = render.convert("RGB")
    if render.size != original.size:
        render = render.resize(original.size, Image.LANCZOS)
    o = np.asarray(original.convert("RGB"), dtype=np.float32)
    r = np.asarray(render, dtype=np.float32)
    om, rm = figure_mask(original), figure_mask(render)
    og, rg = o.mean(axis=2), r.mean(axis=2)

    def grad(g):
        gy, gx = np.gradient(g)
        return np.hypot(gx, gy)

    oe, re_ = grad(og), grad(rg)
    pal = np.array([_hex(c) for c in palette], dtype=np.float32) if palette else None
    cells = []
    for c in layout["cells"]:
        x, y, s = c["x"], c["y"], layout["size"]
        a, b = om[y:y + s, x:x + s], rm[y:y + s, x:x + s]
        union = (a | b).sum()
        iou = float((a & b).sum() / union) if union else 1.0
        zone = dilate(a, 2)
        e1, e2 = oe[y:y + s, x:x + s][zone], re_[y:y + s, x:x + s][zone]
        edge = float(np.corrcoef(e1, e2)[0, 1]) if e1.size > 10 and e1.std() > 0 and e2.std() > 0 else 0.0
        change = float(np.abs(o[y:y + s, x:x + s][a] - r[y:y + s, x:x + s][a]).mean()) if a.any() else 0.0
        cells.append({"i": len(cells), "anim": c.get("anim"), "facing": c.get("facing"), "iou": round(iou, 3),
                      "edge": round(edge, 3), "change": round(change, 1)})
    fig = om
    palette_gain = None
    if pal is not None and fig.any():
        def mean_dist(px):
            d = np.sqrt(((px[:, None, :] - pal[None, :, :]) ** 2).sum(axis=2)).min(axis=1)
            return float(d.mean())
        sample = np.flatnonzero(fig.ravel())[:: max(1, fig.sum() // 20000)]
        do = mean_dist(o.reshape(-1, 3)[sample])
        dr = mean_dist(r.reshape(-1, 3)[sample])
        palette_gain = round(1 - dr / do, 3) if do else None
    flagged = [c["i"] for c in cells if c["iou"] < 0.8 or c["edge"] < 0.45]
    mean = lambda k: round(float(np.mean([c[k] for c in cells])), 3)
    blank = float(r[fig].mean()) < 8 if fig.any() else True
    return {
        "iou": mean("iou"), "edge": mean("edge"), "change": mean("change"), "palette_gain": palette_gain,
        "flagged": flagged, "blank": blank, "cells": cells,
    }


def colour_match(img: Image.Image, anchor: Image.Image) -> Image.Image:
    """Pull a render's figure colours toward an anchor's (per-channel histogram matching on figure pixels)."""
    a = np.asarray(img.convert("RGB")).copy()
    b = np.asarray(anchor.convert("RGB"))
    ma, mb = figure_mask(img), figure_mask(anchor)
    if not ma.any() or not mb.any():
        return img
    for ch in range(3):
        src, ref = a[..., ch][ma], b[..., ch][mb]
        s_vals, s_idx, s_counts = np.unique(src, return_inverse=True, return_counts=True)
        r_vals, r_counts = np.unique(ref, return_counts=True)
        s_q = np.cumsum(s_counts) / src.size
        r_q = np.cumsum(r_counts) / ref.size
        mapped = np.interp(s_q, r_q, r_vals)
        chan = a[..., ch]
        chan[ma] = np.round(mapped[s_idx]).astype(np.uint8)
    return Image.fromarray(a)

def consistency(img: Image.Image, layout: dict) -> dict:
    """How much the look varies from frame to frame, per facing: each frame's figure split into head, torso and legs,
    the mean colour of each band, and the average distance (RGB units) of each frame from its facing's median frame.
    Lower is steadier; compare with the original sheet's value (its frames vary only by pose and shading)."""
    img = img.convert("RGB")
    a = np.asarray(img, dtype=np.float32)
    s = layout["size"]
    by_facing: dict = {}
    for c in layout["cells"]:
        fr = a[c["y"]:c["y"] + s, c["x"]:c["x"] + s]
        m = fr.max(axis=2) > BLACK
        ys = np.nonzero(m.any(axis=1))[0]
        if ys.size < 6:
            continue
        top, bot = ys[0], ys[-1] + 1
        cuts = [top, top + (bot - top) // 4, top + (bot - top) * 3 // 5, bot]  # head, torso, legs
        vec = []
        for y0, y1 in zip(cuts, cuts[1:]):
            band = fr[y0:y1][m[y0:y1]]
            vec.extend(band.mean(axis=0) if band.size else [0, 0, 0])
        by_facing.setdefault(c.get("facing"), []).append(np.array(vec))
    per = {}
    for f, vecs in by_facing.items():
        v = np.stack(vecs)
        med = np.median(v, axis=0)
        d = np.sqrt(((v - med) ** 2).reshape(len(v), 3, 3).sum(axis=2)).mean(axis=1)  # per frame, mean over bands
        per[str(f)] = {"mean": round(float(d.mean()), 1), "worst": round(float(d.max()), 1),
                       "outliers": int((d > max(12.0, 2.5 * float(np.median(d)))).sum())}
    allm = [p["mean"] for p in per.values()]
    return {"mean": round(float(np.mean(allm)), 1) if allm else 0.0, "facings": per}


def colour_match_by_facing(img: Image.Image, layout: dict, ref: Image.Image) -> Image.Image:
    """colour_match, done separately for each facing's frames: facings are lit differently in the original, and one
    match over all of them maps the brightest facing onto the reference's skin tones."""
    img = img.convert("RGB")
    out = img.copy()
    s = layout["size"]
    by_facing: dict = {}
    for c in layout["cells"]:
        by_facing.setdefault(c.get("facing"), []).append(c)
    for cells in by_facing.values():
        only = Image.new("RGB", img.size, (0, 0, 0))
        for c in cells:
            box = (c["x"], c["y"], c["x"] + s, c["y"] + s)
            only.paste(img.crop(box), box[:2])
        matched = colour_match(only, ref)
        for c in cells:
            box = (c["x"], c["y"], c["x"] + s, c["y"] + s)
            out.paste(matched.crop(box), box[:2])
    return out
