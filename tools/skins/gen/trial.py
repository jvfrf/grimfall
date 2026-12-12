"""
Skin generator trial: which model and settings work on this PC, and how fast.

Renders a few sheets of one skin (the Bloodforged Reaver by default) several ways, guards and scores
every render, times it, and writes a side-by-side page: art/skins/_trial/report.html.

    run_trial.bat                    (or: <skin_gen>\\venv\\Scripts\\python.exe tools\\skins\\gen\\trial.py)
    ... trial.py --only k2_whole     only the jobs whose id starts with this
    ... trial.py --fresh             forget earlier results and render everything again
    ... trial.py --skip-fp32         leave out the slow full-precision comparison

Finished jobs are kept in results.json, so a stopped trial picks up where it left off.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
import traceback
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import skingen as sg  # noqa: E402

OUT = sg.SKINS_DIR / "_trial"
SEED = 1001


def plan(skin: str) -> list[dict]:
    sheets = sg.sheets_of(skin)

    def pick(*want: str) -> str:
        for w in want:
            name = f"{skin}_{w}"
            if name in sheets:
                return name
        return sheets[0]

    cls = sg.skin_data(skin)["class"]
    anchor = pick(f"{cls}_medium")
    other = pick(f"{cls}_heavy_great_axe", f"{cls}_heavy_dagger", f"{cls}_heavy")
    camp = pick(f"{cls}_light_camp", f"{cls}_medium_camp")
    jobs = [
        # FLUX.2 [klein] 4B, the bulk renderer
        dict(id=f"k2_whole__{anchor}", model="klein2", sheet=anchor, mode="whole", steps=4, label="FLUX.2 klein 4B, whole sheet, 4 steps"),
        dict(id=f"k2_whole__{other}", model="klein2", sheet=other, mode="whole", steps=4, label="FLUX.2 klein 4B, whole sheet"),
        dict(id=f"k2_whole__{camp}", model="klein2", sheet=camp, mode="whole", steps=4, label="FLUX.2 klein 4B, whole sheet"),
        dict(id=f"k2_8steps__{anchor}", model="klein2", sheet=anchor, mode="whole", steps=8, label="FLUX.2 klein 4B, whole sheet, 8 steps"),
        dict(id=f"k2_tiles__{anchor}", model="klein2", sheet=anchor, mode="tiles", steps=4, label="FLUX.2 klein 4B, quarters at 2x"),
        # FLUX.2 [klein] 4B matching the anchor
        dict(id=f"k2_anchor__{other}", model="klein2", sheet=other, mode="whole", steps=4, anchor=anchor, label="FLUX.2 klein 4B + anchor"),
        dict(id=f"k2_anchor__{camp}", model="klein2", sheet=camp, mode="whole", steps=4, anchor=anchor, label="FLUX.2 klein 4B + anchor"),
        # FLUX 3 Image Klein (optional download)
        dict(id=f"k3_whole__{anchor}", model="klein3", sheet=anchor, mode="whole", steps=16, label="FLUX 3 Image Klein, whole sheet"),
        dict(id=f"k3_anchor__{other}", model="klein3", sheet=other, mode="whole", steps=16, anchor=anchor, label="FLUX 3 Image Klein + anchor"),
        # round 2: frame groups scaled up (camp-sized figures), with one big figure from the camp render as the look reference
        dict(id=f"k2_frames12__{anchor}", model="klein2", sheet=anchor, mode="frames", group=12, target=300, steps=4, label="FLUX.2 klein, groups of 12, figures ~300 px"),
        dict(id=f"k2_frames12_card__{anchor}", model="klein2", sheet=anchor, mode="frames", group=12, target=300, steps=4, card=camp, label="FLUX.2 klein, groups of 12, ~300 px + look card"),
        dict(id=f"k2_frames6_card__{anchor}", model="klein2", sheet=anchor, mode="frames", group=6, target=420, steps=4, card=camp, label="FLUX.2 klein, groups of 6, ~420 px + look card"),
        dict(id=f"k2_frames12_card__{other}", model="klein2", sheet=other, mode="frames", group=12, target=300, steps=4, card=camp, label="FLUX.2 klein, groups of 12, ~300 px + look card"),
        # round 3: image-to-image (start from the frames themselves, part-noised): poses and positions stay, the look is repainted
        dict(id=f"k2_i2i50_card__{anchor}", model="klein2", sheet=anchor, mode="frames", group=12, target=300, steps=8, denoise=0.5, card=camp, label="FLUX.2 klein img2img 50%, groups of 12 + look card"),
        dict(id=f"k2_i2i65_card__{anchor}", model="klein2", sheet=anchor, mode="frames", group=12, target=300, steps=8, denoise=0.65, card=camp, label="FLUX.2 klein img2img 65%, groups of 12 + look card"),
        dict(id=f"k2_i2i80_card__{anchor}", model="klein2", sheet=anchor, mode="frames", group=12, target=300, steps=8, denoise=0.8, card=camp, label="FLUX.2 klein img2img 80%, groups of 12 + look card"),
        dict(id=f"k2_i2i65__{anchor}", model="klein2", sheet=anchor, mode="frames", group=12, target=300, steps=8, denoise=0.65, label="FLUX.2 klein img2img 65%, groups of 12, no card"),
        dict(id=f"k2_i2i65_card__{other}", model="klein2", sheet=other, mode="frames", group=12, target=300, steps=8, denoise=0.65, card=camp, label="FLUX.2 klein img2img 65%, groups of 12 + look card"),
        # round 4: the frames are only the starting point; the look card is the only reference
        dict(id=f"k2_style70__{anchor}", model="klein2", sheet=anchor, mode="frames", group=12, target=300, steps=8, denoise=0.7, card="match", cardonly=True, label="FLUX.2 klein, start from frames 70%, card only"),
        dict(id=f"k2_style85__{anchor}", model="klein2", sheet=anchor, mode="frames", group=12, target=300, steps=8, denoise=0.85, card="match", cardonly=True, label="FLUX.2 klein, start from frames 85%, card only"),
        dict(id=f"k2_style95__{anchor}", model="klein2", sheet=anchor, mode="frames", group=12, target=300, steps=8, denoise=0.95, card="match", cardonly=True, label="FLUX.2 klein, start from frames 95%, card only"),
        dict(id=f"k2_style85__{other}", model="klein2", sheet=other, mode="frames", group=12, target=300, steps=8, denoise=0.85, card="match", cardonly=True, label="FLUX.2 klein, start from frames 85%, card only"),
        # round 5: as round 4, but the frames are first pre-coloured from the matching camp render (a colour match that
        # keeps their shading), so every frame starts from the same answer (dark armour, not bare skin)
        dict(id=f"k2_pre60__{anchor}", model="klein2", sheet=anchor, mode="frames", group=12, target=300, steps=8, denoise=0.6, card="match", cardonly=True, precolour=True, label="FLUX.2 klein, pre-coloured, 60%, card only"),
        dict(id=f"k2_pre70__{anchor}", model="klein2", sheet=anchor, mode="frames", group=12, target=300, steps=8, denoise=0.7, card="match", cardonly=True, precolour=True, label="FLUX.2 klein, pre-coloured, 70%, card only"),
        dict(id=f"k2_pre78__{anchor}", model="klein2", sheet=anchor, mode="frames", group=12, target=300, steps=8, denoise=0.78, card="match", cardonly=True, precolour=True, label="FLUX.2 klein, pre-coloured, 78%, card only"),
        dict(id=f"k2_pre70__{other}", model="klein2", sheet=other, mode="frames", group=12, target=300, steps=8, denoise=0.7, card="match", cardonly=True, precolour=True, label="FLUX.2 klein, pre-coloured, 70%, card only"),
        # round 6: as round 5, plus the same noise patch in every frame slot (our SkinGenTiledNoise node)
        dict(id=f"k2_same70__{anchor}", model="klein2", sheet=anchor, mode="frames", group=12, target=300, steps=10, denoise=0.7, card="match", cardonly=True, precolour="facing", tiled=True, label="FLUX.2 klein, pre-coloured per facing, 70%, same noise per frame"),
        dict(id=f"k2_same78__{anchor}", model="klein2", sheet=anchor, mode="frames", group=12, target=300, steps=10, denoise=0.78, card="match", cardonly=True, precolour="facing", tiled=True, label="FLUX.2 klein, pre-coloured per facing, 78%, same noise per frame"),
        dict(id=f"k2_same70__{other}", model="klein2", sheet=other, mode="frames", group=12, target=300, steps=10, denoise=0.7, card="match", cardonly=True, precolour="facing", tiled=True, label="FLUX.2 klein, pre-coloured per facing, 70%, same noise per frame"),
        # round 7: each frame its own picture in a batch (a grid with one noise breaks FLUX.2), every frame of every group
        # starting from the same noise; pre-coloured per facing, card only
        dict(id=f"k2_batch60__{anchor}", model="klein2", sheet=anchor, mode="batch", group=8, target=380, steps=10, denoise=0.6, card="match", cardonly=True, card_h=480, precolour="facing", same_noise=True, label="FLUX.2 klein, batch, same noise, 60%"),
        dict(id=f"k2_batch70__{anchor}", model="klein2", sheet=anchor, mode="batch", group=8, target=380, steps=10, denoise=0.7, card="match", cardonly=True, card_h=480, precolour="facing", same_noise=True, label="FLUX.2 klein, batch, same noise, 70%"),
        dict(id=f"k2_batchrand70__{anchor}", model="klein2", sheet=anchor, mode="batch", group=8, target=380, steps=10, denoise=0.7, card="match", cardonly=True, card_h=480, precolour="facing", same_noise=False, label="FLUX.2 klein, batch, random noise, 70%"),
        dict(id=f"k2_batch70__{other}", model="klein2", sheet=other, mode="batch", group=8, target=380, steps=10, denoise=0.7, card="match", cardonly=True, card_h=480, precolour="facing", same_noise=True, label="FLUX.2 klein, batch, same noise, 70%"),
        # round 8: SDXL with the pose pinned by ControlNet (canny edges of the original frames) and the look from the camp
        # render through IP-Adapter (style transfer); start either from the pre-coloured frames or from the skin's
        # Blender render (art/skins/_trial/blender__<sheet>.png: the look recipe, painted over by SDXL)
        dict(id=f"sd_pre75__{anchor}", model="sdxl", sheet=anchor, mode="batch", group=4, target=640, steps=24, denoise=0.75, card="match", cardonly=True, card_h=512, precolour="facing", same_noise=True, label="SDXL + ControlNet + IP-Adapter, pre-coloured, 75%"),
        dict(id=f"sd_blend45__{anchor}", model="sdxl", sheet=anchor, mode="batch", group=4, target=640, steps=24, denoise=0.45, card="match", cardonly=True, card_h=512, precolour="blender", same_noise=True, label="SDXL over the Blender recipe, 45%"),
        dict(id=f"sd_blend60__{anchor}", model="sdxl", sheet=anchor, mode="batch", group=4, target=640, steps=24, denoise=0.6, card="match", cardonly=True, card_h=512, precolour="blender", same_noise=True, label="SDXL over the Blender recipe, 60%"),
        dict(id=f"sd_blend45__{other}", model="sdxl", sheet=other, mode="batch", group=4, target=640, steps=24, denoise=0.45, card="match", cardonly=True, card_h=512, precolour="blender", same_noise=True, label="SDXL over the Blender recipe, 45%"),
        # precision: the same render in full fp32 (ComfyUI restarted with --force-fp32)
        dict(id=f"k2_fp32__{anchor}", model="klein2", sheet=anchor, mode="whole", steps=4, server="fp32", label="FLUX.2 klein 4B, forced fp32"),
    ]
    for j in jobs:
        j.setdefault("server", "default")
        j.setdefault("anchor", None)
        j.setdefault("card", None)
        j.setdefault("denoise", 1.0)
        j.setdefault("cardonly", False)
        j.setdefault("precolour", False)
        j.setdefault("tiled", False)
        j.setdefault("same_noise", False)
        j.setdefault("card_h", 640)
        j["skin"] = skin
    return jobs


def anchor_image(results: dict, skin: str, sheet: str) -> tuple[Image.Image | None, str | None]:
    """The finished FLUX.2 render of the anchor sheet."""
    for jid in (f"k2_whole__{sheet}",):
        r = results.get(jid)
        if r and not r.get("error") and (OUT / f"{jid}.png").exists():
            return Image.open(OUT / f"{jid}.png").convert("RGB"), jid
    return None, None


def render(comfy: sg.Comfy, job: dict, results: dict) -> dict:
    skin, sheet = job["skin"], job["sheet"]
    original = Image.open(sg.skin_folder(skin) / f"{sheet}.png").convert("RGB")
    layout = sg.layout_of(sheet)
    refs, ref_from = [], None
    if job["anchor"]:
        img, ref_from = anchor_image(results, skin, job["anchor"])
        if img is None:
            raise RuntimeError("no anchor render to use yet")
        refs = [comfy.upload(img, f"anchor_{job['anchor']}.png")]
    if job["card"]:
        camp = f"{sheet}_camp" if job["card"] == "match" else job["card"]
        src = OUT / f"k2_whole__{camp}.png"
        if not src.exists():  # render the matching camp sheet first (whole sheet: the mode that works for big figures)
            print(f"      rendering the camp sheet {camp} for the look card ...", flush=True)
            cj = dict(id=f"k2_whole__{camp}", model="klein2", sheet=camp, mode="whole", steps=4, skin=skin,
                      anchor=None, card=None, denoise=1.0, cardonly=False, precolour=False, tiled=False, same_noise=False, server="default", label="FLUX.2 klein 4B, whole sheet")
            results[cj["id"]] = render(comfy, cj, results)
        camp_render = Image.open(src).convert("RGB")
        card = sg.card_from(camp_render, sg.layout_of(camp), height=job["card_h"])
        card.save(OUT / f"card__{camp}.png")
        refs = [comfy.upload(card, f"card_{camp}.png")]
        ref_from = f"card from k2_whole__{camp}"
    prompt = (sg.look_prompt(skin, sheet, single=job["mode"] == "batch") if job["cardonly"]
              else sg.edit_prompt(job["model"], skin, sheet, anchored=bool(refs), frames=job["mode"] == "frames"))
    build = sg.GRAPHS.get(job["model"])
    seconds, peak = 0.0, 0.0
    if job["mode"] == "whole":
        name = comfy.upload(original, f"{sheet}.png")
        imgs, stats = comfy.run(build(name, prompt, SEED, refs, job["steps"], prefix=f"skingen/{job['id']}"))
        raw = imgs[0]
        seconds, peak = stats["seconds"], stats["peak_vram_gb"]
    elif job["mode"] == "batch":  # each frame its own picture, a group per batch
        raw = Image.new("RGB", original.size, (0, 0, 0))
        if job["precolour"] == "blender":  # the skin's own Blender render, in the kit layout
            src = OUT / f"blender__{sheet}.png"
            if not src.exists():
                raise RuntimeError(f"no Blender render {src.name} to start from")
            start = Image.open(src).convert("RGB")
        else:
            start = sg.colour_match_by_facing(original, layout, camp_render) if job["precolour"] == "facing" else (
                sg.colour_match(original, camp_render) if job["precolour"] else original)
        box = sg.figure_box(start, layout, list(range(len(layout["cells"]))))  # one size for every frame of the sheet
        for k, cells in enumerate(sg.frame_groups(layout, job["group"])):
            pics, packing = sg.pack_frames_batch(start, layout, cells, job["target"], box=box)
            if k == 0:
                pics[0].save(OUT / f"{job['id']}_frame0_in.png")
            names = [comfy.upload(p, f"{sheet}_g{k}_{n}.png") for n, p in enumerate(pics)]
            seed = SEED if job["same_noise"] else SEED + k  # same noise across groups too, when asked
            if job["model"] == "sdxl":  # the original frames, packed the same way, pin the outline through ControlNet
                ctrl, _ = sg.pack_frames_batch(original, layout, cells, job["target"], box=box)
                controls = [comfy.upload(p, f"{sheet}_c{k}_{n}.png") for n, p in enumerate(ctrl)]
                imgs, stats = comfy.run(sg.graph_sdxl_batch(names, prompt, seed, refs, job["steps"], prefix=f"skingen/{job['id']}_g{k}",
                                                            denoise=job["denoise"], same_noise=job["same_noise"], controls=controls,
                                                            negative=sg.SDXL_NEGATIVE))
            else:
                imgs, stats = comfy.run(sg.graph_klein2_batch(names, prompt, seed, refs, job["steps"], prefix=f"skingen/{job['id']}_g{k}",
                                                              denoise=job["denoise"], same_noise=job["same_noise"]))
            if len(imgs) != len(pics):
                raise RuntimeError(f"expected {len(pics)} frames back, got {len(imgs)}")
            if k == 0:
                imgs[0].save(OUT / f"{job['id']}_frame0_out.png")
            sg.unpack_frames_batch(imgs, raw, layout, packing)
            seconds += stats["seconds"]
            peak = max(peak, stats["peak_vram_gb"])
            print(f"      group {k + 1}: {len(cells)} frames at {packing['scale']}x, {pics[0].width}x{pics[0].height} each, {stats['seconds']} s", flush=True)
    elif job["mode"] == "frames":  # groups of frames of one facing, scaled up, rendered, shrunk back
        raw = Image.new("RGB", original.size, (0, 0, 0))
        start = original
        if job["precolour"] == "facing":
            start = sg.colour_match_by_facing(original, layout, camp_render)
            start.save(OUT / f"{job['id']}_precoloured.png")
        elif job["precolour"]:
            start = sg.colour_match(original, camp_render)
            start.save(OUT / f"{job['id']}_precoloured.png")
        for k, cells in enumerate(sg.frame_groups(layout, job["group"])):
            packed, packing = sg.pack_frames(start, layout, cells, job["target"])
            if k == 0:
                packed.save(OUT / f"{job['id']}_group0_in.png")
            name = comfy.upload(packed, f"{sheet}_g{k}.png")
            imgs, stats = comfy.run(build(name, prompt, SEED + k, refs, job["steps"], prefix=f"skingen/{job['id']}_g{k}", denoise=job["denoise"],
                                           **({"source_as_ref": False} if job["cardonly"] else {}),
                                           **({"tiled_noise": packing["noise"]} if job["tiled"] else {})))
            if k == 0:
                imgs[0].save(OUT / f"{job['id']}_group0_out.png")
            sg.unpack_frames(imgs[0], raw, layout, packing)
            seconds += stats["seconds"]
            peak = max(peak, stats["peak_vram_gb"])
            print(f"      group {k + 1}: {len(cells)} frames at {packing['scale']}x, {packed.width}x{packed.height}, {stats['seconds']} s", flush=True)
    else:  # quarters: cut along the gaps between frames, render each at 2x, put them back
        raw = Image.new("RGB", original.size, (0, 0, 0))
        for k, box in enumerate(sg.tile_boxes(layout)):
            tile = original.crop(box)
            w, h = tile.size
            big = sg.pad16(tile.resize((w * 2, h * 2), Image.NEAREST))
            name = comfy.upload(big, f"{sheet}_t{k}.png")
            imgs, stats = comfy.run(build(name, prompt, SEED + k, refs, job["steps"], prefix=f"skingen/{job['id']}_t{k}"))
            back = imgs[0].crop((0, 0, w * 2, h * 2)).resize((w, h), Image.LANCZOS)
            raw.paste(back, box[:2])
            seconds += stats["seconds"]
            peak = max(peak, stats["peak_vram_gb"])
    raw.save(OUT / f"{job['id']}_raw.png")
    locked = sg.lock_to_outline(raw, original, radius=2)
    locked.save(OUT / f"{job['id']}.png")
    sc = sg.score(raw, original, layout, sg.skin_data(skin).get("palette", []))
    sc["consistency"] = sg.consistency(locked, layout)["mean"]
    sc["consistency_original"] = sg.consistency(original, layout)["mean"]
    zoom(locked, layout).save(OUT / "zoom" / f"{job['id']}.png")
    return {"seconds": round(seconds, 1), "peak_vram_gb": peak, "anchor_from": ref_from, "prompt": prompt,
            **{k: v for k, v in sc.items() if k != "cells"}, "cells": sc["cells"]}


def zoom(img: Image.Image, layout: dict) -> Image.Image:
    """The first four idle frames facing the viewer, at 3x, for judging detail."""
    cells = layout["cells"]
    facings = list(dict.fromkeys(c.get("facing") for c in cells))
    front = [c for c in cells if c.get("facing") == facings[-1] and c.get("anim") == "idle"][:4] or cells[:4]
    s = layout["size"]
    x0, y0 = min(c["x"] for c in front), min(c["y"] for c in front)
    x1, y1 = max(c["x"] for c in front) + s, max(c["y"] for c in front) + s
    crop = img.crop((x0, y0, x1, y1))
    return crop.resize((crop.width * 3, crop.height * 3), Image.NEAREST)


def precision_notes(log: Path) -> list[str]:
    if not log.exists():
        return []
    lines = log.read_text("utf-8", "replace").splitlines()
    keep = [l.strip() for l in lines if re.search(r"model weight dtype|manual cast|Device:|pytorch version|Total VRAM|loaded completely|loaded partially", l)]
    return list(dict.fromkeys(keep))[-20:]


def report(jobs: list[dict], results: dict, meta: dict) -> None:
    def esc(s) -> str:
        return html.escape(str(s))

    def cell(r: dict | None) -> str:
        if not r:
            return "<td colspan=9 class=muted>not run</td>"
        if r.get("error"):
            return f"<td colspan=9 class=err>{esc(r['error'])[:400]}</td>"
        pg = r.get("palette_gain")
        cons = f"{r['consistency']} (orig {r['consistency_original']})" if r.get("consistency") is not None else ""
        return (f"<td>{r['seconds']}</td><td>{r['peak_vram_gb']}</td><td>{cons}</td><td>{r['iou']}</td><td>{r['edge']}</td>"
                f"<td>{r['change']}</td><td>{'' if pg is None else pg}</td><td>{len(r['flagged'])}</td>"
                f"<td>{'BLANK' if r.get('blank') else ''}</td>")

    rows = "".join(f"<tr><td>{esc(j['label'])}</td><td>{esc(j['sheet'])}</td>{cell(results.get(j['id']))}</tr>" for j in jobs)
    by_sheet: dict[str, list[dict]] = {}
    for j in jobs:
        by_sheet.setdefault(j["sheet"], []).append(j)
    sections = []
    for sheet, js in by_sheet.items():
        skin = js[0]["skin"]
        orig_zoom = OUT / "zoom" / f"original__{sheet}.png"
        if not orig_zoom.exists():
            zoom(Image.open(sg.skin_folder(skin) / f"{sheet}.png").convert("RGB"), sg.layout_of(sheet)).save(orig_zoom)
        cards = [f"<figure><a href='../{sg.skin_folder(skin).name}/{sheet}.png'><img src='zoom/original__{sheet}.png'></a><figcaption>Original</figcaption></figure>"]
        for j in js:
            r = results.get(j["id"])
            if r and not r.get("error"):
                cards.append(f"<figure><a href='{j['id']}.png'><img src='zoom/{j['id']}.png'></a>"
                             f"<figcaption>{esc(j['label'])}<br>{r['seconds']} s · outline {r['iou']} · edges {r['edge']}"
                             f"{' · anchor: ' + esc(r['anchor_from']) if r.get('anchor_from') else ''}"
                             f" · <a href='{j['id']}_raw.png'>raw</a></figcaption></figure>")
        sections.append(f"<h2>{esc(sheet)}</h2><div class=cards>{''.join(cards)}</div>")
    k2 = [r["seconds"] for j, r in ((j, results.get(j["id"])) for j in jobs)
          if r and not r.get("error") and j["model"] == "klein2" and j["mode"] == "whole" and j["server"] == "default"]
    fr = [(r["seconds"], j) for j, r in ((j, results.get(j["id"])) for j in jobs)
          if r and not r.get("error") and j["model"] == "klein2" and j["mode"] == "frames" and j.get("card") and j["denoise"] < 1]
    est = ""
    if fr:
        est += "".join(f"<p>{html.escape(j['label'])}: <b>{sec:.0f} s per sheet</b>; all 594 sheets once: about <b>{594 * sec / 3600:.0f} hours</b>.</p>" for sec, j in fr)
    if k2:
        per = sum(k2) / len(k2)
        est += (f"<p>FLUX.2 klein, whole sheet: <b>{per:.0f} s per sheet</b> on average. All 594 sheets with 2 takes each "
               f"would take about <b>{594 * 2 * per / 3600:.1f} hours</b> of rendering.</p>")
    notes = "".join(f"<li><code>{esc(n)}</code></li>" for n in meta.get("precision", []))
    page = f"""<!DOCTYPE html><html><head><meta charset=utf-8><title>Skin generator trial</title><style>
body{{background:#14110e;color:#e4d8c0;font:14px/1.45 system-ui,sans-serif;margin:24px}}
h1,h2{{font-family:Georgia,serif;color:#e8c060;font-weight:normal}} a{{color:#d9b56a}}
table{{border-collapse:collapse;margin:12px 0}} td,th{{border:1px solid #3a2e22;padding:4px 8px;text-align:left}}
th{{color:#e8c060;font-weight:normal}} .err{{color:#e08a6a}} .muted{{color:#887a66}}
.cards{{display:flex;flex-wrap:wrap;gap:14px}} figure{{margin:0;background:#0b0907;border:1px solid #3a2e22;padding:6px}}
figure img{{display:block;image-rendering:pixelated;max-width:620px}} figcaption{{font-size:12px;color:#b8a888;max-width:620px;margin-top:4px}}
</style></head><body><h1>Skin generator trial: {esc(meta.get('skin'))}</h1>
<p>{esc(meta.get('device', ''))} · updated {esc(time.strftime('%Y-%m-%d %H:%M'))}</p>{est}
<p class=muted>Steadiness: how much the look varies from frame to frame (lower is steadier; the original's own value, from pose
and shading alone, is in brackets: aim for close to it). Outline: how much each frame's shape overlaps the original (1 = identical). Edges: how closely the inner lines
follow the original (1 = same). Change: how much the colours moved (0 = nothing happened). Palette gain: how much closer to the
skin's colours (above 0 = closer). Flagged: frames below 0.8 outline or 0.45 edges. Pictures are the first idle frames facing the
viewer at 3x; click one for the whole sheet (cut to the original outline) or "raw" for what the model drew.</p>
<table><tr><th>Variant</th><th>Sheet</th><th>Seconds</th><th>Peak VRAM GB</th><th>Steadiness</th><th>Outline</th><th>Edges</th><th>Change</th><th>Palette gain</th><th>Flagged</th><th></th></tr>{rows}</table>
{''.join(sections)}
<h2>What ComfyUI used</h2><ul>{notes}</ul></body></html>"""
    (OUT / "report.html").write_text(page, "utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skin", default="skin_000")
    ap.add_argument("--only", default="")
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--skip-fp32", action="store_true")
    ap.add_argument("--rescore", action="store_true", help="re-measure finished renders (no GPU) and rewrite the report")
    args = ap.parse_args()

    (OUT / "zoom").mkdir(parents=True, exist_ok=True)
    res_path = OUT / "results.json"
    data = json.loads(res_path.read_text("utf-8")) if res_path.exists() and not args.fresh else {}
    results, meta = data.get("results", {}), data.get("meta", {})
    meta["skin"] = args.skin
    jobs = plan(args.skin)
    if args.only:
        jobs = [j for j in jobs if j["id"].startswith(args.only)]
    if args.skip_fp32:
        jobs = [j for j in jobs if j["server"] != "fp32"]

    def save():
        res_path.write_text(json.dumps({"meta": meta, "results": results}, indent=1), "utf-8")
        report(plan(args.skin), results, meta)

    if args.rescore:
        for j in plan(args.skin):
            r = results.get(j["id"])
            if r and not r.get("error") and (OUT / f"{j['id']}.png").exists():
                lay = sg.layout_of(j["sheet"])
                r["consistency"] = sg.consistency(Image.open(OUT / f"{j['id']}.png"), lay)["mean"]
                r["consistency_original"] = sg.consistency(Image.open(sg.skin_folder(j["skin"]) / f"{j['sheet']}.png"), lay)["mean"]
        save()
        print(f"Re-measured. Open {OUT / 'report.html'}")
        return

    log = OUT / "comfy_log.txt"
    for server, extra in (("default", []), ("fp32", ["--force-fp32"])):
        todo = [j for j in jobs if j["server"] == server and not (results.get(j["id"]) and not results[j["id"]].get("error"))]
        todo = [j for j in todo if sg.model_ready(j["model"]) or print(f"skip {j['id']}: {j['model']} isn't downloaded")]
        if not todo:
            continue
        print(f"\nStarting ComfyUI ({server})...")
        comfy = sg.Comfy(extra, log_path=log)
        try:
            comfy.start()
            stats = comfy.get_json("/system_stats")
            dev = stats["devices"][0]
            meta["device"] = f"{dev['name']} · {dev['vram_total'] / 2**30:.1f} GB · torch {stats['system'].get('pytorch_version')}"
            for n, j in enumerate(todo, 1):
                print(f"[{n}/{len(todo)}] {j['id']} ...", flush=True)
                try:
                    results[j["id"]] = render(comfy, j, results)
                    r = results[j["id"]]
                    print(f"    {r['seconds']} s, peak {r['peak_vram_gb']} GB, outline {r['iou']}, edges {r['edge']}, change {r['change']}, flagged {len(r['flagged'])}")
                except Exception as e:  # keep going: one failure shouldn't end the trial
                    results[j["id"]] = {"error": f"{type(e).__name__}: {e}"}
                    print(f"    FAILED: {e}")
                    traceback.print_exc(limit=1)
                meta["precision"] = precision_notes(log)
                save()
        finally:
            comfy.stop()
    meta["precision"] = precision_notes(log)
    save()
    print(f"\nDone. Open {OUT / 'report.html'}")


if __name__ == "__main__":
    main()
