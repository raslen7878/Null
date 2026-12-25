#!/usr/bin/env python3
"""NOTE_SOUND: pitched sounds for the note block.
 * SoundManager.hpp/.cpp: Voice gets `rate` + `position` (a voice with rate != 1 is played with
   linear interpolation, other voices are mixed exactly as before), new
   `void playNote(int instrument, int note, float gain = 1.0f)` (instrument 0..15, note 0..24;
   pitch = 2^((note-12)/12)) and the 16 samples assets/audio/blocks/note/*.ogg are loaded.
Instruments: 0 harp, 1 bd, 2 snare, 3 hat, 4 bass, 5 flute, 6 bell, 7 guitar, 8 icechime,
9 xylobone, 10 iron_xylophone, 11 cow_bell, 12 didgeridoo, 13 bit, 14 banjo, 15 pling.
Run from the project root. Atomic, idempotent (marker NOTE_SOUND), backups *.before_note_sound."""
import sys
from pathlib import Path

MARK = "NOTE_SOUND"

def locate(name):
    hits = [h for h in Path.cwd().rglob(name)
            if not any(p.startswith("build") for p in h.parts) and ".git" not in h.parts
            and ".before" not in h.name and h.parent.name == "src"]
    if len(hits) != 1:
        sys.exit(f"{MARK}: nothing changed. {name}: {len(hits)} candidates (expected 1) - run from the project root.")
    return hits[0]

def rep(t, old, new, label):
    n = t.count(old)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1)")
    return t.replace(old, new, 1)

def t_hpp(t):
    t = rep(t, "        float gainRight{0.0f};\n    };",
            "        float gainRight{0.0f};\n"
            f"        float rate{{1.0f}};      // {MARK}: playback speed (1 = normal)\n"
            "        double position{0.0};   // frame position of a pitched voice\n    };", "Voice")
    t = rep(t, "    void playBarrel(bool open);\n",
            "    void playBarrel(bool open);\n"
            f"    // {MARK}: instrument 0..15, note 0..24 (12 = the normal pitch)\n"
            "    void playNote(int instrument, int note, float gain = 1.0f);\n", "public")
    t = rep(t, "    SampleSet pumpkinCarveSamples;\n",
            "    SampleSet pumpkinCarveSamples;\n"
            f"    std::array<SampleSet, 16> noteSamples;   // {MARK}\n", "member")
    return t

NOTE_FILES = ["harp", "bd", "snare", "hat", "bass", "flute", "bell", "guitar",
              "icechime", "xylobone", "iron_xylophone", "cow_bell", "didgeridoo", "bit",
              "banjo", "pling"]
LOAD = f'''    // {MARK}: assets/audio/blocks/note/<instrument>.ogg
    {{
        static const char* const noteNames[16] = {{{", ".join('"%s"' % n for n in NOTE_FILES)}}};
        for (int i = 0; i < 16; ++i) {{
            noteSamples[static_cast<std::size_t>(i)].variants.clear();
            const std::filesystem::path path =
                audioDirectory / "blocks" / "note" / (std::string(noteNames[i]) + ".ogg");
            Sample sample;
            if (std::filesystem::exists(path) && loadOgg(path, sample))
                noteSamples[static_cast<std::size_t>(i)].variants.push_back(std::move(sample));
            else std::cerr << "Warning: could not load note sound '" << path.string() << "'\\n";
        }}
    }}
'''
PLAY = f'''// {MARK}
void SoundManager::playNote(int instrument, int note, float gain) {{
    if (audioDevice == 0 || volume <= 0.0f) return;
    if (instrument < 0 || instrument > 15) instrument = 0;
    note = std::max(0, std::min(24, note));
    SampleSet& set = noteSamples[static_cast<std::size_t>(instrument)];
    if (set.variants.empty()) return;
    SDL_LockAudioDevice(audioDevice);
    auto voice = std::find_if(voices.begin(), voices.end(),
                              [](const Voice& current) {{ return current.sample == nullptr; }});
    if (voice == voices.end()) {{
        voice = std::min_element(voices.begin(), voices.end(),
            [](const Voice& first, const Voice& second) {{ return first.frame > second.frame; }});
    }}
    *voice = Voice{{}};
    voice->sample = &set.variants[0];
    voice->gainLeft = volume * gain;
    voice->gainRight = volume * gain;
    voice->rate = std::pow(2.0f, static_cast<float>(note - 12) / 12.0f);
    SDL_UnlockAudioDevice(audioDevice);
}}

void SoundManager::playDoor(bool open) {{'''
MIX = f'''        // {MARK}: a pitched voice (note block) is resampled with linear interpolation
        if (voice.rate != 1.0f) {{
            const std::size_t frames = sampleCount / 2;
            std::size_t pos = 0;
            while (pos + 1 < outputSamples) {{
                const std::size_t i0 = static_cast<std::size_t>(voice.position);
                if (i0 >= frames) break;
                const std::size_t i1 = std::min(i0 + 1, frames - 1);
                const float t = static_cast<float>(voice.position - static_cast<double>(i0));
                const float left = voice.sample->stereoPcm[i0 * 2] * (1.0f - t)
                                 + voice.sample->stereoPcm[i1 * 2] * t;
                const float right = voice.sample->stereoPcm[i0 * 2 + 1] * (1.0f - t)
                                  + voice.sample->stereoPcm[i1 * 2 + 1] * t;
                output[pos] = static_cast<std::int16_t>(clampSample(
                    static_cast<int>(output[pos]) + static_cast<int>(left * voice.gainLeft)));
                output[pos + 1] = static_cast<std::int16_t>(clampSample(
                    static_cast<int>(output[pos + 1]) + static_cast<int>(right * voice.gainRight)));
                pos += 2;
                voice.position += voice.rate;
            }}
            voice.frame = static_cast<std::size_t>(voice.position);
            if (voice.position >= static_cast<double>(frames)) voice = {{}};
            continue;
        }}
'''

def t_cpp(t):
    t = rep(t, "    loadFlatGroup(pumpkinCarveSamples, \"pumpkin/carve\", \"carve\");\n",
            "    loadFlatGroup(pumpkinCarveSamples, \"pumpkin/carve\", \"carve\");\n" + LOAD, "load")
    t = rep(t, "void SoundManager::playDoor(bool open) {", PLAY, "play")
    t = rep(t, "        const std::size_t sampleCount = voice.sample->stereoPcm.size();\n        std::size_t outputIndex = 0;\n",
            "        const std::size_t sampleCount = voice.sample->stereoPcm.size();\n" + MIX + "        std::size_t outputIndex = 0;\n", "mix")
    return t

def main():
    plan = [(locate("SoundManager.hpp"), t_hpp), (locate("SoundManager.cpp"), t_cpp)]
    new, done = {}, 0
    for path, fn in plan:
        text = path.read_text(encoding="utf-8")
        if MARK in text:
            done += 1
            continue
        try:
            new[path] = fn(text)
        except ValueError as e:
            sys.exit(f"{MARK}: nothing changed. {path.name}: {e}")
    if done == len(plan):
        print(f"{MARK}: already applied."); return
    if done:
        sys.exit(f"{MARK}: partly applied - restore the *.before_note_sound files first.")
    for path, text in new.items():
        bk = path.with_name(path.name + ".before_note_sound")
        if not bk.exists(): bk.write_bytes(path.read_bytes())
        path.write_text(text, encoding="utf-8")
        print("changed:", path)
    print(f"{MARK}: done. Rebuild.")

main()
