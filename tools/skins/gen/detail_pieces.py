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

  detail_pieces.py reaver                            a trial: three outfits of each reaver pose (the whole attack seen
                                                     from the front-left, or the portrait), before and after side by
                                                     side and as a GIF at game size, timed: art/renders/detail_trial/
  detail_pieces.py reaver_1h --apply                 paint a pose into art/renders/pieces_painted/
  detail_pieces.py reaver_1h --apply --only=reaver_medium_bare,reaver_medium --anims=attack     a part of it
  detail_pieces.py all --apply                       every pose with outfits (base, skins, camp, portraits)
  detail_pieces.py portraits --apply                 every portrait pose (the game paints only portraits)
  --strength=0.3 (sprites)  --portrait-strength=0.7 (portraits: the D2 look, chosen 2026-12-14)  --steps=24  --batch=2
  detail_pieces.py reaver --sweep                    a trial at several strengths, step counts and ControlNet settings,
                                                     one row each, timed (sweep__*.png): to choose the settings
  --redo                                             start the poses over from the plain pieces (after a change of
                                                     strength or steps; a different setting is refused without it)
Stopping and resuming: run the same command again; frames already painted are skipped (_detail.json in each pose's
painted folder, saved after every batch). Then pack:  node tools/sprites/pack_pieces.mjs --src=art/renders/pieces_painted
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


D2_NEGATIVE = ("photorealistic, photo, modern game, highly detailed, intricate, sharp, clean, glossy, shiny, vibrant, "
               "saturated colours, cinematic lighting, " + sg.SDXL_NEGATIVE)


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
        # the look of Diablo II (2000): pre-rendered 3D Studio Max characters cut to a dark 256-colour palette
        "Diablo II pre-rendered 3D character from 1999, 3D Studio Max render, gritty, grimy, worn and dirty",
        "dark muted earthy colours, low saturation, dull metal, harsh light from the upper left, deep shadows",
        WHO.get(cls, cls), TIER[tier], look,
        "bare head" if outfit.endswith("_bare") else "",
        view,
        "pure black background",
    ] if x)
    return pos, avoid + D2_NEGATIVE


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
        self.log = json.load(open(self.log_path)) if self.log_path.exists() else {}
        self.log.setdefault("done", {})                       # {outfit: [frames painted]}

    def done(self, outfit: str) -> set:
        return set(self.log["done"].get(outfit, []))

    def save(self) -> None:
        tmp = self.log_path.with_suffix(".tmp")
        json.dump(self.log, open(tmp, "w"), indent=1)
        tmp.replace(self.log_path)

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

    def finish(self, frames: set) -> int:
        """Edge pixels no outfit painted (a piece's soft rim, where the map gave the pixel to its neighbour) take
        the mean of their painted neighbours, two pixels deep, so a painted piece has no plain rim. Only for the
        given frames (once each: run when every outfit has painted them)."""
        n = 0
        for mpath in self.dir.glob("*/*_m.png"):
            if mpath.name[:-6] + ".png" not in frames:
                continue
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

    def mark(self, outfit: str, frames: list[str]) -> None:
        self.log["done"][outfit] = sorted(self.done(outfit) | set(frames))
        self.save()


def poses_for(target: str) -> list[str]:
    all_poses = sorted(p.name for p in OUTFITS.iterdir() if (p / "outfits.json").exists()) if OUTFITS.exists() else []
    if target == "all":
        return all_poses
    if target == "portraits":
        return [p for p in all_poses if p.endswith("_portrait")]
    return [p for p in all_poses if p == target or p.startswith(target + "_")]


def look_of(folder: Path) -> str | None:
    """The look a render folder was made in (pieces.py stamps it: grit and faces), None for older renders."""
    f = folder / ".look"
    return f.read_text().strip() if f.exists() else None


def plain_look(pose: str) -> str | None:
    looks = {look_of(d) for d in (PLAIN / pose).iterdir() if d.is_dir()}
    return looks.pop() if len(looks) == 1 else None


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


def paint_frames(comfy, cfg: dict, pose: str, outfit: str, fs: list[str], src: Path, each=None) -> dict:
    """SDXL over the frames, a facing-and-animation at a time (same noise across them). {frame: painted image}.
    cfg: strength, steps, control (0: no ControlNet), batch. each(chunk dict): called after every batch (to cut
    it back and log it at once, so a stop loses little)."""
    out = {}
    groups = {}
    for f in fs:
        groups.setdefault("_".join(f.split("_")[:2]), []).append(f)
    for key, gfs in groups.items():
        pos, neg = prompt_for(pose, outfit, key.split("_")[0])
        for i in range(0, len(gfs), cfg["batch"]):
            chunk = gfs[i:i + cfg["batch"]]
            ups = [comfy.upload(on_black(src / f), f"{pose}_{outfit}_{f}") for f in chunk]
            graph = sg.graph_sdxl_batch(ups, pos, SEED, [], cfg["steps"], prefix=f"skingen/dp_{pose}",
                                        denoise=cfg["strength"], same_noise=True,
                                        controls=ups if cfg["control"] > 0 else None, cn_strength=cfg["control"],
                                        cn_end=1.0, negative=neg)
            got = dict(zip(chunk, run_with_retries(comfy, graph)))
            out.update(got)
            if each:
                each(got)
    return out


def cut_back(painted: Image.Image, id_path: Path) -> tuple[np.ndarray, np.ndarray]:
    """The painted frame at game size, and which piece each pixel shows (index into PIECE_IDS, -1: nothing)."""
    ids = np.asarray(Image.open(id_path).convert("RGBA"))
    h, w = ids.shape[:2]
    small = np.asarray(painted.convert("RGB").resize((w, h), Image.LANCZOS))
    k = np.rint(ids[..., 0] / 20.0).astype(int) - 1
    k[(ids[..., 3] == 0) | (k < 0) | (k >= len(PIECE_IDS))] = -1
    return small, k


def note(line: str) -> None:
    """Print, and keep in art/renders/detail_trial/timings.txt (for Claude to read)."""
    print(line, flush=True)
    TRIAL.mkdir(parents=True, exist_ok=True)
    with open(TRIAL / "timings.txt", "a", encoding="utf-8") as fh:
        fh.write(time.strftime("%Y-%m-%d %H:%M:%S  ") + line + "\n")


SWEEP_SPRITE = [(0.25, 24, 0.8), (0.35, 24, 0.8), (0.45, 24, 0.8), (0.35, 12, 0.8), (0.45, 12, 0.8), (0.35, 24, 0.0),
                (0.45, 12, 0.0)]
SWEEP_PORTRAIT = [(0.50, 24, 0.8), (0.60, 24, 0.8), (0.70, 24, 0.8), (0.60, 24, 0.6), (0.70, 24, 0.6), (0.60, 12, 0.8),
                  (0.70, 12, 0.8)]


def sweep(comfy, a, pose: str, outfit: str, fs: list[str], src: Path, portrait: bool) -> None:
    """The same frames at several settings (strength, steps, ControlNet), one row each, timed: a sheet in
    art/renders/detail_trial/sweep__<pose>__<outfit>.png, to choose the settings for the full run."""
    from PIL import ImageDraw
    fs = fs[:1] if portrait else fs[3:7]
    rows = [("plain", None, None)]
    for strength, steps, control in (SWEEP_PORTRAIT if portrait else SWEEP_SPRITE):
        cfg = {"strength": strength, "steps": steps, "control": control, "batch": a.batch}
        t1 = time.time()
        got = paint_frames(comfy, cfg, pose, outfit, fs, src)
        per = (time.time() - t1) / max(1, len(got))
        label = f"strength {strength}  steps {steps}  control {control}:  {per:.1f} s a frame"
        note(f"sweep {pose}/{outfit}: {label}")
        rows.append((label, got, per))
    size = 384
    sheet = Image.new("RGB", (len(fs) * size, len(rows) * (size + 24)), (20, 18, 16))
    d = ImageDraw.Draw(sheet)
    for r, (label, got, _) in enumerate(rows):
        y = r * (size + 24)
        d.text((6, y + 5), label, fill=(235, 215, 170))
        for c, f in enumerate(fs):
            im = on_black(src / f) if got is None else got[f]
            sheet.paste(im.resize((size, size), Image.LANCZOS), (c * size, y + 24))
            # and as the game shows it: game size (x2 here), in the corner
            cell = Image.open(src / (f[:-4] + "_id.png")).size
            if portrait:                     # shown at 128 px in the game
                small = im.resize((128, 128), Image.LANCZOS)
            else:
                small = im.resize(cell, Image.LANCZOS).resize((cell[0] * 2, cell[1] * 2), Image.NEAREST)
            sheet.paste(small, (c * size + size - small.width, y + 24 + size - small.height))
    sheet.save(TRIAL / f"sweep__{pose}__{outfit}.png")


def trial_output(pose: str, outfit: str, fs: list[str], src: Path, painted: dict) -> None:
    """Side by side, plain and painted: a sheet at the painted size, and an animated GIF at game size (x3), to
    judge detail and flicker."""
    sheet = Image.new("RGB", (min(len(fs), 6) * 2 * 256, 256 * ((len(fs) + 5) // 6)), (30, 26, 24))
    for i, f in enumerate(fs):
        x, y = (i % 6) * 512, (i // 6) * 256
        sheet.paste(on_black(src / f).resize((256, 256)), (x, y))
        sheet.paste(painted[f].resize((256, 256)), (x + 256, y))
    sheet.save(TRIAL / f"{pose}__{outfit}.png")
    gif = []
    for f in fs:
        ids = Image.open(src / (f[:-4] + "_id.png"))
        cell = ids.size
        plain = Image.open(src / f).convert("RGBA")
        alpha = plain.getchannel("A").resize(cell, Image.LANCZOS)
        a_small = plain.resize(cell, Image.LANCZOS)
        p_small = painted[f].convert("RGB").resize(cell, Image.LANCZOS).convert("RGBA")
        p_small.putalpha(alpha)
        frame = Image.new("RGBA", (cell[0] * 2, cell[1]), (40, 34, 30, 255))
        frame.alpha_composite(a_small, (0, 0))
        frame.alpha_composite(p_small, (cell[0], 0))
        gif.append(frame.convert("RGB").resize((cell[0] * 6, cell[1] * 3), Image.NEAREST))
    gif[0].save(TRIAL / f"{pose}__{outfit}.gif", save_all=True, append_images=gif[1:], duration=110, loop=0)
    small_dir = TRIAL / pose / outfit
    small_dir.mkdir(parents=True, exist_ok=True)
    for f, img in painted.items():
        img.save(small_dir / f)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("target", help="a pose (reaver_1h, skin_006_reaver_2h_camp), a class or skin prefix, or all")
    ap.add_argument("--strength", type=float, default=0.30)
    ap.add_argument("--portrait-strength", type=float, default=0.70)
    ap.add_argument("--steps", type=int, default=24)
    ap.add_argument("--batch", type=int, default=2, help="frames painted together (2 fits 8 GB of video memory)")
    ap.add_argument("--control", type=float, default=0.8)
    ap.add_argument("--apply", action="store_true", help="paint into art/renders/pieces_painted (else a trial)")
    ap.add_argument("--redo", action="store_true", help="with --apply: start the poses over from the plain pieces")
    ap.add_argument("--only", default="", help="outfits, comma-separated")
    ap.add_argument("--anims", default="", help="only these animations, comma-separated (e.g. attack)")
    ap.add_argument("--sweep", action="store_true", help="a trial at several settings side by side, timed")
    a = ap.parse_args()
    if not sg.model_ready("sdxl"):
        sys.exit("SDXL isn't downloaded: run tools\\skins\\gen\\setup.bat -Sdxl")
    poses = poses_for(a.target)
    if not poses:
        sys.exit(f"No outfits for {a.target}: render them with tools\\skins\\gen\\render_outfits.bat")
    only = [x for x in a.only.split(",") if x]
    anims = [x for x in a.anims.split(",") if x]
    if a.apply:
        missing = [p for p in poses if not (PLAIN / p / "meta.json").exists()]
        if missing:
            sys.exit(f"The plain pieces aren't here for: {', '.join(missing)} (art/renders/pieces/<pose>/): "
                     "the paint is cut back into them. Ask Claude to copy them over.")
        # the pieces and the outfits must be rendered in the same look (grit, faces), or the paint won't fit them
        for p in poses:
            pl = plain_look(p)
            if pl is None:
                sys.exit(f"{p}: the plain pieces aren't all rendered in one look yet: finish render_pieces.bat first")
            stale = [d.name for d in (OUTFITS / p).iterdir() if d.is_dir() and look_of(d) != pl]
            if stale:
                sys.exit(f"{p}: outfits {', '.join(stale[:4])} aren't rendered in the pieces' look ({pl}): "
                         "run render_outfits.bat again first")
    comfy = sg.Comfy([], log_path=TRIAL / "comfy_log.txt")
    TRIAL.mkdir(parents=True, exist_ok=True)
    t0, n_frames = time.time(), 0
    try:
        comfy.start()
        for pose in poses:
            plan = json.load(open(OUTFITS / pose / "outfits.json"))
            portrait = pose.endswith("_portrait")
            how = {"strength": a.portrait_strength if portrait else a.strength, "steps": a.steps, "control": a.control,
                   "look": plain_look(pose) if a.apply else None}
            owner, rendered = owners(plan, pose)
            home = home_of(plan, owner, rendered)
            target = None
            if a.apply:
                if a.redo:
                    shutil.rmtree(PAINTED / pose, ignore_errors=True)
                if (PAINTED / pose).exists() and {look_of(d) for d in (PAINTED / pose).iterdir() if d.is_dir()} != {how["look"]}:
                    # the painted copy was made from pieces in another look (rendered again since): start it over
                    print(f"{pose}: the pieces were re-rendered since it was painted: starting it over", flush=True)
                    shutil.rmtree(PAINTED / pose, ignore_errors=True)
                target = Pose(pose)
                if target.log.setdefault("how", how) != how:
                    sys.exit(f"{pose} was painted with {target.log['how']}, not {how}: add --redo to start it over")
            names = order_of(plan)
            if not a.apply and not only:     # a trial: the medium tier bare-headed and helmed, and one weapon
                mid = [n for n in names if "_medium" in n] or names
                bare = [n for n in mid if n.endswith("_bare")][:1]
                tier = [n for n in mid if n + "_bare" in names][:1]
                weapon = [n for n in mid if n not in bare + tier and "_off_" not in n][-1:]
                names = list(dict.fromkeys(bare + tier + weapon)) or names[:3]
                if a.sweep:                  # one outfit: bare-headed for a portrait (the face), else with the helm
                    names = (bare if portrait else tier) or names[:1]
            painted_now = set()
            for outfit in names:
                if only and outfit not in only:
                    continue
                src = OUTFITS / pose / outfit
                fs = [f for f in frames(src) if not anims or f.split("_")[1] in anims]
                if not a.apply and not portrait:   # a trial: one facing's whole attack, frame after frame
                    fs = [f for f in fs if f.startswith("dl_attack_")] or [f for f in fs if f.startswith("dl_")][:10]
                if target:
                    fs = [f for f in fs if f not in target.done(outfit)]
                    if not fs:
                        print(f"{pose}/{outfit}: already painted")
                        continue
                t1 = time.time()

                def cut(chunk, outfit=outfit, src=src):
                    for f, img in chunk.items():
                        small, k = cut_back(img, src / (f[:-4] + "_id.png"))
                        for i, pid in enumerate(PIECE_IDS):
                            folder = owner[outfit].get(pid)
                            if folder:
                                target.paint(folder, f, small, k == i, home.get(folder) == outfit)
                    target.mark(outfit, list(chunk))

                cfg = {**how, "batch": a.batch}
                if a.sweep and not a.apply:
                    sweep(comfy, a, pose, outfit, fs, src, portrait)
                    continue
                painted = paint_frames(comfy, cfg, pose, outfit, fs, src, each=cut if target else None)
                painted_now |= set(painted)
                n_frames += len(painted)
                note(f"{pose}/{outfit}: {len(painted)} frames in {time.time() - t1:.0f} s "
                     f"({(time.time() - t1) / max(1, len(painted)):.1f} s a frame) at {how}")
                if not a.apply:
                    trial_output(pose, outfit, fs, src, painted)
            if target and painted_now:
                # rims of the frames every outfit has painted now
                complete = {f for f in painted_now
                            if all(f in target.done(o) or not (OUTFITS / pose / o / f).exists() for o in plan["outfits"])}
                if complete:
                    print(f"{pose}: filled {target.finish(complete)} rim pixels", flush=True)
            if target and all(set(frames(OUTFITS / pose / o)) <= target.done(o) for o in plan["outfits"]
                              if (OUTFITS / pose / o).is_dir()):
                (target.dir / ".painted").write_text(json.dumps(how) + "\n")   # every frame of every outfit painted
    finally:
        comfy.stop()
    note(f"Done {a.target}: {n_frames} frames in {(time.time() - t0) / 60:.1f} min")


if __name__ == "__main__":
    main()
