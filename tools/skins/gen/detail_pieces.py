"""
The detail pass for layered pieces: SDXL paints a light layer of detail over whole outfits, and the paint is cut
back into the pieces, so they still stack in any combination.

Blender renders each pose's outfits whole and large (art/blender/pieces.py --outfits: every .blend of the pose,
each armour tier also bare-headed) into art/renders/outfits/<pose>/<outfit>/, with a piece map at game size
(<frame>_id.png: which piece each pixel shows). Here every large frame goes through SDXL at low strength
(image-to-image from the frame itself, ControlNet holding its edges, the same noise for every frame of an
animation so it doesn't flicker), is shrunk to game size, and each pixel's colour goes into the piece the map says
it shows, in a copy of the plain pieces: art/renders/pieces_painted/<pose>/. Alpha and depth stay the plain
Blender ones, so nothing moves and the stacking in the game is unchanged.

A piece takes its paint from its own outfit first (the .blend it was rendered from; a head from its bare-headed
outfit); other outfits only fill what that one couldn't see. What no outfit shows stays plain.

  detail_pieces.py reaver_1h                         one pose (a trial: a few frames, side by side, in art/renders/detail_trial/)
  detail_pieces.py reaver_1h --apply                 paint the whole pose into art/renders/pieces_painted/
  detail_pieces.py all --apply                       every pose with outfits (base, skins, camp, portraits)
  detail_pieces.py skin_006 --apply                  every pose of a skin
  --strength=0.3 (sprites)  --portrait-strength=0.55 (portraits: enough to paint faces)  --steps=24  --batch=4
Stopping and resuming: run the same command again; finished outfits are skipped (_detail.json in each pose's
painted folder lists what's done). Then pack:  node tools/sprites/pack_pieces.mjs --src=art/renders/pieces_painted
Run it with the skin generator's Python (tools/skins/gen/detail_pieces.bat does that).
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

import skingen as sg

OUTFITS = sg.REPO / "art" / "renders" / "outfits"
PLAIN = sg.REPO / "art" / "renders" / "pieces"
PAINTED = sg.REPO / "art" / "renders" / "pieces_painted"
TRIAL = sg.REPO / "art" / "renders" / "detail_trial"
PIECE_IDS = ("head", "helm", "torso", "arms", "hands", "legs", "feet", "belt", "main", "off")   # as pieces.py
BODY = ("head", "helm", "torso", "arms", "hands", "legs", "feet", "belt")
SEED = 4242

WHO = {  # how the models are built (the voices decide who is a woman: Huntress and Pyromancer)
    "reaver": "a hulking bald bearded barbarian warrior, a man",
    "huntress": "a lean huntress archer, a woman with a braid",
    "pyromancer": "a fire sorceress in long robes, a woman",
    "gravecaller": "a gaunt necromancer, a man",
    "templar": "a holy crusader knight, a man",
    "shadowblade": "a hooded assassin with a mask, lithe and dangerous",
}
TIER = {"light": "light armour", "medium": "medium armour", "heavy": "heavy plate armour"}
FACING = {  # what the camera sees; and what must not appear
    "ur": ("seen from behind, back view", "face, eyes, nose, mouth, front view, "),
    "dl": ("three-quarter view from the front", ""),
    "front": ("facing the viewer, front view", "back view, "),
    "portrait": ("head and shoulders portrait, three-quarter view, detailed face: eyes, brows, nose, mouth, "
                 "weathered skin", "blank face, featureless face, mask-like face, "),
}


def prompt_for(pose: str, outfit: str, facing: str) -> tuple[str, str]:
    skins = json.load(open(sg.DATA_DIR / "skins.json", encoding="utf-8"))
    parts = pose.split("_")
    skin = "_".join(parts[:2]) if parts[0] == "skin" else None
    cls = parts[2] if skin else parts[0]
    tier = next((t for t in TIER if f"_{t}" in outfit), "medium")
    look = ""
    if skin and skin in skins:
        s = skins[skin]
        look = f"{s['look']}; {s.get(tier, '')}; {s.get('weapon', '')}"
    view, avoid = FACING.get(facing, ("", ""))
    pos = ", ".join(x for x in [
        "dark fantasy action RPG character, painterly, gritty, detailed, Diablo II style",
        WHO.get(cls, cls), TIER[tier], look,
        "bare head" if outfit.endswith("_bare") else "",
        view,
        "fine detail: worn leather, rivets, stitching, engraved metal, scratches, cloth folds",
        "lit from the upper left, pure black background",
    ] if x)
    return pos, avoid + sg.SDXL_NEGATIVE


def owners(plan: dict, pose: str) -> tuple[dict, dict]:
    """{outfit: {piece id: piece folder}}: which plain piece each part of an outfit is; and {blend: [piece
    folders rendered from it]} (as pieces.py main() assigns them)."""
    raw = json.load(open(sg.REPO / "art" / "pieces.json"))
    parts = pose.split("_")
    cls_i = 2 if parts[0] == "skin" else 0
    cls, pose_name = parts[cls_i], parts[cls_i + 1]
    spec = raw[cls]["poses"][pose_name]
    tier_of = {b: t for t, b in spec["tiers"].items()}
    rendered = {}                                    # blend -> {piece: folder}, as pieces.py main() assigns them
    for t, b in spec["tiers"].items():
        for p in BODY:
            rendered.setdefault(b, {})[p] = f"{p}_{t}"
    for w, b in spec.get("main", {}).items():
        rendered.setdefault(b, {})["main"] = f"main_{w}"
    for o, b in spec.get("off", {}).items():
        rendered.setdefault(b, {})["off"] = f"off_{o}"
    result = {}
    for name, info in plan["outfits"].items():
        b = info["blend"]
        tier = tier_of.get(b) or next((t for t in TIER if f"_{t}" in b), "medium")
        m = {p: f"{p}_{tier}" for p in BODY}
        m.update(rendered.get(b, {}))
        if "main" not in m:                          # a tier's own weapon: the one rendered from it, else the first
            m["main"] = next((v for v in rendered.get(b, {}).values() if v.startswith("main_")),
                             f"main_{next(iter(spec.get('main', {'x': 0})))}")
        for h in info["hidden"]:
            m.pop(h, None)
        result[name] = {p: f for p, f in m.items() if (PLAIN / pose / f).is_dir()}
    return result, {b: list(v.values()) for b, v in rendered.items()}


def order_of(plan: dict) -> list[str]:
    """Bare-headed outfits first (a head is painted whole from them), then the tiers, then weapons and off-hands."""
    names = list(plan["outfits"])
    tiers = {n[:-len("_bare")] for n in names if n.endswith("_bare")}
    return sorted(names, key=lambda n: (0 if n.endswith("_bare") else 1 if n in tiers else 2, n))


def home_of(plan: dict, owner: dict, rendered: dict) -> dict:
    """{piece folder: the outfit that paints it first}: the first (in order_of) made from the .blend the piece was
    rendered from."""
    home = {}
    for name in order_of(plan):
        mine = set(rendered.get(plan["outfits"][name]["blend"], []))
        for f in owner[name].values():
            if f in mine:
                home.setdefault(f, name)
    return home


def frames(outfit_dir: Path) -> list[str]:
    return sorted(p.name for p in outfit_dir.glob("*.png") if not p.stem.endswith("_id"))


def on_black(path: Path) -> Image.Image:
    im = Image.open(path).convert("RGBA")
    bg = Image.new("RGBA", im.size, (0, 0, 0, 255))
    bg.alpha_composite(im)
    return bg.convert("RGB")


class Pose:
    """The painted copy of a pose's plain pieces, and which of their pixels have paint (so later outfits only fill)."""

    def __init__(self, pose: str):
        self.pose = pose
        self.dir = PAINTED / pose
        if not (self.dir / "meta.json").exists():
            self.dir.mkdir(parents=True, exist_ok=True)
            for f in (PLAIN / pose).iterdir():
                if f.is_dir():
                    shutil.copytree(f, self.dir / f.name, dirs_exist_ok=True)
            shutil.copy(PLAIN / pose / "meta.json", self.dir / "meta.json")
        self.log_path = self.dir / "_detail.json"
        self.log = json.load(open(self.log_path)) if self.log_path.exists() else {"done": {}}

    def paint(self, folder: str, frame: str, colour: np.ndarray, where: np.ndarray, own: bool) -> int:
        """Put `colour` (h, w, 3) into a piece's frame where `where` is true and (unless it's the piece's own
        outfit) no paint is yet. Returns the pixels painted."""
        path = self.dir / folder / frame
        mpath = self.dir / folder / (frame[:-4] + "_m.png")
        im = np.asarray(Image.open(path).convert("RGBA")).copy()
        mask = np.asarray(Image.open(mpath)) > 0 if mpath.exists() else np.zeros(im.shape[:2], bool)
        sel = where & (im[..., 3] > 0)
        if not own:
            sel &= ~mask
        if not sel.any():
            return 0
        im[..., :3][sel] = colour[sel]
        Image.fromarray(im, "RGBA").save(path)
        Image.fromarray(((mask | sel) * 255).astype(np.uint8), "L").save(mpath)
        return int(sel.sum())

    def finish(self) -> int:
        """Edge pixels no outfit painted (a piece's soft rim, where the map gave the pixel to its neighbour) take
        the mean of their painted neighbours, two pixels deep, so a painted piece has no plain rim."""
        n = 0
        for mpath in self.dir.glob("*/*_m.png"):
            path = mpath.with_name(mpath.name[:-6] + ".png")
            im = np.asarray(Image.open(path).convert("RGBA")).copy()
            mask = np.asarray(Image.open(mpath)) > 0
            col = im[..., :3].astype(np.float32)
            for _ in range(2):
                todo = (im[..., 3] > 0) & ~mask
                if not todo.any():
                    break
                acc = np.zeros_like(col)
                cnt = np.zeros(mask.shape, np.float32)
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if dy or dx:
                            m = np.roll(np.roll(mask, dy, 0), dx, 1)
                            acc += np.roll(np.roll(col, dy, 0), dx, 1) * m[..., None]
                            cnt += m
                fill = todo & (cnt > 0)
                col[fill] = acc[fill] / cnt[fill][:, None]
                mask = mask | fill
                n += int(fill.sum())
            im[..., :3] = col.round().astype(np.uint8)
            Image.fromarray(im, "RGBA").save(path)
            Image.fromarray((mask * 255).astype(np.uint8), "L").save(mpath)
        return n

    def mark(self, outfit: str, how: dict) -> None:
        self.log["done"][outfit] = how
        self.log["finished"] = False
        json.dump(self.log, open(self.log_path, "w"), indent=1)


def poses_for(target: str) -> list[str]:
    all_poses = sorted(p.name for p in OUTFITS.iterdir() if (p / "outfits.json").exists()) if OUTFITS.exists() else []
    if target == "all":
        return all_poses
    return [p for p in all_poses if p == target or p.startswith(target + "_")]


def run_with_retries(comfy, graph, tries: int = 3):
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


def paint_frames(comfy, a, pose: str, outfit: str, fs: list[str], src: Path, portrait: bool) -> dict:
    """SDXL over the frames, a facing-and-animation at a time (same noise across them). {frame: painted image}."""
    out = {}
    groups = {}
    for f in fs:
        groups.setdefault("_".join(f.split("_")[:2]), []).append(f)
    strength = a.portrait_strength if portrait else a.strength
    for key, gfs in groups.items():
        pos, neg = prompt_for(pose, outfit, key.split("_")[0])
        for i in range(0, len(gfs), a.batch):
            chunk = gfs[i:i + a.batch]
            ups = [comfy.upload(on_black(src / f), f"{pose}_{outfit}_{f}") for f in chunk]
            graph = sg.graph_sdxl_batch(ups, pos, SEED, [], a.steps, prefix=f"skingen/dp_{pose}", denoise=strength,
                                        same_noise=True, controls=ups, cn_strength=a.control, cn_end=1.0, negative=neg)
            for f, img in zip(chunk, run_with_retries(comfy, graph)):
                out[f] = img
    return out


def cut_back(painted: Image.Image, id_path: Path) -> tuple[np.ndarray, np.ndarray]:
    """The painted frame at game size, and which piece each pixel shows (index into PIECE_IDS, -1: nothing)."""
    ids = np.asarray(Image.open(id_path).convert("RGBA"))
    h, w = ids.shape[:2]
    small = np.asarray(painted.convert("RGB").resize((w, h), Image.LANCZOS))
    k = np.rint(ids[..., 0] / 20.0).astype(int) - 1
    k[(ids[..., 3] == 0) | (k < 0) | (k >= len(PIECE_IDS))] = -1
    return small, k


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("target", help="a pose (reaver_1h, skin_006_reaver_2h_camp), a class or skin prefix, or all")
    ap.add_argument("--strength", type=float, default=0.30)
    ap.add_argument("--portrait-strength", type=float, default=0.55)
    ap.add_argument("--steps", type=int, default=24)
    ap.add_argument("--batch", type=int, default=4)
    ap.add_argument("--control", type=float, default=0.8)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--only", default="", help="outfits, comma-separated")
    a = ap.parse_args()
    if not sg.model_ready("sdxl"):
        sys.exit("SDXL isn't downloaded: run tools\\skins\\gen\\setup.bat -Sdxl")
    poses = poses_for(a.target)
    if not poses:
        sys.exit(f"No outfits for {a.target}: render them with art/blender/pieces.py --outfits")
    only = [x for x in a.only.split(",") if x]
    comfy = sg.Comfy([], log_path=TRIAL / "comfy_log.txt")
    TRIAL.mkdir(parents=True, exist_ok=True)
    t0, n_frames = time.time(), 0
    try:
        comfy.start()
        for pose in poses:
            plan = json.load(open(OUTFITS / pose / "outfits.json"))
            portrait = pose.endswith("_portrait")
            how = {"strength": a.portrait_strength if portrait else a.strength, "steps": a.steps, "control": a.control}
            owner, rendered = owners(plan, pose)
            home = home_of(plan, owner, rendered)
            target = Pose(pose) if a.apply else None
            names = order_of(plan)
            if not a.apply and not only:     # a trial: a bare head, its tier with the helm, and one weapon
                tiers = [n for n in names if not n.endswith("_bare")]
                names = names[:1] + tiers[:1] + [n for n in names if "_off_" not in n][-1:]
                names = list(dict.fromkeys(names))
            for outfit in names:
                if only and outfit not in only:
                    continue
                if target and target.log["done"].get(outfit) == how:
                    print(f"{pose}/{outfit}: already painted")
                    continue
                src = OUTFITS / pose / outfit
                fs = frames(src)
                if not a.apply:     # a trial: four frames of each facing's attack (or the portrait)
                    fs = [f for f in fs if "_attack_" in f or portrait][:: 3][:8] or fs[:4]
                t1 = time.time()
                painted = paint_frames(comfy, a, pose, outfit, fs, src, portrait)
                n_frames += len(painted)
                print(f"{pose}/{outfit}: {len(painted)} frames in {time.time() - t1:.0f} s "
                      f"({(time.time() - t1) / max(1, len(painted)):.1f} s a frame)", flush=True)
                if not a.apply:
                    sheet = Image.new("RGB", (len(fs) * 2 * 256, 256), (30, 26, 24))
                    for i, f in enumerate(fs):
                        sheet.paste(on_black(src / f).resize((256, 256)), (i * 512, 0))
                        sheet.paste(painted[f].resize((256, 256)), (i * 512 + 256, 0))
                    sheet.save(TRIAL / f"{pose}__{outfit}.png")
                    small_dir = TRIAL / pose / outfit
                    small_dir.mkdir(parents=True, exist_ok=True)
                    for f, img in painted.items():
                        img.save(small_dir / f)
                    continue
                for f, img in painted.items():
                    small, k = cut_back(img, src / (f[:-4] + "_id.png"))
                    for i, pid in enumerate(PIECE_IDS):
                        folder = owner[outfit].get(pid)
                        if folder:
                            target.paint(folder, f, small, k == i, home.get(folder) == outfit)
                target.mark(outfit, how)
            if target and all(target.log["done"].get(o) == how for o in plan["outfits"]) and not target.log.get("finished"):
                print(f"{pose}: filled {target.finish()} rim pixels", flush=True)
                target.log["finished"] = True
                json.dump(target.log, open(target.log_path, "w"), indent=1)
    finally:
        comfy.stop()
    print(f"Done: {n_frames} frames in {(time.time() - t0) / 60:.1f} min")


if __name__ == "__main__":
    main()
