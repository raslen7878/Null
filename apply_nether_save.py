#!/usr/bin/env python3
"""Saves the Nether (changed chunks and portals) inside the world folder.

Usage (from the project root):  python3 apply_nether_save.py
All edits are checked first; nothing is written if one of them does not match.
Backups: <file>.nsavebak
"""
import re
import shutil
import sys
from pathlib import Path

MARKER = "NETHER_SAVE"
HPP = "nether/NetherGame.hpp"
GAME = "nether/NetherGame.cpp"
MAIN = "src/main.cpp"

HELPERS = r'''// NETHER_SAVE: every chunk the player changed, kept for the whole session and written to disk.
using NetherChunkMap =
    std::unordered_map<ChunkPosition, std::unique_ptr<nether::Chunk>, ChunkPositionHash>;

NetherChunkMap& netherEditedChunks() {
    static NetherChunkMap chunks;
    return chunks;
}

constexpr std::uint32_t NetherSaveMagic = 0x3148544E; // "NTH1"
constexpr std::uint32_t NetherSaveLimit = 100000;     // sanity limit for a damaged file

template <typename T> void netherWrite(std::ostream& out, const T& value) {
    out.write(reinterpret_cast<const char*>(&value), sizeof(T));
}

template <typename T> bool netherRead(std::istream& in, T& value) {
    return static_cast<bool>(in.read(reinterpret_cast<char*>(&value), sizeof(T)));
}

bool readNetherSave(const std::filesystem::path& path, std::vector<PortalSite>& sites,
                    NetherChunkMap& chunks) {
    std::ifstream in(path, std::ios::binary);
    std::uint32_t magic = 0, siteCount = 0, chunkCount = 0;
    if (!netherRead(in, magic) || magic != NetherSaveMagic || !netherRead(in, siteCount) ||
        siteCount > NetherSaveLimit)
        return false;
    for (std::uint32_t i = 0; i < siteCount; ++i) {
        PortalSite site{};
        std::uint8_t built = 0;
        if (!netherRead(in, site.x) || !netherRead(in, site.y) || !netherRead(in, site.z) ||
            !netherRead(in, site.ox) || !netherRead(in, site.oy) || !netherRead(in, site.oz) ||
            !netherRead(in, built))
            return false;
        site.built = built != 0;
        sites.push_back(site);
    }
    if (!netherRead(in, chunkCount) || chunkCount > NetherSaveLimit)
        return false;
    std::vector<char> blocks(static_cast<std::size_t>(nether::Chunk::Size) * nether::Chunk::Height *
                             nether::Chunk::Size);
    for (std::uint32_t i = 0; i < chunkCount; ++i) {
        std::int32_t cx = 0, cz = 0;
        if (!netherRead(in, cx) || !netherRead(in, cz) ||
            !in.read(blocks.data(), static_cast<std::streamsize>(blocks.size())))
            return false;
        auto chunk = std::make_unique<nether::Chunk>(cx, cz);
        std::size_t next = 0;
        for (int y = 0; y < nether::Chunk::Height; ++y)
            for (int z = 0; z < nether::Chunk::Size; ++z)
                for (int x = 0; x < nether::Chunk::Size; ++x)
                    chunk->set(x, y, z,
                               static_cast<nether::Block>(
                                   static_cast<unsigned char>(blocks[next++])));
        chunks[{cx, cz}] = std::move(chunk);
    }
    return true;
}

// Called on entering: reads the file of this world once per world.
void loadNether(const std::string& directory) {
    static std::string loaded;
    if (directory.empty() || directory == loaded)
        return;
    loaded = directory;
    portalSites().clear();
    netherEditedChunks().clear();
    const std::filesystem::path path = std::filesystem::path(directory) / "nether.dat";
    std::error_code error;
    if (!std::filesystem::exists(path, error))
        return;
    std::vector<PortalSite> sites;
    NetherChunkMap chunks;
    if (!readNetherSave(path, sites, chunks)) {
        // keep the damaged file aside, so the next save does not destroy it
        std::cerr << "[Nether] could not read " << path.string() << " (kept as nether.dat.bad)\n";
        std::filesystem::rename(path, path.string() + ".bad", error);
        return;
    }
    portalSites() = std::move(sites);
    netherEditedChunks() = std::move(chunks);
}

// Called on leaving. Writes to a temporary file first, then replaces the old one.
void saveNether(const std::string& directory) {
    if (directory.empty())
        return;
    const std::filesystem::path path = std::filesystem::path(directory) / "nether.dat";
    const std::filesystem::path temporary = path.string() + ".tmp";
    {
        std::ofstream out(temporary, std::ios::binary | std::ios::trunc);
        netherWrite(out, NetherSaveMagic);
        netherWrite(out, static_cast<std::uint32_t>(portalSites().size()));
        for (const PortalSite& site : portalSites()) {
            netherWrite(out, site.x);
            netherWrite(out, site.y);
            netherWrite(out, site.z);
            netherWrite(out, site.ox);
            netherWrite(out, site.oy);
            netherWrite(out, site.oz);
            netherWrite(out, static_cast<std::uint8_t>(site.built ? 1 : 0));
        }
        netherWrite(out, static_cast<std::uint32_t>(netherEditedChunks().size()));
        for (const auto& [position, chunk] : netherEditedChunks()) {
            netherWrite(out, static_cast<std::int32_t>(position.x));
            netherWrite(out, static_cast<std::int32_t>(position.z));
            for (int y = 0; y < nether::Chunk::Height; ++y)
                for (int z = 0; z < nether::Chunk::Size; ++z)
                    for (int x = 0; x < nether::Chunk::Size; ++x)
                        netherWrite(out, static_cast<std::uint8_t>(chunk->get(x, y, z)));
        }
        if (!out.flush()) {
            std::cerr << "[Nether] could not save " << temporary.string() << "\n";
            return;
        }
    }
    std::error_code error;
    std::filesystem::rename(temporary, path, error);
    if (error)
        std::cerr << "[Nether] could not save " << path.string() << ": " << error.message() << "\n";
}

'''

files, errors = {}, []


def edit(name, pattern, new, where="after"):
    text = files.setdefault(name, Path(name).read_text(encoding="utf-8"))
    found = list(re.finditer(pattern, text))
    if len(found) != 1:
        errors.append(f"{name}: found {len(found)} times: {pattern[:60]}")
        return
    a, b = found[0].span()
    if where == "after":
        files[name] = text[:b] + new + text[b:]
    elif where == "before":
        files[name] = text[:a] + new + text[a:]
    else:
        files[name] = text[:a] + new + text[b:]


def main():
    for name in (HPP, GAME, MAIN):
        if not Path(name).is_file():
            sys.exit(f"{name} not found: run the script from the project root.")
    if MARKER in Path(GAME).read_text(encoding="utf-8"):
        print("Already applied, nothing to do.")
        return

    edit(HPP, r"#include <cstddef>\n", "#include <string>\n")
    edit(HPP, r"bool\s+hasEntry\s*\{\s*false\s*\}\s*;",
         "\n    std::string saveDirectory; // NETHER_SAVE: the world folder (empty = do not save)")

    edit(GAME, r"#include <algorithm>[^\n]*\n",
         "#include <filesystem>\n#include <fstream>\n#include <string>\n#include <system_error>\n")
    edit(GAME, r"int\s+nether::runGame\s*\(", HELPERS, "before")
    edit(GAME, r"Application\s+application\s*;",
         "if (link != nullptr) loadNether(link->saveDirectory); // NETHER_SAVE\n\n    ", "before")
    edit(GAME, r"static\s+std::unordered_map<\s*ChunkPosition\s*,\s*std::unique_ptr<nether::Chunk>\s*,"
               r"\s*ChunkPositionHash\s*>\s*persistentEditedChunks\s*;\s*auto&\s*editedChunks\s*=\s*"
               r"persistentEditedChunks\s*;",
         "auto& editedChunks = netherEditedChunks(); // NETHER_SAVE", "replace")
    edit(GAME, r"editedChunks\[entry\.first\]\s*=\s*std::move\(entry\.second\.data\)\s*;\s*\}",
         "\n    if (link != nullptr) saveNether(link->saveDirectory); // NETHER_SAVE")

    edit(MAIN, r"netherLink\.hasEntry\s*=\s*true\s*;",
         "\n                netherLink.saveDirectory = worldDirectory.string(); // NETHER_SAVE")

    if errors:
        sys.exit("Nothing changed:\n  " + "\n  ".join(errors))
    for name, text in files.items():
        shutil.copy2(name, name + ".nsavebak")
        Path(name).write_text(text, encoding="utf-8")
    print("Done: " + ", ".join(files))


if __name__ == "__main__":
    main()
