"""Strict reader for Fellteros/vanillablocksplus 2.1.0's six registry inputs."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

REVISION = "5e2ed75b9176745abc337834a3c69971212fcac9"
JAVA = Path("src/main/java/net/fellter/vanillablocksplus")
# Pin the complete source files, including helper bodies and event installation order.
# A new version or edits to a helper require a review of the translation rules.
PINS = {
    "block/ModBlocks": "c90a111b862d57416e2cdc559a0e4d626161fe0be5c1e31fa65e9700704564a3",
    "block/ModBlocks2": "a18ed6bd7968de7e391e73a49a270a3ee03e3e76713fd42fb92aa82ae1538006",
    "block/ModBlockSetType": "4c3663857c274b030fce0e0e8e325180b93078483fa6d4869ec8b07885776296",
    "block/ModWoodType": "d0ad239487930feadc53bf69560b3c97552645991c00edc06b026152deac83ab",
    "item/ModItems": "c47b985a1bad8c8b0f44c348093c78f0a48e2d6476dc1f32ebe0d409e179cf0b",
    "item/ModItemGroups": "388d099ec15bafacd29e20f9780abd34e089d740e0f9ab1541e678c54db65f2c",
}


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def read_inputs(checkout: Path) -> dict[str, str]:
    texts = {}
    for file, pin in PINS.items():
        path = checkout / JAVA / (file + ".java")
        text = path.read_text(encoding="utf-8")
        digest = hashlib.sha256(text.encode()).hexdigest()
        require(digest == pin, f"Unexpected {path} SHA-256 {digest}. Use revision {REVISION}")
        texts[path.stem] = re.sub(r"//[^\n]*", "", text)
    return texts


def arguments(text: str) -> list[str]:
    """The pinned constructors contain nested method calls and no quoted commas."""
    depth = 0
    start = 0
    result = []
    for i, char in enumerate(text):
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            require(depth >= 0, f"Extra ')' in {text!r}")
        elif char == "," and depth == 0:
            result.append(" ".join(text[start:i].split()))
            start = i + 1
    require(depth == 0, f"Unbalanced arguments {text!r}")
    result.append(" ".join(text[start:].split()))
    require(all(result), f"Empty argument in {text!r}")
    return result


@dataclass(frozen=True)
class Block:
    path: str
    symbol: str
    family: str
    args: list[str]
    line: int

    @property
    def material(self) -> str:
        return re.sub(r"_(?:stairs|slab|button|pressure_plate|fence|fence_gate|door|trapdoor|wall)$", "", self.path)


@dataclass(frozen=True)
class TypeTable:
    args: list[str]
    rows: dict[str, list[str]]


@dataclass(frozen=True)
class Creative:
    path: str
    title: str
    icon: str
    order: list[str]
    vanilla: dict[str, dict[str, str]]


@dataclass(frozen=True)
class Catalog:
    blocks: list[Block]
    items: dict[str, str]
    sets: TypeTable
    woods: TypeTable
    creative: Creative


DECLARATION = re.compile(
    r'(?:public|private) static final Block ([A-Z0-9_]+) = registerBlock\("([a-z0-9_]+)",'
    r'\s+new (\w+)\(([^;]*)\)\);'
)
ITEM = re.compile(
    r'public static final Item ([A-Z0-9_]+) = registerItem\("([a-z0-9_]+)", new Item\(new Item.Settings\(\)\)\);'
)


def read_blocks(source: str, name: str, expected: int) -> list[Block]:
    blocks = []
    prev = line = 0
    for match in DECLARATION.finditer(source):
        line += source.count("\n", prev, match.start())
        prev = match.start()
        symbol, path, family, body = match.groups()
        require(path == symbol.lower(), f"Unexpected field/ID pair in {name} line {line+1}")
        blocks.append(Block(path, f"{name}.{symbol}", family, arguments(body), line + 1))
    require(len(blocks) == source.count("= registerBlock(") == expected,
            f"{name} has {len(blocks)} parsed registrations, expected {expected}")
    return blocks


def read_types(source: str, cls: str, factory: str, expected: int) -> TypeTable:
    ctor = re.findall(rf"return new {cls}\(([^;]+)\);", source)
    require(len(ctor) == 1, f"Invalid {cls} helper")
    rows = {}
    for field, text in re.findall(rf"public static final {cls} (\w+) = {factory}\(([^;]+)\);", source):
        require(field not in rows, f"Duplicate {cls}.{field}")
        rows[field] = arguments(text)
    require(len(rows) == source.count(f"= {factory}(") == expected, f"Incomplete {cls} table")
    return TypeTable(arguments(ctor[0]), rows)


def read_creative(source: str, symbols: dict[str, str]) -> Creative:
    header = re.search(
        r'Identifier.of\(VanillaBlocksPlus.MOD_ID, "([a-z_]+)"\),\s+'
        r'FabricItemGroup.builder\(\).displayName\(Text.translatable\("([a-z.]+)"\)\)\s+'
        r'.icon\(\(\) -> new ItemStack\((ModItems.\w+)\)\)', source
    )
    require(header is not None, "Unexpected creative tab builder")
    path, title, icon = header.groups()
    order = [symbols[s] for s in re.findall(r"entries\.add\((ModBlocks2?\.\w+)\);", source)]
    require(len(order) == len(set(order)) == source.count("entries.add(") == 2796, "Incomplete or repeated vbp entries")
    vanilla = {}
    for tab, method, count in (
        ("BUILDING_BLOCKS", "addWallsToBuildingBlocks", 11),
        ("INGREDIENTS", "addItemsToIngredientsTab", 9),
    ):
        require(source.count(f"modifyEntriesEvent(ItemGroups.{tab}).register(ModItemGroups::{method})") == 1,
                f"Unexpected event registration for {tab}")
        body = re.search(rf"void {method}\([^)]+\) \{{([^}}]+)\}}", source)
        require(body is not None, f"Missing {method}")
        entries = {}
        for anchor, symbol in re.findall(r"entries\.addAfter\(((?:Blocks|Items)\.\w+), (Mod\w+\.\w+)\);", body[1]):
            entries[symbols[symbol]] = anchor
        require(len(entries) == body[1].count("entries.addAfter(") == count, f"Incomplete {tab} insertions")
        vanilla[tab] = entries
    require(source.count("entries.") == len(order) + sum(map(len, vanilla.values())), "Unparsed tab operation")
    return Creative(path, title, symbols[icon], order, vanilla)


def parse(texts: dict[str, str]) -> Catalog:
    blocks = [*read_blocks(texts["ModBlocks"], "ModBlocks", 2607),
              *read_blocks(texts["ModBlocks2"], "ModBlocks2", 203)]
    items = {f"ModItems.{symbol}": path for symbol, path in ITEM.findall(texts["ModItems"])}
    require(len(items) == texts["ModItems"].count("= registerItem(") == 10, "Incomplete standalone items")
    symbols = {b.symbol: b.path for b in blocks} | items
    require(len(symbols) == len(set(symbols.values())) == 2820, "Duplicate symbol or registry ID")
    sets = read_types(texts["ModBlockSetType"], "BlockSetType", "registerModBlockSetType", 52)
    woods = read_types(texts["ModWoodType"], "WoodType", "registerModWoodTypes", 53)
    return Catalog(blocks, items, sets, woods, read_creative(texts["ModItemGroups"], symbols))
