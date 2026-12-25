#!/usr/bin/env python3
"""REDSTONE_DROWNED_HOLD: a Drowned that carries a trident
 - holds the real 3D trident model in its right hand (raised overhead while it has a target,
   like the vanilla throwing pose), and
 - drops it when it dies (35 % of the carriers; change DROP_CHANCE below / in the code).
Edits src/DroppedItems.hpp, src/DroppedItems.cpp and the Zombie.cpp of the project.
Needs apply_drowned_trident.py and apply_trident_thirdperson.py applied first.
Run from the project root.  --dry-run supported."""
import pathlib, re, sys

MARK = "REDSTONE_DROWNED_HOLD"
DRY = "--dry-run" in sys.argv

zl = list(pathlib.Path("src").rglob("Zombie.cpp"))
if len(zl) != 1:
    print(f"{MARK}: nothing changed. Zombie.cpp found {len(zl)} times under src/ (expected 1)."); sys.exit(1)
paths = {"hpp": pathlib.Path("src/DroppedItems.hpp"), "cpp": pathlib.Path("src/DroppedItems.cpp"), "zom": zl[0]}
for p in paths.values():
    if not p.exists():
        print(f"{MARK}: nothing changed. {p} not found (run from the project root)."); sys.exit(1)
old = {k: p.read_text(encoding="utf-8") for k, p in paths.items()}
if all(MARK in v for v in old.values()):
    print(f"{MARK}: already applied, nothing to do."); sys.exit(0)
if any(MARK in v for v in old.values()):
    print(f"{MARK}: nothing changed. applied in only some files - restore the .before_drownedhold backups first."); sys.exit(1)
if "REDSTONE_TRIDENT_3P_HELPER" not in old["cpp"]:
    print(f"{MARK}: nothing changed. apply_trident_thirdperson.py must be applied first."); sys.exit(1)
if "REDSTONE_DROWNED_TRIDENT" not in old["zom"]:
    print(f"{MARK}: nothing changed. apply_drowned_trident.py must be applied first."); sys.exit(1)
new = dict(old)


def sub1(key, pattern, repl, what, flags=re.M):
    found = list(re.finditer(pattern, new[key], flags))
    if len(found) != 1:
        print(f"{MARK}: nothing changed. anchor '{what}' found {len(found)} times in {paths[key].name} (expected 1).")
        sys.exit(1)
    m = found[0]
    new[key] = new[key][:m.start()] + repl(m) + new[key][m.end():]


# ---- DroppedItems.hpp: public free function
sub1("hpp", r"^bool saveDroppedItems\(",
     lambda m: f"// {MARK}: draws the held-trident model with an already positioned model matrix\n"
               f"// (hand matrix of a mob). The shader program must already have projection / view set.\n"
               f"void drawHeldTridentModel(GLuint program, const Mat4& model);\n\n" + m.group(0), "saveDroppedItems")

# ---- DroppedItems.cpp: the function
FUNC = f'''// {MARK}
void drawHeldTridentModel(GLuint program, const Mat4& model) {{
    if (!buildHeldTrident())
        return;
    glUseProgram(program);
    const GLint modelLoc = glGetUniformLocation(program, "model");
    const GLint foliageLoc = glGetUniformLocation(program, "foliageUvBounds");
    const GLint jungleLoc = glGetUniformLocation(program, "jungleFoliageUvBounds");
    const GLint acaciaLoc = glGetUniformLocation(program, "acaciaFoliageUvBounds");
    GLfloat savedModel[16]{{}}, savedF[4]{{}}, savedJ[4]{{}}, savedA[4]{{}};
    GLint previousTexture = 0;
    glGetUniformfv(program, modelLoc, savedModel);
    glGetUniformfv(program, foliageLoc, savedF);
    glGetUniformfv(program, jungleLoc, savedJ);
    glGetUniformfv(program, acaciaLoc, savedA);
    glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);
    glUniform4f(foliageLoc, -1.0f, -1.0f, -1.0f, -1.0f);
    glUniform4f(jungleLoc, -1.0f, -1.0f, -1.0f, -1.0f);
    glUniform4f(acaciaLoc, -1.0f, -1.0f, -1.0f, -1.0f);
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, g_heldTrident.texture);
    glBindVertexArray(g_heldTrident.vao);
    glVertexAttrib1f(4, 1.0f);
    glVertexAttrib4f(5, 1.0f, 1.0f, 1.0f, 0.0f);
    glUniformMatrix4fv(modelLoc, 1, GL_FALSE, model.value.data());
    glDrawArrays(GL_TRIANGLES, 0, g_heldTrident.count);
    glBindVertexArray(0);
    glUniformMatrix4fv(modelLoc, 1, GL_FALSE, savedModel);
    glUniform4fv(foliageLoc, 1, savedF);
    glUniform4fv(jungleLoc, 1, savedJ);
    glUniform4fv(acaciaLoc, 1, savedA);
    glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
}}

'''
sub1("cpp", r"^void DroppedItems::drawHeld\(", lambda m: FUNC + m.group(0), "drawHeld")

# ---- Zombie.cpp
sub1("zom", r"^#include \"Player\.hpp\"\n", lambda m: m.group(0) + f'#include "DroppedItems.hpp" // {MARK}\n', "include Player.hpp")
sub1("zom", r"^([ \t]*)static std::mt19937 lootRandom\{[^\n]*\n",
     lambda m: m.group(0) +
     f"{m.group(1)}// {MARK}: a Drowned that carried a trident may drop it\n"
     f"{m.group(1)}if (hasTrident && std::uniform_real_distribution<float>(0.0f, 1.0f)(lootRandom) < 0.35f) // DROP_CHANCE\n"
     f"{m.group(1)}    pendingDrops.push_back({{Block::Air, 1, ToolType::None, 0, CraftItem::Trident}});\n",
     "lootRandom")
sub1("zom", r"^([ \t]*)angles\[ZombieModel::LeftArm\] = -90\.0f - armSway;\n",
     lambda m: m.group(0) +
     f"{m.group(1)}const bool raisedTrident = hasTrident && hasTarget() && !dying; // {MARK}\n"
     f"{m.group(1)}if (raisedTrident) // vanilla THROW_SPEAR: the right arm goes straight up\n"
     f"{m.group(1)}    angles[ZombieModel::RightArm] = -170.0f + armSway * 0.3f;\n", "left arm angle")
sub1("zom", r"^([ \t]*)model->draw\(shaderProgram, position, yaw, angles\.data\(\), angles\.size\(\), flash, roll,\s*yawAngles\.data\(\), nullptr\);\n",
     lambda m: (f"{m.group(1)}std::vector<Mat4> mobPartModels; // {MARK}\n"
                f"{m.group(1)}model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,\n"
                f"{m.group(1)}            yawAngles.data(), nullptr, 0.0f, Vec3{{0.0f, 0.0f, 0.0f}},\n"
                f"{m.group(1)}            Vec3{{0.0f, 0.0f, 0.0f}}, Vec3{{1.0f, 1.0f, 1.0f}}, Vec3{{1.0f, 0.1f, 0.1f}}, nullptr,\n"
                f"{m.group(1)}            &mobPartModels);\n"
                f"{m.group(1)}if (hasTrident && !dying && mobPartModels.size() > static_cast<std::size_t>(ZombieModel::RightArm)) {{ // {MARK}\n"
                f"{m.group(1)}    // the zombie's arm is 0.9375 of the player's; the hand sits 1 px in, 10 px down, 2 px forward\n"
                f"{m.group(1)}    Mat4 armScale = Mat4::identity();\n"
                f"{m.group(1)}    armScale.value[0] = 0.9375f;\n"
                f"{m.group(1)}    armScale.value[5] = 0.9375f;\n"
                f"{m.group(1)}    armScale.value[10] = 0.9375f;\n"
                f"{m.group(1)}    Mat4 itemToArm{{}};\n"
                f"{m.group(1)}    itemToArm.value = {{-1.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 1.0f, 0.0f,\n"
                f"{m.group(1)}                       0.0f, 1.0f, 0.0f, 0.0f, -1.0f / 16.0f, -10.0f / 16.0f, 2.0f / 16.0f, 1.0f}};\n"
                f"{m.group(1)}    const float flip = raisedTrident ? 180.0f : 0.0f;\n"
                f"{m.group(1)}    const Mat4 handModel = mobPartModels[ZombieModel::RightArm] * armScale * itemToArm *\n"
                f"{m.group(1)}                           rotationXMatrix(flip) *\n"
                f"{m.group(1)}                           Mat4::translationYaw(Vec3{{0.0f, 0.0f, 0.0f}}, 60.0f) *\n"
                f"{m.group(1)}                           translationMatrix(Vec3{{0.0f, 10.0f / 16.0f, 0.0f}});\n"
                f"{m.group(1)}    drawHeldTridentModel(shaderProgram, handModel);\n"
                f"{m.group(1)}}}\n"), "model->draw")

if DRY:
    print(f"{MARK}: dry-run OK."); sys.exit(0)
for k, p in paths.items():
    b = p.parent / (p.name + ".before_drownedhold")
    if not b.exists():
        b.write_text(old[k], encoding="utf-8")
    p.write_text(new[k], encoding="utf-8")
print(f"{MARK}: done. Next: cbuild")
