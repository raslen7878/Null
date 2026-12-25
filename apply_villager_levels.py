#!/usr/bin/env python3
"""apply_villager_levels.py

Run from the project root (after apply_villager_trading.py):

    python3 apply_villager_levels.py            # apply
    python3 apply_villager_levels.py --revert   # restore the .levelsbak files

What it does:
  * The villager wears the badge of its level, like vanilla: stone (Novice), iron (Apprentice),
    gold (Journeyman), emerald (Expert), diamond (Master). When the farmer levels up in the
    trading screen its skin changes at once.
    One skin per profession and level is built at start-up (only for professions whose
    profession/<name>.png exists); the badges are assets/textures/entity/villager/profession_level/
    stone|iron|gold|emerald|diamond.png.
  * Shift + F2 spawns a FARMER where the crosshair points (F2 alone still spawns a plain villager
    that takes a job at a composter).
"""
import re
import shutil
import sys
from pathlib import Path

DIR = Path("src/entities/mobs/passive/villager")
F_MODEL_HPP = DIR / "VillagerModel.hpp"
F_MODEL_CPP = DIR / "VillagerModel.cpp"
F_VILLAGER_HPP = DIR / "Villager.hpp"
F_VILLAGER_CPP = DIR / "Villager.cpp"
F_MAIN = Path("src/main.cpp")
BAK = ".levelsbak"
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


# ---- VillagerModel.hpp ---------------------------------------------------------------------
def patch_model_hpp(t):
    return rep(t, "const SkinModel* get(Profession profession = Profession::None);",
               "// level 1..5 picks the badge (stone, iron, gold, emerald, diamond)\n"
               "const SkinModel* get(Profession profession = Profession::None, int level = 1);",
               "VillagerModel.hpp get")


# ---- VillagerModel.cpp ---------------------------------------------------------------------
LEVEL_LOOP = """
    // Levels 2..5 of every profession: the same skin with the iron / gold / emerald / diamond
    // badge instead of the stone one. A missing badge file keeps the level-1 skin for that level.
    {
        static const char* const badgeFiles[4] = {"iron", "gold", "emerald", "diamond"};
        std::array<LoadedImage, 4> badges;
        std::array<bool, 4> haveBadge{};
        for (std::size_t level = 0; level < 4; ++level) {
            const std::string badgePath = std::string("assets/textures/entity/villager/"
                                                      "profession_level/") + badgeFiles[level] + ".png";
            haveBadge[level] = loadPngRgba(badgePath.c_str(), badges[level])
                && badges[level].width == adultSkin.width
                && badges[level].height == adultSkin.height;
        }
        for (std::size_t i = 1; i < slot(VillagerModel::Profession::Count); ++i) {
            const auto profession = static_cast<VillagerModel::Profession>(i);
            if (profession == VillagerModel::Profession::Nitwit || !adultModels[i]) continue;
            const std::string jobPath = std::string("assets/textures/entity/villager/profession/")
                + VillagerModel::professionName(profession) + ".png";
            LoadedImage jobSkin;
            if (!loadPngRgba(jobPath.c_str(), jobSkin) || jobSkin.width != adultSkin.width
                || jobSkin.height != adultSkin.height) {
                continue;
            }
            for (std::size_t level = 0; level < 4; ++level) {
                if (!haveBadge[level]) continue;
                LoadedImage skin = adultSkin;
                applyOverlay(skin, jobSkin);
                applyOverlay(skin, badges[level]);
                auto model = std::make_unique<SkinModel>(skin, villagerParts(), PixelScale);
                if (model->isValid()) levelModels[i][level] = std::move(model);
            }
        }
    }
"""

OLD_GET = """const SkinModel* get(Profession profession) {
    const SkinModel* model = adultModels[slot(profession)].get();
    return model ? model : adultModels[slot(Profession::None)].get();
}"""
NEW_GET = """const SkinModel* get(Profession profession, int level) {
    if (level >= 2) {   // VILLAGER_LEVELS: the badge of the level (2 = iron ... 5 = diamond)
        const std::size_t index = static_cast<std::size_t>(std::min(level, 5) - 2);
        const SkinModel* leveled = levelModels[slot(profession)][index].get();
        if (leveled != nullptr) return leveled;
    }
    const SkinModel* model = adultModels[slot(profession)].get();
    return model ? model : adultModels[slot(Profession::None)].get();
}"""


def patch_model_cpp(t):
    t = rep(t, "std::array<std::unique_ptr<SkinModel>, slot(VillagerModel::Profession::Count)> adultModels;\n",
            "std::array<std::unique_ptr<SkinModel>, slot(VillagerModel::Profession::Count)> adultModels;\n"
            "// VILLAGER_LEVELS: the same skins with the level 2..5 badges\n"
            "std::array<std::array<std::unique_ptr<SkinModel>, 4>, slot(VillagerModel::Profession::Count)>\n"
            "    levelModels;\n", "VillagerModel.cpp declaration")
    t = rep(t, "        if (model->isValid()) adultModels[i] = std::move(model);\n    }\n",
            "        if (model->isValid()) adultModels[i] = std::move(model);\n    }\n" + LEVEL_LOOP,
            "VillagerModel.cpp level skins")
    t = rep(t, "    for (auto& model : adultModels) model.reset();\n",
            "    for (auto& model : adultModels) model.reset();\n"
            "    for (auto& models : levelModels) {\n"
            "        for (auto& model : models) model.reset();\n"
            "    }\n", "VillagerModel.cpp shutdown")
    return rep(t, OLD_GET, NEW_GET, "VillagerModel.cpp get")


# ---- Villager.cpp --------------------------------------------------------------------------
def patch_villager_cpp(t):
    return rep(t, "VillagerModel::get(professionValue)",
               "VillagerModel::get(professionValue, traderState.level)", "Villager.cpp draw")


# ---- main.cpp: Shift + F2 ------------------------------------------------------------------
OLD_SPAWN = "entityManager.spawn(std::make_unique<Villager>(spawnPoint()));\n"
NEW_SPAWN = """const bool spawnFarmer = glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS
                    || glfwGetKey(window, GLFW_KEY_RIGHT_SHIFT) == GLFW_PRESS;   // Shift+F2: a farmer
                entityManager.spawn(std::make_unique<Villager>(
                    spawnPoint(), false,
                    spawnFarmer ? VillagerModel::Profession::Farmer
                                : VillagerModel::Profession::None));
"""


def patch_main(t):
    return rep(t, OLD_SPAWN, NEW_SPAWN, "main.cpp F2 spawn")


EDITS = ((F_MODEL_HPP, patch_model_hpp), (F_MODEL_CPP, patch_model_cpp),
         (F_VILLAGER_CPP, patch_villager_cpp), (F_MAIN, patch_main))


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
    for f, _ in EDITS + ((F_VILLAGER_HPP, None),):
        if not f.exists():
            raise SystemExit(f"{f} not found - run from the project root")
    if "traderState" not in F_VILLAGER_HPP.read_text(encoding="utf-8"):
        raise SystemExit("Run apply_villager_trading.py first.")
    if "levelModels" in F_MODEL_CPP.read_text(encoding="utf-8"):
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
Try it: Shift+F2 spawns a farmer. Trade with it (a few sales of crops) and watch the badge
change when it reaches Apprentice. F2 alone spawns a villager without a job.""")


if __name__ == "__main__":
    main()
