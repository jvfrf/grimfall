"""
The detail pass: SDXL paints a light layer of detail over a skin's Blender frames without moving a pixel.

Blender renders each frame twice (art/blender/render_skin.py --hd): at game size in art/renders/<name>/ and
large (about 768 px a cell) in art/renders_hd/<name>/. Here every large frame goes through SDXL at low strength
(image-to-image from the frame itself, with ControlNet holding its edges and the same noise for every frame), is
shrunk back to game size, and keeps only the colour: the outline (alpha) is the Blender frame's own, so every
pixel stays where Blender put it. Back, side and front frames get their own prompt, so backs don't grow faces.

  detail.py skin_000                          every figure of the skin with large frames, written beside them as a trial
  detail.py skin_000 --only=reaver_medium     some figures
  detail.py skin_000 --strength=0.3,0.4,0.5   several strengths, each in its own trial folder
  detail.py skin_000 --anims=idle,attack      only these animations (a quick trial)
  detail.py skin_000 --sharpen=80             also a copy sharpened after the shrink (<strength>_sharp)
  detail.py skin_000 --apply --strength=0.4   write into art/renders/ (the plain frames are kept in art/renders_plain/),
                                              then pack with: npm run skins:add -- skin_000 --skin-palette

Trial output: art/renders_detail/<strength>/<name>/ plus a side-by-side preview _compare_<name>.png there.
Run it with the skin generator's Python (tools/skins/gen/detail.bat does that).
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

import skingen as sg

RENDERS = sg.REPO / "art" / "renders"
HD = sg.REPO / "art" / "renders_hd"
DETAIL = sg.REPO / "art" / "renders_detail"
PLAIN = sg.REPO / "art" / "renders_plain"
SEED = 4242

FACING = {  # what the camera sees, per facing; and what must not appear
    "ur": ("seen from behind, his back to the viewer, the back of his head and helmet, back view",
           "face, eyes, nose, mouth, beard, front view, facing the viewer, "),
    "dl": ("three-quarter view from the front, turned to the left", ""),
    "front": ("facing the viewer, front view", "back view, "),
}


def prompt_for(skin: str, name: str, facing: str) -> tuple[str, str]:
    """name: the skin's sprite, e.g. skin_000_reaver_medium_dagger (its block in the skin's PROMPTS.md)."""
    try:
        parts = sg.sheet_prompt_parts(skin, name)
    except KeyError:  # a figure without its own block: the tier's
        parts = sg.sheet_prompt_parts(skin, "_".join(name.split("_")[:4]))
    reskin = parts["reskin"].split(" Change only colours")[0].split(" Main colours:")[0]
    reskin = reskin.replace("Re-skin this character as ", "").replace(" so it still reads as the same class.", "")
    view, avoid = FACING.get(facing, ("", ""))
    pos = ", ".join(x for x in [
        "dark fantasy action RPG character sprite, painterly, gritty, detailed, Diablo II style",
        parts.get("character") or "",
        reskin,
        view,
        "fine detail: worn leather, rivets, stitching, engraved metal, scratches, cloth folds",
        "lit from the upper left, pure black background",
    ] if x)
    return pos, avoid + sg.SDXL_NEGATIVE


def frames_of(name: str, anims: list[str]) -> list[str]:
    files = sorted(p.name for p in (HD / name).glob("*.png"))
    return [f for f in files if not anims or f.split("_")[1] in anims]


def on_black(path: Path) -> Image.Image:
    im = Image.open(path).convert("RGBA")
    bg = Image.new("RGBA", im.size, (0, 0, 0, 255))
    bg.alpha_composite(im)
    return bg.convert("RGB")


def into_outline(painted: Image.Image, plain_path: Path, sharpen: int = 0) -> Image.Image:
    """The painted frame shrunk to game size, with the plain Blender frame's own alpha: no pixel moves.
    sharpen: an unsharp mask (percent) after the shrink, so the painted detail survives at game size."""
    plain = Image.open(plain_path).convert("RGBA")
    small = painted.convert("RGB").resize(plain.size, Image.LANCZOS)
    if sharpen:
        small = small.filter(ImageFilter.UnsharpMask(radius=1.0, percent=sharpen, threshold=2))
    out = small.convert("RGBA")
    out.putalpha(plain.getchannel("A"))
    return out


def compare(name: str, files: list[str], out_dir: Path, plain_dir: Path) -> None:
    """Plain above, painted below, for a few frames of each facing, at 3x."""
    pick = []
    for facing in ("ur", "dl", "front"):
        fs = [f for f in files if f.startswith(facing + "_")]
        pick += fs[:: max(1, len(fs) // 4)][:4]
    if not pick:
        return
    a = Image.open(plain_dir / pick[0])
    c, S = a.width, 3
    sheet = Image.new("RGBA", (len(pick) * c * S, 2 * c * S), (40, 38, 36, 255))
    for k, f in enumerate(pick):
        for r, d in enumerate((plain_dir, out_dir)):
            im = Image.open(d / f).convert("RGBA").resize((c * S, c * S), Image.NEAREST)
            sheet.alpha_composite(im, (k * c * S, r * c * S))
    sheet.save(out_dir.parent / f"_compare_{name}.png")


def run_with_retries(comfy, graph, tries: int = 3):
    """One batch, tried up to 3 times; if ComfyUI died, it's started again first (an overnight run shouldn't stop
    for one hiccup)."""
    for attempt in range(1, tries + 1):
        try:
            return comfy.run(graph)[0]
        except Exception as e:  # noqa: BLE001 - any failure of one batch
            if attempt == tries:
                raise
            print(f"  (a batch failed: {str(e)[:200]}; trying again, {attempt}/{tries - 1})", flush=True)
            time.sleep(10)
            if comfy.proc and comfy.proc.poll() is not None:
                print("  (ComfyUI stopped; starting it again)", flush=True)
                comfy.start()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("skin")
    ap.add_argument("--only", default="")
    ap.add_argument("--strength", default="0.4")
    ap.add_argument("--anims", default="")
    ap.add_argument("--batch", type=int, default=2)
    ap.add_argument("--steps", type=int, default=24)
    ap.add_argument("--control", type=float, default=0.8, help="ControlNet strength (edges of the Blender frame)")
    ap.add_argument("--sharpen", type=int, default=0, help="unsharp mask after the shrink (percent, e.g. 80); in a trial, "
                    "a sharpened copy is written beside the plain one (<strength>_sharp)")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    if not sg.model_ready("sdxl"):
        sys.exit("SDXL isn't downloaded: run tools\\skins\\gen\\setup.bat -Sdxl")
    strengths = [float(x) for x in a.strength.split(",")]
    if a.apply and len(strengths) != 1:
        sys.exit("--apply takes one strength")
    only = [x for x in a.only.split(",") if x]
    anims = [x for x in a.anims.split(",") if x]
    names = sorted(p.name for p in HD.glob(f"{a.skin}_*") if (p / "meta.json").exists())
    names = [n for n in names if not only or n[len(a.skin) + 1:] in only]
    if not names:
        sys.exit(f"No large frames for {a.skin}: render them with  tools\\skins\\gen\\render_skin.bat {a.skin} --hd")
    print(f"{a.skin}: {len(names)} figures, strength {', '.join(map(str, strengths))}")
    comfy = sg.Comfy([], log_path=DETAIL / "comfy_log.txt")
    DETAIL.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    try:
        comfy.start()
        for name in names:
            files = frames_of(name, anims)
            if a.apply and (PLAIN / name / "meta.json").exists() and \
                    (RENDERS / name / "meta.json").stat().st_mtime > (PLAIN / name / "meta.json").stat().st_mtime + 1:
                # Blender rendered this figure again since it was painted: start over from the new plain frames
                shutil.rmtree(PLAIN / name)
                (RENDERS / name / "detail.json").unlink(missing_ok=True)
            plain_dir = (PLAIN / name) if (a.apply and (PLAIN / name).exists()) else (RENDERS / name)
            missing = [f for f in files if not (plain_dir / f).exists()]
            if missing:
                print(f"  {name}: skipped, {len(missing)} game-size frames missing in {plain_dir} (render without --anims first)")
                continue
            if a.apply and not (PLAIN / name).exists():
                shutil.copytree(RENDERS / name, PLAIN / name)
                plain_dir = PLAIN / name
            for strength in strengths:
                out_dir = (RENDERS / name) if a.apply else (DETAIL / f"{strength:.2f}" / name)
                out_dir.mkdir(parents=True, exist_ok=True)
                # with --apply, detail.json in the render folder lists the frames already painted (and how), so a
                # stopped run picks up where it left off
                log_path = out_dir / "detail.json"
                how = {"strength": strength, "sharpen": a.sharpen, "control": a.control, "steps": a.steps}
                painted = set()
                if a.apply and log_path.exists():
                    log = json.load(open(log_path))
                    if log.get("how") == how:
                        painted = set(log.get("frames", []))
                todo_files = [f for f in files if f not in painted]
                if a.apply and not todo_files:
                    print(f"  {name}: already painted")
                    continue
                done = len(files) - len(todo_files)
                for facing in ("ur", "dl", "front"):
                    fs = [f for f in todo_files if f.startswith(facing + "_")]
                    if not fs:
                        continue
                    pos, neg = prompt_for(a.skin, name, facing)
                    for i in range(0, len(fs), a.batch):
                        chunk = fs[i:i + a.batch]
                        ups = [comfy.upload(on_black(HD / name / f), f"{name}_{f}") for f in chunk]
                        graph = sg.graph_sdxl_batch(ups, pos, SEED, [], a.steps, prefix=f"skingen/detail_{name}",
                                                    denoise=strength, same_noise=True, controls=ups, cn_strength=a.control,
                                                    cn_end=1.0, negative=neg)
                        imgs = run_with_retries(comfy, graph)
                        for f, img in zip(chunk, imgs):
                            if a.apply:
                                into_outline(img, plain_dir / f, a.sharpen).save(out_dir / f)
                                painted.add(f)
                                continue
                            into_outline(img, plain_dir / f).save(out_dir / f)
                            if a.sharpen:
                                sharp_dir = DETAIL / f"{strength:.2f}_sharp" / name
                                sharp_dir.mkdir(parents=True, exist_ok=True)
                                into_outline(img, plain_dir / f, a.sharpen).save(sharp_dir / f)
                        done += len(chunk)
                        if a.apply:
                            json.dump({"how": how, "frames": sorted(painted)}, open(log_path, "w"), indent=0)
                        print(f"  {name} @ {strength:.2f}: {done}/{len(files)} frames  ({(time.time() - t0) / 60:.0f} min)", flush=True)
                if not a.apply:
                    meta = json.load(open(RENDERS / name / "meta.json"))
                    json.dump(meta, open(out_dir / "meta.json", "w"), indent=1)
                    compare(name, files, out_dir, plain_dir)
                    if a.sharpen:
                        sharp_dir = DETAIL / f"{strength:.2f}_sharp" / name
                        json.dump(meta, open(sharp_dir / "meta.json", "w"), indent=1)
                        compare(name, files, sharp_dir, plain_dir)
    finally:
        comfy.stop()
    print(f"done in {(time.time() - t0) / 60:.0f} min" + ("" if a.apply else f": see {DETAIL}"))
    if a.apply:
        npm = shutil.which("npm")
        if npm:
            import subprocess
            print("packing the sprites...")
            subprocess.run([npm, "run", "skins:add", "--", a.skin, "--skin-palette"], cwd=sg.REPO, check=False)
        else:
            print(f"now pack:  npm run skins:add -- {a.skin} --skin-palette")


if __name__ == "__main__":
    main()
