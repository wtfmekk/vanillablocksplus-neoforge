"""Generate a self-contained, searchable guide from the 49 shaped recipes in the fixed JAR."""
from __future__ import annotations

import argparse
from base64 import b64encode
from collections import Counter
from html import escape
import json
from pathlib import Path
from zipfile import ZipFile

from recipes import BUTTONS, COLORS, NS, RECIPES, digest, require

SHADE = dict(zip(COLORS, ("32343d", "3669d2", "9a6038", "1b9a9a", "626a73", "518137", "50bbe5", "b2b7af", "7fc636",
                          "ca55bb", "e78024", "ed8fab", "8d4db5", "c73d36", "e6edef", "f2c72f"), strict=True))
CLAY = "be7550"
COLORS_BY_ITEM = {"terracotta": CLAY, "terracotta_slab": CLAY, "iron_ingot": "c3ced5", "snow_block": "dff1ff",
                  "cut_sandstone": "e1c988", "cut_red_sandstone": "c96736", "cobblestone": "929996",
                  "raw_copper_block": "b17554", "raw_gold_block": "ecb33b", "raw_iron_block": "cbab93",
                  "waxed_copper_block": "d17447",
                  **{c + "_stained_glass": SHADE[c] for c in COLORS}}
GROUPS = {"grid": "Changed grid", "direct": "Direct crafting", "new": "New input"}


def entries():
    yield "grid", "iron_bit", "A 2 × 2 square still makes a vanilla iron trapdoor."
    yield "grid", "iron_wall", "Keep the middle row empty. Adjacent rows make vanilla iron bars."
    yield "grid", "blue_stained_glass_wall", "Leave one row empty between rows of glass. Adjacent rows make panes."
    yield "grid", "snow_slab", "Use a column. A horizontal row still makes vanilla snow layers."
    for name in ("cut_sandstone_stairs", "cut_red_sandstone_stairs"):
        yield "grid", name, "Place the wide step on top. The upright pattern makes ordinary sandstone stairs."
    for material in BUTTONS:
        yield "grid", material + "_button", "Stack two blocks vertically. A single block still unpacks into nine items."
    for shape in ("slab", "stairs", "button", "door", "trapdoor", "fence"):
        other = "Smelting the clay version also works."
        if shape == "fence":
            other = "Use slabs in the middle column. " + other
        yield "direct", "terracotta_" + shape, other
    for shape in ("button", "pressure_plate"):
        yield "new", "cobblestone_" + shape, "Smelt this to make a stone " + shape.replace("_", " ") + "."
    for color in ["blue"] + [c for c in COLORS if c != "blue"]:
        if color != "blue":
            yield "grid", color + "_stained_glass_wall", "Keep the middle row empty. Adjacent rows make glass panes."
        yield "direct", color + "_stained_glass_button", "For bulk dyeing, surround this color of dye with eight stained glass buttons."


def material(item):
    color = COLORS_BY_ITEM[item]
    kind = "glass" if item.endswith("_glass") else "slab" if item.endswith("_slab") else (
        "ingot" if item == "iron_ingot" else "stone" if item == "cobblestone" else "block")
    return f'<i aria-hidden="true" class="piece {kind}" style="--t:#{color}"></i>'


def label(item):
    return {"raw_iron_block": "Block of Raw Iron", "raw_gold_block": "Block of Raw Gold",
            "raw_copper_block": "Block of Raw Copper", "waxed_copper_block": "Waxed Block of Copper"}.get(
                item, item.replace("_", " ").title())


def card(pack, lang, name, group, tip):
    recipe = json.loads(pack.read(RECIPES + name + ".json"))
    require(recipe["type"] == "minecraft:crafting_shaped" and recipe["result"]["id"] == NS + ":" + name,
            "Unexpected recipe " + name)
    title = lang.get("block." + NS + "." + name) or lang["item." + NS + "." + name]
    keys = {k: v["item"].split(":")[1] for k, v in recipe["key"].items()}
    rows = recipe["pattern"]
    slots = [""] * 9
    for y, row in enumerate(rows, (3 - len(rows)) // 2):
        for x, symbol in enumerate(row, (3 - len(row)) // 2):
            if symbol != " ":
                slots[3 * y + x] = keys[symbol]
    totals = Counter(v for v in slots if v)
    listing = "".join(f'<li>{material(k)}<span>{c} × {escape(label(k))}</span></li>' for k, c in totals.items())
    cells = "".join(f'<span>{material(v) if v else ""}</span>' for v in slots)
    names = [label(k) if k else "empty" for k in slots]
    alternative = ". ".join("Row " + str(i//3+1) + " contains " + ", ".join(names[i:i+3]) for i in (0, 3, 6))
    count = recipe["result"]["count"]
    return f'''<article data-cat="{group}" id="{name}" data-words="{escape(" ".join(totals))}">
      <header><span class="type {group}">{GROUPS[group]}</span><span class="yield">Makes {count}</span></header>
      <h2>{escape(title)}</h2>
      <div class="plan"><div class="grid" role="img" aria-label="{escape(alternative)}">{cells}</div>
      <ul>{listing}</ul></div><p>{escape(tip)}</p>
    </article>'''


def examples(path):
    if not path:
        return ""
    shots = [("bits", "Eight iron bits"), ("trapdoor", "One vanilla iron trapdoor"),
             ("walls", "Six blue stained glass walls"), ("panes", "Sixteen vanilla blue stained glass panes"),
             ("button", "One blue stained glass button"), ("stairs", "Four terracotta stairs"),
             ("cobble", "One cobblestone button"), ("plate", "One cobblestone pressure plate")]
    figures = []
    for name, title in shots:
        raw = (path / (name + ".png")).read_bytes()
        require(raw[:8] == b"\x89PNG\r\n\x1a\n", "Unexpected example image")
        src = "data:image/png;base64," + b64encode(raw).decode("ascii")
        figures.append(f'<figure><img width="1280" height="800" alt="{title}" src="{src}"><figcaption>{title}</figcaption></figure>')
    return '<details id="examples"><summary>View eight in-game crafting examples</summary><div class="photos">' + "".join(figures) + '</div></details>'


TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:">
<title>Vanilla+ Blocks · Crafting guide</title>
<style>
*{box-sizing:border-box}
:root{--ink:#172e2b;--muted:#50615b;--line:#d5ddd2;--bg:#f3f4ec;--rust:#9d4014;--pine:#183f34;--fern:#b5dca4}
body{font-family:system-ui,sans-serif;margin:0;background:var(--bg);color:var(--ink);line-height:1.48}
.wrap{max-width:1230px;margin:auto;padding:0 32px}
.banner{background:var(--pine);color:#faf9e9;border-bottom:4px solid #abc694}
.headline{display:flex;align-items:center;justify-content:space-between;gap:24px;padding-top:32px;padding-bottom:30px}
.label,article header,footer,summary,.stats{font-size:.83rem;font-weight:600}
.label{letter-spacing:.13em;text-transform:uppercase;color:var(--fern)}
h1{font-family:Georgia,serif;font-size:clamp(2.1rem,5.7vw,3.8rem);font-weight:500;letter-spacing:-.035em;line-height:1.04;margin:10px 0 12px}
.headline p{color:#e4eddf;margin:0;font-size:1rem}
.mark{width:118px;display:grid;grid-template-columns:repeat(3,1fr);gap:5px;transform:rotate(8deg);margin:0 20px;flex-shrink:0}
.mark b{background:#345849;box-shadow:inset 0 -5px #23493d;aspect-ratio:1;border-radius:5px}
.mark b:nth-child(2n){background:#eaba73;box-shadow:inset 0 -5px #bf814f}
.mark b:nth-child(5){background:#b8d99c;box-shadow:inset 0 -5px #79a37e}
main{padding-top:22px}
details{margin:18px 0 16px;border-block:1px solid var(--line);padding:11px 0}
summary{cursor:pointer;color:var(--pine);padding:3px}
.photos{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin:14px 0}
figure{margin:0;background:white;border:1px solid var(--line);border-radius:10px;overflow:hidden}
img{width:100%;height:auto;display:block}
figcaption{font-size:.9rem;padding:9px 12px}
.filters,nav,.stats{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.filters,.stats{justify-content:space-between}
.filters{margin-top:20px;gap:14px}
button,input{font:inherit;color:inherit;border:1px solid #b6c3b8;background:#fffffd}
button{font-size:.87rem;font-weight:600;border-radius:99px;padding:9px 15px;cursor:pointer}
button:hover{background:#e0e8d5;border-color:#719181}
button[aria-pressed=true]{background:var(--pine);color:white;border-color:var(--pine)}
button span{opacity:.8;font-variant-numeric:tabular-nums;margin-left:.25em}
input{width:min(100%,320px);padding:10px 13px;border-radius:9px;font-size:.96rem}
:focus-visible{outline:3px solid #c06729;outline-offset:3px}
.stats{font-weight:500;color:var(--muted);margin:15px 0 14px}
output{font-weight:700}
.collection{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}
article{display:flex;flex-direction:column;border-radius:14px;border:1px solid var(--line);background:#fffefa;padding:20px;box-shadow:0 2px 0 #d8dfd477}
article header{display:flex;justify-content:space-between;align-items:center;gap:6px}
.type{font-size:.74rem;font-weight:700;padding:4px 9px;border-radius:6px}
.type.grid{color:#79411b;background:#fcdfb8}
.type.direct{color:#175649;background:#ddf0df}
.type.new{color:#384980;background:#e4e8ff}
.yield{color:var(--muted);font-size:.84rem}
h2{font-size:1.2rem;letter-spacing:-.025em;margin:13px 0 16px;line-height:1.22}
.plan{display:flex;align-items:center;gap:14px;margin-top:auto;margin-bottom:15px}
.plan .grid{display:grid;flex-shrink:0;grid-template-columns:repeat(3,1fr);background:#d7dcd0;padding:5px;gap:3px;border:1px solid #cbd4c9;border-radius:9px}
.grid[role=img] span{width:34px;height:34px;background:#f0f2eb;border-radius:4px;box-shadow:inset 0 2px #e1e6db;display:grid;place-items:center}
.piece{width:23px;height:23px;display:inline-block;flex-shrink:0;background:var(--t);position:relative;clip-path:polygon(50% 0,100% 23%,100% 76%,50% 100%,0 76%,0 23%)}
.piece:before,.piece:after{content:"";position:absolute;inset:0}
.piece:before{background:#10241c42;clip-path:polygon(100% 23%,50% 48%,50% 100%,100% 76%)}
.piece:after{background:#ffffff38;clip-path:polygon(50% 0,100% 23%,50% 48%,0 23%)}
.piece.slab{height:16px;margin-top:6px}
.piece.glass{background:linear-gradient(-58deg,transparent 0 50%,#ffffff95 51% 57%,transparent 58%),var(--t)}
.piece.ingot{height:17px;background:linear-gradient(149deg,#fdfdfb 35%,#d2dadb 36% 60%,#8c9f9d 61%);clip-path:polygon(0 48%,55% 0,98% 22%,100% 59%,38% 100%,0 80%)}
.piece.stone{background:repeating-linear-gradient(32deg,#ffffff20 1px 3px,#303f3b18 3px 5px),var(--t)}
ul{list-style:none;padding:0;margin:0;display:grid;gap:12px}
li{font-size:.88rem;font-weight:600;display:flex;align-items:center;gap:7px;line-height:1.32}
li .piece{width:16px;height:16px}
li .slab{height:11px}
li .ingot{height:12px}
article p{font-size:.86rem;color:var(--muted);line-height:1.46;margin:0;border-top:1px solid #e5e7dd;padding-top:12px;min-height:3.8em}
footer{margin:32px 0;color:var(--muted);font-weight:500}
a{color:var(--pine);text-underline-offset:3px}
[hidden]{display:none!important}
@media(max-width:1060px){.collection{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:735px){.wrap{padding-inline:18px}.collection,.photos{grid-template-columns:1fr}.mark{display:none}
nav{display:grid;grid-template-columns:1fr 1fr;width:100%}input{width:100%}.plan{gap:16px}button{padding-inline:8px}.stats{font-size:.81rem}}
@media(max-width:374px){article{padding:14px}.plan{gap:10px}.grid[role=img] span{width:29px;height:29px}li{font-size:.82rem}li .piece{display:none}}
@media print{.banner{color:var(--ink);background:white}.label,.headline p{color:var(--muted)}.mark,details,.filters{display:none}
.collection{grid-template-columns:1fr 1fr}article{break-inside:avoid}*{print-color-adjust:exact}}
</style>
</head><body id="top">
<div class="banner"><div class="wrap headline"><div>
<div class="label">Vanilla+ Blocks &nbsp; / &nbsp; 2.1.0-fixed.1</div>
<h1>Crafting guide</h1>
<p>49 updated recipes for Minecraft 1.21.1 &nbsp;·&nbsp; NeoForge 21.1.269</p></div>
<div class="mark" aria-hidden="true"><b></b><b></b><b></b><b></b><b></b><b></b><b></b><b></b><b></b></div>
</div></div>
<div class="wrap">
@EXAMPLES@
<div class="filters" hidden>
<nav aria-label="Filter recipes">
<button type="button" data-group="all" aria-pressed="true">All <span>49</span></button>
<button type="button" data-group="grid" aria-pressed="false">Changed grids <span>25</span></button>
<button type="button" data-group="direct" aria-pressed="false">Direct crafting <span>22</span></button>
<button type="button" data-group="new" aria-pressed="false">New inputs <span>2</span></button>
</nav>
<input type="search" aria-label="Search by result or ingredient" placeholder="Find a block or ingredient…" id="search">
</div>
<div class="stats"><output id="total" aria-live="polite">49 recipes</output>
<span>Use one item in each marked slot.</span></div>
<p id="empty" hidden>No matching recipes. Try another ingredient or <button id="clear" type="button">Reset filters</button></p>
<main class="collection" aria-label="Recipes">
@ARTICLES@
</main>
<footer><p>Some recipe book entries cycle through several materials. Right-click an entry to see its variants or filter for craftable recipes.</p>Grids and yields come from the installed 2.1.0-fixed.1 JAR. Icons are schematic. &nbsp; <a href="#top">Back to top</a></footer>
</div>
<script>
const cards = Array.from(document.querySelectorAll("article"));
const controls = Array.from(document.querySelectorAll("[data-group]"));
const field = document.getElementById("search");
const normalize = text => text.toLowerCase().replace(/[_:.-]/g, " ").replace(/vanillablocksplus|minecraft/g,"").trim();
const names = cards.map(c => normalize([c.id,c.dataset.words,c.querySelector("h2").textContent,c.querySelector("ul").textContent].join(" ")));
let group = "all";
function filter(){
  const terms = normalize(field.value).split(/ +/);
  let count = 0;
  cards.forEach((card,i) => {
    card.hidden = !(group==="all" || group===card.dataset.cat) || !terms.every(k=>names[i].includes(k));
    if (!card.hidden) count++;
  });
  controls.forEach(button=>button.setAttribute("aria-pressed", String(group===button.dataset.group)));
  document.getElementById("total").textContent = count + (count===1 ? " recipe" : " recipes");
  document.getElementById("empty").hidden = !!count;
}
field.addEventListener("input",filter);
controls.forEach(button=>button.addEventListener("click",()=>{group=button.dataset.group; filter()}));
document.getElementById("clear").addEventListener("click",()=>{field.value="";group="all";filter();field.focus()});
document.querySelector(".filters").hidden=false;
filter();
</script></body></html>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jar", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--screens", type=Path, help="Optional crafting table captures from the disposable client")
    args = parser.parse_args()
    rows = list(entries())
    require(Counter(g for g, n, tip in rows) == {"grid": 25, "direct": 22, "new": 2}, "Unexpected sample size")
    require(len({n for g, n, tip in rows}) == 49, "Duplicate recipes")
    with ZipFile(args.jar) as pack:
        lang = json.loads(pack.read("assets/" + NS + "/lang/en_us.json"))
        content = "\n".join(card(pack, lang, n, group, tip) for group, n, tip in rows)
    html = TEMPLATE.replace("@ARTICLES@", content).replace("@EXAMPLES@", examples(args.screens))
    with args.out.open("x", encoding="utf-8") as stream:
        stream.write(html + "\n")
    print("Rendered", len(rows), "crafting patterns from", digest(args.jar.read_bytes()))


if __name__ == "__main__":
    main()
