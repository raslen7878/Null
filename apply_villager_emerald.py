#!/usr/bin/env python3
"""apply_villager_emerald.py

Run from the project root AFTER apply_villager_trade_screen.py:

    python3 apply_villager_emerald.py            # apply
    python3 apply_villager_emerald.py --revert   # restore the .emeraldbak files

What it does:
  * A villager that has offers where it GIVES items for emeralds (the farmer's
    "1 emerald -> 6 bread") now always gets at least one of them among the offers it is
    dealt at each level (src/entities/mobs/passive/villager/VillagerTrades.hpp,
    TraderState::GuaranteeSellOffer; set it to false for the purely random vanilla roll).
  * Debug key  `  (the key left of 1, GLFW_KEY_GRAVE_ACCENT): gives 64 emeralds, wheat,
    carrots, potatoes and beetroot, so you can try the trading screen at once.
    (Emeralds come from selling crops to the farmer, like in vanilla; there is no emerald
    ore in the game yet.)
"""
import re
import shutil
import sys
from pathlib import Path

F_TRADES = Path("src/entities/mobs/passive/villager/VillagerTrades.hpp")
F_MAIN = Path("src/main.cpp")
BAK = ".emeraldbak"
FAILURES = []


def _flex_regex(old):
    tokens = re.findall(r"\w+|[^\w\s]", old)
    parts = []
    for index, token in enumerate(tokens):
        if index:
            both_words = re.match(r"\w", tokens[index - 1]) and re.match(r"\w", token)
            parts.append(r"\s+" if both_words else r"\s*")
        parts.append(re.escape(token))
    return re.compile("".join(parts))


def rep(text, old, new, what):
    """Exact text first, then ignoring whitespace; a miss is recorded, not fatal."""
    if text.count(old) == 1:
        start = text.index(old)
        end = start + len(old)
    else:
        matches = list(_flex_regex(old).finditer(text))
        if len(matches) != 1:
            first = next((line.strip() for line in old.splitlines() if line.strip()), old)
            FAILURES.append((what, first, len(matches)))
            return text
        start, end = matches[0].start(), matches[0].end()
        probe = start
        while probe > 0 and text[probe - 1] in " \t":
            probe -= 1
        if probe == 0 or text[probe - 1] == "\n":
            start = probe
        if old.endswith("\n"):
            tail = re.match(r"[ \t]*\n", text[end:])
            if tail:
                end += tail.end()
    if new.startswith(old):
        return text[:end] + new[len(old):] + text[end:]
    return text[:start] + new + text[end:]


OLD_LOOP = """        int added = 0;
        for (const std::size_t index : order) {
            if (added >= OffersPerLevel) break;
            offers.push_back(pool[index]);   // a copy: uses start at 0, the cache stays clean
            ++added;
        }
"""
NEW_LOOP = """        std::vector<std::size_t> picked;
        for (const std::size_t index : order) {
            if (static_cast<int>(picked.size()) >= OffersPerLevel) break;
            picked.push_back(index);
        }
        if (GuaranteeSellOffer && !picked.empty()) {
            // at least one offer where the villager gives items for emeralds
            const auto isSell = [&pool](std::size_t index) {
                return pool[index].wants.item == CraftItem::Emerald;
            };
            if (std::none_of(picked.begin(), picked.end(), isSell)) {
                const auto sell = std::find_if(order.begin(), order.end(), isSell);
                if (sell != order.end()) picked.back() = *sell;
            }
        }
        for (const std::size_t index : picked) {
            offers.push_back(pool[index]);   // a copy: uses start at 0, the cache stays clean
        }
"""


def patch_trades(t):
    t = rep(t, "    static constexpr int OffersPerLevel = 2;\n",
            "    static constexpr int OffersPerLevel = 2;\n"
            "    // true: among the offers a villager is dealt there is always one that gives items\n"
            "    // for emeralds (when the profession has one). false: purely random, like vanilla.\n"
            "    static constexpr bool GuaranteeSellOffer = true;\n", "trades constant")
    return rep(t, OLD_LOOP, NEW_LOOP, "trades offer picking")


DEBUG_OLD = "            spawnVillagerKeyWasDown = spawnVillagerKeyDown;\n        }\n"
DEBUG_NEW = DEBUG_OLD + """        // VILLAGER_TRADES (debug): the ` key (left of 1) gives emeralds and crops to try trading.
        {
            static bool giveTradeGoodsKeyWasDown = false;
            const bool giveTradeGoodsKeyDown =
                glfwGetKey(window, GLFW_KEY_GRAVE_ACCENT) == GLFW_PRESS;
            if (giveTradeGoodsKeyDown && !giveTradeGoodsKeyWasDown && !inventoryOpen
                && !craftingOpen && !signEditorOpen) {
                inventory.add(CraftItem::Emerald, 64);
                inventory.add(CraftItem::Wheat, 64);
                inventory.add(CraftItem::Carrot, 64);
                inventory.add(CraftItem::Potato, 64);
                inventory.add(CraftItem::Beetroot, 64);
            }
            giveTradeGoodsKeyWasDown = giveTradeGoodsKeyDown;
        }
"""


def patch_main(t):
    return rep(t, DEBUG_OLD, DEBUG_NEW, "main.cpp debug key")


EDITS = ((F_TRADES, patch_trades), (F_MAIN, patch_main))


def read(path):
    raw = path.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" in raw


def write(path, text, crlf):
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def revert():
    for f, _ in EDITS:
        bak = f.with_suffix(f.suffix + BAK)
        if bak.exists():
            shutil.copy2(bak, f)
            print(f"restored {f}")
        else:
            print(f"no backup for {f}")


def main():
    if "--revert" in sys.argv:
        return revert()
    for f, _ in EDITS:
        if not f.exists():
            raise SystemExit(f"{f} not found - run from the project root")
    trades = F_TRADES.read_text(encoding="utf-8")
    if "recordTrade" not in trades:
        raise SystemExit("Run apply_villager_trade_screen.py first.")
    if "GuaranteeSellOffer" in trades:
        return print("already patched")

    patched = {}
    for f, fn in EDITS:
        text, crlf = read(f)
        before = len(FAILURES)
        patched[f] = (fn(text), crlf)
        for entry in FAILURES[before:]:
            FAILURES[FAILURES.index(entry)] = (f,) + entry
    if FAILURES:
        lines = ["Nothing was changed. These places were not found (the file differs from the "
                 "version this script was written for):"]
        for f, what, first, found in FAILURES:
            lines.append(f"  - {f}  [{what}]  looking for: {first!r}  (found {found} times)")
        lines.append("Send me those files and I will adapt the script.")
        raise SystemExit("\n".join(lines))
    for f, (text, crlf) in patched.items():
        bak = f.with_suffix(f.suffix + BAK)
        if not bak.exists():
            shutil.copy2(f, bak)
        write(f, text, crlf)
        print(f"patched {f}")
    print("""
Try it: press ` (left of 1) for emeralds and crops, F2 a villager, a composter next to it,
right-click it. Sell crops for emeralds, then click "emerald -> bread".""")


if __name__ == "__main__":
    main()
