#!/usr/bin/env python3
"""Measure 1280 x 800 captures from the fixed test arena. Requires Pillow. Input images stay untouched."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from PIL import Image, ImageChops, ImageStat, __version__

REQUIRED = {"before-strip", "after-strip", "desert", "jungle", "before-F3T", "resources-reloaded",
            "door-closed", "door-open", "glass", "icons", "placed", "creative-tab", "creative-search"}
REGIONS = {
    "strip": ("before-strip", "after-strip", (561, 355, 721, 500)),
    "door": ("door-closed", "door-open", (565, 175, 705, 470)),
    "creative": ("creative-tab", "creative-search", (456, 295, 790, 478)),
    "leaves": ("desert", "jungle", (272, 416, 410, 502)),
    "grass": ("desert", "jungle", (873, 430, 951, 445)),
    "reload": ("before-F3T", "resources-reloaded", (244, 322, 1035, 526)),
}


def palette(image):
    return image.getcolors(image.width * image.height)


def mean(image):
    return [round(v, 3) for v in ImageStat.Stat(image).mean]


def compare(first, second, box):
    a, b = first.crop(box), second.crop(box)
    delta = ImageChops.difference(a, b)
    count = sum(n for n, rgb in palette(delta) if max(rgb) >= 16)
    return {"box": box, "meanBefore": mean(a), "meanAfter": mean(b), "meanAbsError": mean(delta),
            "changedPixels": count, "changedFraction": round(count / (a.width * a.height), 6)}


def inspect(directory):
    frames, issues, shots = {}, [], {}
    for path in sorted(directory.glob("*.png")):
        with Image.open(path) as raw:
            image = raw.convert("RGB")
        colors = palette(image)
        # MissingTextureAtlasSprite.generateMissingImage uses -524040 (opaque #f800f8) alternating with black.
        exact = sum(n for n, rgb in colors if rgb == (248, 0, 248))
        shaded = sum(n for n, (r, g, b) in colors if min(r, b) >= 96 and g < 25 and abs(r - b) < 28)
        shots[path.stem] = {"sha256": sha256(path.read_bytes()).hexdigest(), "size": image.size,
                            "distinctColors": len(colors), "exactMagenta": exact, "possibleShadedMagenta": shaded}
        if exact or shaded:
            issues.append(f"{path.name} has {exact} exact and {shaded} possible magenta pixels")
        if path.stem in REQUIRED:
            if image.size != (1280, 800):
                issues.append(f"{path.name} has the wrong viewport {image.size}")
            elif len(colors) < 128:
                issues.append(f"{path.name} has very few colours")
            else:
                frames[path.stem] = image
    result = {"images": shots, "issues": issues, "pillow": __version__, "matches": False}
    missing = sorted(REQUIRED - set(frames))
    if missing:
        issues.append(f"Missing or invalid scene captures {missing}")
        return result

    regions = {}
    for name, (before, after, box) in REGIONS.items():
        observation = compare(frames[before], frames[after], box)
        regions[name] = {"before": before, "after": after, **observation}
        if name in {"door", "strip", "creative"}:
            minimum = .10 if name == "creative" else .50
            if observation["changedFraction"] < minimum:
                issues.append(f"{name} did not visibly change across the fixture")
        elif name in {"leaves", "grass"}:
            r0, g0, _ = observation["meanBefore"]
            r1, g1, _ = observation["meanAfter"]
            if observation["changedFraction"] < .25 or (g1 - r1) - (g0 - r0) < 12:
                issues.append(f"{name} did not become visibly greener in the jungle")
        elif name == "reload":
            # Allow a small amount of renderer noise. The foreground is static and hides all overlays.
            if observation["changedFraction"] > .02 or max(observation["meanAbsError"]) > 2.0:
                issues.append("The same scene changed substantially after resource reload")
    result["regions"] = regions

    sky, grass = (mean(frames["glass"].crop(box)) for box in [(409, 199, 433, 350), (409, 384, 433, 433)])
    result["throughGlass"] = {"sky": sky, "grass": grass}
    if sky[2] - grass[2] < 45 or sky[2] - sky[0] < 35 or grass[1] <= grass[0]:
        issues.append("The sky and grass behind the blue glass cannot be distinguished")
    copper = mean(frames["placed"].crop((580, 262, 700, 322)))
    result["copperFace"] = copper
    if copper[0] - copper[1] < 25 or copper[0] - copper[2] < 35:
        issues.append("The placed copper stair face lacks its expected colour")
    slots = [len(palette(frames["icons"].crop((465 + 40 * i, 762, 495 + 40 * i, 792)))) for i in range(9)]
    result["hotbarColors"] = slots
    if min(slots) < 4:
        issues.append("At least one hotbar slot appears blank")
    result["matches"] = not issues
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    result = inspect(args.directory)
    data = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(data, encoding="utf-8")
        print(f"matches={result['matches']}, screenshots={len(result['images'])}, "
              f"issues={result['issues']}, report={args.out}")
    else:
        print(data, end="")
    return 0 if result["matches"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
