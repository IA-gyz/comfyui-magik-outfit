"""Validate the Magik Outfit catalog. Exit code 1 if any error is found.

  python tools/validate_catalog.py
"""
import os
import sys

from PIL import Image

from _common import ASSETS, DATA, load_json


def main():
    errors, warnings = [], []
    mannequin = load_json("mannequin.json")
    pieces = load_json("pieces.json")
    outfits = load_json("outfits.json")

    canvas = tuple(mannequin["canvas"])
    slots = mannequin["slots"]
    selectable = {n for n, s in slots.items() if s.get("selectable")}

    def check_image(rel, what, expect_alpha=True):
        path = os.path.join(ASSETS, rel)
        if not os.path.isfile(path):
            errors.append(f"{what}: missing file {rel}")
            return None
        img = Image.open(path)
        if img.size != canvas:
            errors.append(f"{what}: size {img.size} != canvas {canvas} ({rel})")
        if expect_alpha and "A" not in img.getbands():
            errors.append(f"{what}: no alpha channel ({rel})")
        return img

    if not mannequin.get("base"):
        errors.append("mannequin.json: missing 'base'")
    else:
        check_image(mannequin["base"], "mannequin base")

    attire_path = os.path.join(DATA, "attire.json")
    if not os.path.isfile(attire_path):
        warnings.append("attire.json not found; the 'attire' random source is disabled")
    else:
        try:
            attire = load_json("attire.json")
        except (OSError, ValueError) as e:
            errors.append(f"attire.json: cannot be read ({e.__class__.__name__})")
        else:
            if not isinstance(attire, dict):
                errors.append("attire.json: expected a JSON object")
            else:
                for key, value in attire.items():
                    if key == "vocabulary":
                        if not isinstance(value, list) or not all(isinstance(t, str) for t in value):
                            errors.append("attire.json: 'vocabulary' must be a list of strings")
                    elif key == "synonyms":
                        if not isinstance(value, dict) or not all(
                                isinstance(w, str) and w.strip() and isinstance(t, str) and t.strip()
                                for w, t in value.items()):
                            errors.append("attire.json: 'synonyms' must map non-empty words to non-empty tags")
                    elif not isinstance(value, list) or not all(isinstance(t, str) and t.strip() for t in value):
                        errors.append(f"attire.json: pool '{key}' must be a list of non-empty strings")
                for required in ("top", "bottom", "uniform", "traditional"):
                    if not (isinstance(attire.get(required), list) and attire[required]):
                        errors.append(f"attire.json: missing non-empty pool '{required}'")

    presets_path = os.path.join(DATA, "presets.json")
    if not os.path.isfile(presets_path):
        warnings.append("presets.json not found; the Presets browser tab is disabled")
    else:
        try:
            presets = load_json("presets.json")
        except (OSError, ValueError) as e:
            errors.append(f"presets.json: cannot be read ({e.__class__.__name__})")
        else:
            if not isinstance(presets, list):
                errors.append("presets.json: expected a JSON list")
            else:
                pids = set()
                for p in presets:
                    if not isinstance(p, dict):
                        errors.append("presets.json: entry is not an object")
                        continue
                    pid = p.get("id", "<no id>")
                    if pid in pids:
                        errors.append(f"duplicate preset id: {pid}")
                    pids.add(pid)
                    if not (isinstance(p.get("name"), str) and p["name"].strip()):
                        errors.append(f"{pid}: empty name")
                    if not (isinstance(p.get("tags"), str) and p["tags"].strip()):
                        errors.append(f"{pid}: empty tags")
                    prev = p.get("preview")
                    if prev and not str(prev).startswith(("https://", "http://")):
                        warnings.append(f"{pid}: preview is not an http(s) URL ({prev!r})")
                print(f"{len(presets)} presets checked")

    for slot in mannequin.get("output_order", []):
        if slot not in selectable:
            errors.append(f"output_order: '{slot}' is not a selectable slot")

    ids = set()
    by_id = {}
    for p in pieces:
        pid = p.get("id", "<no id>")
        if pid in ids:
            errors.append(f"duplicate piece id: {pid}")
        ids.add(pid)
        by_id[pid] = p
        if p.get("slot") not in selectable:
            errors.append(f"{pid}: slot '{p.get('slot')}' is not a selectable slot")
        elif not pid.startswith(p["slot"] + "_"):
            warnings.append(f"{pid}: id does not start with its slot '{p['slot']}_'")
        for key in ("tags", "nl", "label"):
            if not p.get(key):
                errors.append(f"{pid}: empty '{key}'")
        for key in ("hides", "conflicts"):
            for s in p.get(key, []):
                if s not in selectable:
                    errors.append(f"{pid}: {key} references unknown slot '{s}'")
                if s == p.get("slot"):
                    errors.append(f"{pid}: {key} references its own slot")
        img = check_image(p.get("layer", ""), pid)
        if img is not None and "A" in img.getbands() and img.getchannel("A").getbbox() is None:
            errors.append(f"{pid}: layer is fully transparent")
        if p.get("back_layer"):
            check_image(p["back_layer"], f"{pid} back_layer")

    oids = set()
    for o in outfits:
        oid = o.get("id", "<no id>")
        if oid in oids:
            errors.append(f"duplicate outfit id: {oid}")
        oids.add(oid)
        if not o.get("pieces"):
            errors.append(f"{oid}: no pieces")
        for slot, pid in o.get("pieces", {}).items():
            p = by_id.get(pid)
            if p is None:
                errors.append(f"{oid}: unknown piece '{pid}'")
            elif p["slot"] != slot:
                errors.append(f"{oid}: piece '{pid}' is slot '{p['slot']}', listed under '{slot}'")
            elif any(c in o["pieces"] for c in p.get("conflicts", [])):
                errors.append(f"{oid}: '{pid}' conflicts with another piece in the same outfit")
            if p is not None:
                for h in p.get("hides", []):
                    if h in o["pieces"]:
                        warnings.append(f"{oid}: '{pid}' hides '{h}', which is also in the outfit "
                                        f"(omitted from the tile and the output string)")
        if o.get("tile") and not os.path.isfile(os.path.join(ASSETS, o["tile"])):
            warnings.append(f"{oid}: tile not baked yet ({o['tile']}); run bake_tiles.py")

    for w in warnings:
        print("WARN ", w)
    for e in errors:
        print("ERROR", e)
    print(f"{len(pieces)} pieces, {len(outfits)} outfits: {len(errors)} errors, {len(warnings)} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
