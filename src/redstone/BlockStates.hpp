#pragma once

#include "Chunk.hpp"
// Included by Chunk.hpp after the stable Block enum. Keep state encoding helpers here
// so inventory, placement, rendering and simulation share one definition.
namespace redstone {

enum class LeverMount : int {
    FloorX,
    FloorZ,
    CeilingX,
    CeilingZ,
    WallNorth,
    WallEast,
    WallSouth,
    WallWest
};

enum class RepeaterFacing : int { North, East, South, West };
enum class DustMount : int { North, East, South, West };
enum class ComparatorMode : int { Compare, Subtract };
enum class TorchMount : int { Floor, WallNorth, WallEast, WallSouth, WallWest };
enum class ButtonVariant : int {
    Oak,
    Spruce,
    Birch,
    Jungle,
    Acacia,
    DarkOak,
    Mangrove,
    Cherry,
    PaleOak,
    Bamboo,
    Crimson,
    Warped,
    PolishedBlackstone,
    Stone
};
enum class PressurePlateVariant : int {
    Oak,
    Spruce,
    Birch,
    Jungle,
    Acacia,
    DarkOak,
    Mangrove,
    Cherry,
    PaleOak,
    Bamboo,
    Crimson,
    Warped,
    PolishedBlackstone,
    Stone,
    LightWeighted,
    HeavyWeighted
};

inline constexpr int RedstoneSignalMax = 15;

inline bool isWallDust(Block block) {
    return block >= Block::RedstoneWallDustState0 && block <= Block::RedstoneWallDustStateLast;
}

inline bool isRedstoneDust(Block block) {
    return (block >= Block::RedstoneDust0 && block <= Block::RedstoneDust15) || isWallDust(block);
}

inline int dustStrength(Block block) {
    if (isWallDust(block))
        return (static_cast<int>(block) - static_cast<int>(Block::RedstoneWallDustState0)) % 16;
    return block >= Block::RedstoneDust0 && block <= Block::RedstoneDust15
               ? static_cast<int>(block) - static_cast<int>(Block::RedstoneDust0)
               : 0;
}

inline Block dustBlock(int strength) {
    const int clamped = strength < 0                   ? 0
                        : strength > RedstoneSignalMax ? RedstoneSignalMax
                                                       : strength;
    return static_cast<Block>(static_cast<int>(Block::RedstoneDust0) + clamped);
}

inline DustMount dustMount(Block block) {
    return static_cast<DustMount>(
        (static_cast<int>(block) - static_cast<int>(Block::RedstoneWallDustState0)) / 16);
}

inline constexpr Block wallDustBlock(DustMount mount, int strength) {
    const int facing = static_cast<int>(mount) & 3;
    const int power = strength < 0                   ? 0
                      : strength > RedstoneSignalMax ? RedstoneSignalMax
                                                     : strength;
    return static_cast<Block>(static_cast<int>(Block::RedstoneWallDustState0) + facing * 16 +
                              power);
}

inline Block dustBlockLike(Block block, int strength) {
    return isWallDust(block) ? wallDustBlock(dustMount(block), strength) : dustBlock(strength);
}

inline bool isRedstoneLever(Block block) {
    return block >= Block::RedstoneLeverFloorXOff && block <= Block::RedstoneLeverWallWestOn;
}

inline LeverMount leverMount(Block block) {
    if (!isRedstoneLever(block))
        return LeverMount::FloorX;
    return static_cast<LeverMount>(
        (static_cast<int>(block) - static_cast<int>(Block::RedstoneLeverFloorXOff)) / 2);
}

inline bool leverPowered(Block block) {
    return isRedstoneLever(block) &&
           ((static_cast<int>(block) - static_cast<int>(Block::RedstoneLeverFloorXOff)) & 1) != 0;
}

inline Block leverBlock(LeverMount mount, bool powered) {
    return static_cast<Block>(static_cast<int>(Block::RedstoneLeverFloorXOff) +
                              static_cast<int>(mount) * 2 + (powered ? 1 : 0));
}

inline Block toggleLever(Block block) {
    return isRedstoneLever(block) ? leverBlock(leverMount(block), !leverPowered(block)) : block;
}

inline void supportOffset(LeverMount mount, int& x, int& y, int& z) {
    x = 0;
    y = 0;
    z = 0;
    switch (mount) {
    case LeverMount::FloorX:
    case LeverMount::FloorZ:
        y = -1;
        break;
    case LeverMount::CeilingX:
    case LeverMount::CeilingZ:
        y = 1;
        break;
    case LeverMount::WallNorth:
        z = -1;
        break;
    case LeverMount::WallEast:
        x = 1;
        break;
    case LeverMount::WallSouth:
        z = 1;
        break;
    case LeverMount::WallWest:
        x = -1;
        break;
    }
}

// Relative location of the block that physically supports this lever.
inline void leverSupportOffset(Block block, int& x, int& y, int& z) {
    supportOffset(leverMount(block), x, y, z);
}

inline bool isRedstoneLamp(Block block) {
    return block == Block::RedstoneLamp || block == Block::RedstoneLampLit;
}

inline bool isRepeater(Block block) {
    return block >= Block::RedstoneRepeaterState0 && block <= Block::RedstoneRepeaterStateLast;
}
inline constexpr Block repeaterBlock(RepeaterFacing facing, int delay, bool powered) {
    const int facingIndex = static_cast<int>(facing) & 3;
    const int delayIndex = delay < 1 ? 0 : delay > 4 ? 3 : delay - 1;
    const int state = (facingIndex * 4 + delayIndex) * 2 + (powered ? 1 : 0);
    return static_cast<Block>(static_cast<int>(Block::RedstoneRepeaterState0) + state);
}
inline RepeaterFacing repeaterFacing(Block block) {
    return static_cast<RepeaterFacing>(
        (static_cast<int>(block) - static_cast<int>(Block::RedstoneRepeaterState0)) / 8);
}
inline int repeaterDelay(Block block) {
    return ((static_cast<int>(block) - static_cast<int>(Block::RedstoneRepeaterState0)) / 2) % 4 +
           1;
}
inline bool repeaterPowered(Block block) {
    return isRepeater(block) &&
           ((static_cast<int>(block) - static_cast<int>(Block::RedstoneRepeaterState0)) & 1) != 0;
}
inline Block cycleRepeaterDelay(Block block) {
    return isRepeater(block) ? repeaterBlock(repeaterFacing(block), repeaterDelay(block) % 4 + 1,
                                             repeaterPowered(block))
                             : block;
}

inline bool isRedstoneTorch(Block block) {
    return block >= Block::RedstoneTorchState0 && block <= Block::RedstoneTorchStateLast;
}
inline constexpr Block redstoneTorchBlock(TorchMount mount, bool lit) {
    return static_cast<Block>(static_cast<int>(Block::RedstoneTorchState0) +
                              static_cast<int>(mount) * 2 + (lit ? 1 : 0));
}
inline TorchMount redstoneTorchMount(Block block) {
    return static_cast<TorchMount>(
        (static_cast<int>(block) - static_cast<int>(Block::RedstoneTorchState0)) / 2);
}
inline bool redstoneTorchLit(Block block) {
    return isRedstoneTorch(block) &&
           ((static_cast<int>(block) - static_cast<int>(Block::RedstoneTorchState0)) & 1) != 0;
}

inline bool isRedstoneButton(Block block) {
    return block >= Block::RedstoneButtonState0 && block <= Block::RedstoneButtonStateLast;
}
inline constexpr Block redstoneButtonBlock(ButtonVariant variant, LeverMount mount, bool pressed) {
    const int state =
        (static_cast<int>(variant) * 8 + static_cast<int>(mount)) * 2 + (pressed ? 1 : 0);
    return static_cast<Block>(static_cast<int>(Block::RedstoneButtonState0) + state);
}
inline ButtonVariant buttonVariant(Block block) {
    return static_cast<ButtonVariant>(
        (static_cast<int>(block) - static_cast<int>(Block::RedstoneButtonState0)) / 16);
}
inline LeverMount buttonMount(Block block) {
    return static_cast<LeverMount>(
        ((static_cast<int>(block) - static_cast<int>(Block::RedstoneButtonState0)) / 2) % 8);
}
inline bool buttonPressed(Block block) {
    return isRedstoneButton(block) &&
           ((static_cast<int>(block) - static_cast<int>(Block::RedstoneButtonState0)) & 1) != 0;
}

inline bool isRedstonePressurePlate(Block block) {
    return block >= Block::RedstonePressurePlateState0 &&
           block <= Block::RedstonePressurePlateStateLast;
}
inline constexpr Block pressurePlateBlock(PressurePlateVariant variant, int strength) {
    const int clamped = strength < 0 ? 0 : strength > 15 ? 15 : strength;
    return static_cast<Block>(static_cast<int>(Block::RedstonePressurePlateState0) +
                              static_cast<int>(variant) * 16 + clamped);
}
inline PressurePlateVariant pressurePlateVariant(Block block) {
    return static_cast<PressurePlateVariant>(
        (static_cast<int>(block) - static_cast<int>(Block::RedstonePressurePlateState0)) / 16);
}
inline int pressurePlateStrength(Block block) {
    return isRedstonePressurePlate(block)
               ? (static_cast<int>(block) - static_cast<int>(Block::RedstonePressurePlateState0)) %
                     16
               : 0;
}
inline int pressurePlateVariantIndex(PressurePlateVariant variant) {
    return static_cast<int>(variant);
}
inline bool pressurePlateIsWeighted(PressurePlateVariant variant) {
    return variant == PressurePlateVariant::LightWeighted ||
           variant == PressurePlateVariant::HeavyWeighted;
}
inline bool pressurePlateDetectsItems(PressurePlateVariant variant) {
    return variant != PressurePlateVariant::Stone &&
           variant != PressurePlateVariant::PolishedBlackstone;
}

// REDSTONE_PISTON: pistons. facing: 0 down, 1 up, 2 north (-z), 3 south (+z), 4 west (-x), 5 east
// (+x).
inline bool isPiston(Block block) {
    return block >= Block::PistonState0 && block <= Block::PistonStateLast;
}
inline bool isPistonHead(Block block) {
    return block >= Block::PistonHeadState0 && block <= Block::PistonHeadStateLast;
}
inline constexpr Block pistonBlock(int facing, bool sticky, bool extended) {
    return static_cast<Block>(static_cast<int>(Block::PistonState0) +
                              ((facing % 6) * 2 + (sticky ? 1 : 0)) * 2 + (extended ? 1 : 0));
}
inline Block pistonHeadBlock(int facing, bool sticky) {
    return static_cast<Block>(static_cast<int>(Block::PistonHeadState0) + (facing % 6) * 2 +
                              (sticky ? 1 : 0));
}
inline int pistonFacing(Block block) {
    if (isPiston(block))
        return (static_cast<int>(block) - static_cast<int>(Block::PistonState0)) / 4;
    if (isPistonHead(block))
        return (static_cast<int>(block) - static_cast<int>(Block::PistonHeadState0)) / 2;
    return 0;
}
inline bool pistonSticky(Block block) {
    if (isPiston(block))
        return ((static_cast<int>(block) - static_cast<int>(Block::PistonState0)) / 2) % 2 != 0;
    if (isPistonHead(block))
        return (static_cast<int>(block) - static_cast<int>(Block::PistonHeadState0)) % 2 != 0;
    return false;
}
inline bool pistonExtended(Block block) {
    return isPiston(block) &&
           ((static_cast<int>(block) - static_cast<int>(Block::PistonState0)) & 1) != 0;
}
inline void pistonDirection(int facing, int& dx, int& dy, int& dz) {
    static constexpr int table[6][3] = {{0, -1, 0}, {0, 1, 0},  {0, 0, -1},
                                        {0, 0, 1},  {-1, 0, 0}, {1, 0, 0}};
    const int index = facing < 0 ? 0 : facing > 5 ? 5 : facing;
    dx = table[index][0];
    dy = table[index][1];
    dz = table[index][2];
}

// HOPPER_BLOCK: facing 0 = down (the spout points at the block below), 1 north (-z),
// 2 east (+x), 3 south (+z), 4 west (-x).
inline bool isHopper(Block block) {
    return block >= Block::HopperState0 && block <= Block::HopperStateLast;
}
inline Block hopperBlock(int facing) {
    return static_cast<Block>(static_cast<int>(Block::HopperState0) + (facing < 0   ? 0
                                                                       : facing > 4 ? 4
                                                                                    : facing));
}
inline int hopperFacing(Block block) {
    return isHopper(block) ? static_cast<int>(block) - static_cast<int>(Block::HopperState0) : 0;
}

// REDSTONE_NOTE_DAYLIGHT: note block (note 0..24 x powered) and daylight sensor (inverted x power).
inline bool isNoteBlock(Block block) {
    return block >= Block::NoteBlockState0 && block <= Block::NoteBlockStateLast;
}
inline constexpr Block noteBlockBlock(int note, bool powered) {
    const int clamped = note < 0 ? 0 : note > 24 ? 24 : note;
    return static_cast<Block>(static_cast<int>(Block::NoteBlockState0) + clamped * 2 +
                              (powered ? 1 : 0));
}
inline int noteBlockNote(Block block) {
    return isNoteBlock(block)
               ? (static_cast<int>(block) - static_cast<int>(Block::NoteBlockState0)) / 2
               : 0;
}
inline bool noteBlockPowered(Block block) {
    return isNoteBlock(block) &&
           ((static_cast<int>(block) - static_cast<int>(Block::NoteBlockState0)) & 1) != 0;
}
inline bool isDaylightSensor(Block block) {
    return block >= Block::DaylightSensorState0 && block <= Block::DaylightSensorStateLast;
}
inline constexpr Block daylightSensorBlock(bool inverted, int power) {
    const int clamped = power < 0 ? 0 : power > 15 ? 15 : power;
    return static_cast<Block>(static_cast<int>(Block::DaylightSensorState0) + (inverted ? 16 : 0) +
                              clamped);
}
inline int daylightSensorPower(Block block) {
    return isDaylightSensor(block)
               ? (static_cast<int>(block) - static_cast<int>(Block::DaylightSensorState0)) % 16
               : 0;
}
inline bool daylightSensorInverted(Block block) {
    return isDaylightSensor(block) &&
           (static_cast<int>(block) - static_cast<int>(Block::DaylightSensorState0)) >= 16;
}

// REDSTONE_OBSERVER_TARGET: observer (facing x powered) and target block (power 0..15).
// Observer facing = the side its eye looks at: 0 -x, 1 +x, 2 up, 3 down, 4 -z, 5 +z (same numbers
// as block faces). Its output comes out of the opposite side (the back).
inline bool isObserver(Block block) {
    return block >= Block::ObserverState0 && block <= Block::ObserverStateLast;
}
constexpr Block observerBlock(int facing, bool powered) {
    const int clamped = facing < 0 ? 0 : facing > 5 ? 5 : facing;
    return static_cast<Block>(static_cast<int>(Block::ObserverState0) + clamped * 2 +
                              (powered ? 1 : 0));
}
inline int observerFacing(Block block) {
    return isObserver(block)
               ? (static_cast<int>(block) - static_cast<int>(Block::ObserverState0)) / 2
               : 0;
}
inline bool observerPowered(Block block) {
    return isObserver(block) &&
           ((static_cast<int>(block) - static_cast<int>(Block::ObserverState0)) & 1) != 0;
}
// CRAFTER: a third kind in the dispenser family. ids = CrafterState0 + facing * 2 + triggered, the
// facing is numbered like the dispenser's (0 -x, 1 +x, 2 up, 3 down, 4 -z, 5 +z).
inline bool isCrafter(Block block) {
    return block >= Block::CrafterState0 && block <= Block::CrafterStateLast;
}
constexpr Block crafterBlock(int facing, bool triggered) {
    const int clamped = facing < 0 ? 0 : (facing > 5 ? 5 : facing);
    return static_cast<Block>(static_cast<int>(Block::CrafterState0) + clamped * 2 +
                              (triggered ? 1 : 0));
}
inline int crafterFacing(Block block) {
    return isCrafter(block) ? (static_cast<int>(block) - static_cast<int>(Block::CrafterState0)) / 2
                            : 0;
}
inline bool crafterTriggered(Block block) {
    return isCrafter(block) &&
           ((static_cast<int>(block) - static_cast<int>(Block::CrafterState0)) & 1) != 0;
}

// REDSTONE_DISPENSER: dispenser / dropper. facing = the side the mouth looks at: 0 -x, 1 +x, 2 up,
// 3 down, 4 -z, 5 +z.
inline bool isDispenser(Block block) { // CRAFTER: a crafter is a nine-slot box too
    return (block >= Block::DispenserState0 && block <= Block::DispenserStateLast) ||
           isCrafter(block);
}
constexpr Block dispenserBlock(bool dropper, int facing, bool triggered) {
    const int clamped = facing < 0 ? 0 : (facing > 5 ? 5 : facing);
    return static_cast<Block>(static_cast<int>(Block::DispenserState0) + (dropper ? 12 : 0) +
                              clamped * 2 + (triggered ? 1 : 0));
}
inline bool dispenserIsDropper(Block block) {
    return isDispenser(block) && !isCrafter(block) // CRAFTER
           && (static_cast<int>(block) - static_cast<int>(Block::DispenserState0)) >= 12;
}
inline int dispenserFacing(Block block) {
    if (isCrafter(block))
        return crafterFacing(block); // CRAFTER
    return isDispenser(block)
               ? ((static_cast<int>(block) - static_cast<int>(Block::DispenserState0)) % 12) / 2
               : 0;
}
inline bool dispenserTriggered(Block block) {
    if (isCrafter(block))
        return crafterTriggered(block); // CRAFTER
    return isDispenser(block) &&
           ((static_cast<int>(block) - static_cast<int>(Block::DispenserState0)) & 1) != 0;
}
inline void observerDirection(int facing, int& dx, int& dy, int& dz) {
    static constexpr int table[6][3] = {{-1, 0, 0}, {1, 0, 0},  {0, 1, 0},
                                        {0, -1, 0}, {0, 0, -1}, {0, 0, 1}};
    const int index = facing < 0 ? 0 : facing > 5 ? 5 : facing;
    dx = table[index][0];
    dy = table[index][1];
    dz = table[index][2];
}
inline bool isTargetBlock(Block block) {
    return block >= Block::TargetState0 && block <= Block::TargetStateLast;
}
constexpr Block targetBlock(int power) {
    const int clamped = power < 0 ? 0 : power > 15 ? 15 : power;
    return static_cast<Block>(static_cast<int>(Block::TargetState0) + clamped);
}
inline int targetPower(Block block) {
    return isTargetBlock(block) ? static_cast<int>(block) - static_cast<int>(Block::TargetState0)
                                : 0;
}

// REDSTONE_COMPARATOR: facing(4) x compare/subtract mode(2) x analog output(0..15).
inline bool isComparator(Block block) {
    return block >= Block::RedstoneComparatorState0 && block <= Block::RedstoneComparatorStateLast;
}
inline constexpr Block comparatorBlock(RepeaterFacing facing, ComparatorMode mode, int output) {
    const int f = static_cast<int>(facing) & 3;
    const int m = static_cast<int>(mode) & 1;
    const int p = output < 0 ? 0 : output > 15 ? 15 : output;
    return static_cast<Block>(static_cast<int>(Block::RedstoneComparatorState0) + f * 32 + m * 16 +
                              p);
}
inline RepeaterFacing comparatorFacing(Block block) {
    return static_cast<RepeaterFacing>(
        (static_cast<int>(block) - static_cast<int>(Block::RedstoneComparatorState0)) / 32);
}
inline ComparatorMode comparatorMode(Block block) {
    return static_cast<ComparatorMode>(
        ((static_cast<int>(block) - static_cast<int>(Block::RedstoneComparatorState0)) / 16) % 2);
}
inline int comparatorOutput(Block block) {
    return isComparator(block)
               ? (static_cast<int>(block) - static_cast<int>(Block::RedstoneComparatorState0)) % 16
               : 0;
}
inline Block cycleComparatorMode(Block block) {
    return isComparator(block) ? comparatorBlock(comparatorFacing(block),
                                                 comparatorMode(block) == ComparatorMode::Compare
                                                     ? ComparatorMode::Subtract
                                                     : ComparatorMode::Compare,
                                                 comparatorOutput(block))
                               : block;
}

// TRAPPED_CHEST: a chest that powers adjacent redstone while it is open
inline bool isTrappedChest(Block block) {
    return block == Block::TrappedChest || block == Block::TrappedChestOpen;
}
inline bool isChestLike(Block block) {
    return block == Block::Chest || isTrappedChest(block);
}

// TRIPWIRE. Hook ids: TripwireHookState0 + (facing * 2 + attached) * 2 + powered, where facing is
// the way the hook looks along the string: 0 north (-z), 1 east (+x), 2 south (+z), 3 west (-x);
// the wall it sits on is behind it. String ids: TripwireState0 + axis * 2 + powered, axis 0 = along
// x (east-west), 1 = along z (north-south).
inline bool isTripwireHook(Block block) {
    return block >= Block::TripwireHookState0 && block <= Block::TripwireHookStateLast;
}
inline constexpr Block tripwireHookBlock(int facing, bool attached, bool powered) {
    return static_cast<Block>(static_cast<int>(Block::TripwireHookState0) +
                              ((facing & 3) * 2 + (attached ? 1 : 0)) * 2 + (powered ? 1 : 0));
}
inline int tripwireHookFacing(Block block) {
    return (static_cast<int>(block) - static_cast<int>(Block::TripwireHookState0)) / 4;
}
inline bool tripwireHookAttached(Block block) {
    return isTripwireHook(block) &&
           (((static_cast<int>(block) - static_cast<int>(Block::TripwireHookState0)) / 2) & 1) != 0;
}
inline bool tripwireHookPowered(Block block) {
    return isTripwireHook(block) &&
           ((static_cast<int>(block) - static_cast<int>(Block::TripwireHookState0)) & 1) != 0;
}
inline void tripwireDirection(int facing, int& dx, int& dz) {
    dx = (facing & 3) == 1 ? 1 : (facing & 3) == 3 ? -1 : 0;
    dz = (facing & 3) == 2 ? 1 : (facing & 3) == 0 ? -1 : 0;
}
inline int tripwireHookAxis(int facing) { // the string runs along x for east / west hooks
    return (facing & 1) != 0 ? 0 : 1;
}
inline bool isTripwire(Block block) {
    return block >= Block::TripwireState0 && block <= Block::TripwireStateLast;
}
inline constexpr Block tripwireBlock(int axis, bool powered) {
    return static_cast<Block>(static_cast<int>(Block::TripwireState0) + (axis != 0 ? 1 : 0) * 2 +
                              (powered ? 1 : 0));
}
inline int tripwireAxis(Block block) {
    return (static_cast<int>(block) - static_cast<int>(Block::TripwireState0)) / 2;
}
inline bool tripwirePowered(Block block) {
    return isTripwire(block) &&
           ((static_cast<int>(block) - static_cast<int>(Block::TripwireState0)) & 1) != 0;
}

// COPPER_BULB: ids = CopperBulbState0 + oxidation * 4 + lit * 2 + powered; oxidation 0 copper,
// 1 exposed, 2 weathered, 3 oxidized.
inline bool isCopperBulb(Block block) {
    return block >= Block::CopperBulbState0 && block <= Block::CopperBulbStateLast;
}
inline constexpr Block copperBulbBlock(int oxidation, bool lit, bool powered) {
    return static_cast<Block>(static_cast<int>(Block::CopperBulbState0) +
                              ((oxidation < 0   ? 0
                                : oxidation > 3 ? 3
                                                : oxidation) *
                                   2 +
                               (lit ? 1 : 0)) *
                                  2 +
                              (powered ? 1 : 0));
}
inline int copperBulbOxidation(Block block) {
    return (static_cast<int>(block) - static_cast<int>(Block::CopperBulbState0)) / 4;
}
inline bool copperBulbLit(Block block) {
    return isCopperBulb(block) &&
           (((static_cast<int>(block) - static_cast<int>(Block::CopperBulbState0)) / 2) & 1) != 0;
}
inline bool copperBulbPowered(Block block) {
    return isCopperBulb(block) &&
           ((static_cast<int>(block) - static_cast<int>(Block::CopperBulbState0)) & 1) != 0;
}

// BEE_NEST_HONEY: level 0 is the old BeeNest, levels 1..5 are BeeNestHoney1..5.
inline bool isBeeNest(Block block) {
    return block == Block::BeeNest ||
           (block >= Block::BeeNestHoney1 && block <= Block::BeeNestHoney5);
}
inline int beeNestHoneyLevel(Block block) {
    if (block == Block::BeeNest || !isBeeNest(block))
        return 0;
    return static_cast<int>(block) - static_cast<int>(Block::BeeNestHoney1) + 1;
}
inline Block beeNestBlock(int level) {
    if (level <= 0)
        return Block::BeeNest;
    return static_cast<Block>(static_cast<int>(Block::BeeNestHoney1) + (level > 5 ? 5 : level) - 1);
}

inline bool isRedstonePlaceableItem(Block block) {
    return block == noteBlockBlock(0, false) ||
           block == daylightSensorBlock(false, 0) // REDSTONE_NOTE_DAYLIGHT
           || block == Block::RedstoneDust0 || block == Block::RedstoneLeverFloorXOff ||
           block == Block::RedstoneLamp || block == Block::RedstoneBlock ||
           block == repeaterBlock(RepeaterFacing::North, 1, false) ||
           block == redstoneTorchBlock(TorchMount::Floor, true) ||
           (isRedstoneButton(block) && buttonMount(block) == LeverMount::FloorX &&
            !buttonPressed(block)) ||
           (isRedstonePressurePlate(block) && pressurePlateStrength(block) == 0) ||
           block == pistonBlock(1, false, false) || block == pistonBlock(1, true, false) ||
           block == comparatorBlock(RepeaterFacing::North, ComparatorMode::Compare,
                                    0); // REDSTONE_COMPARATOR
}

inline bool isRedstoneComponent(Block block) {
    return isRedstoneDust(block) || isRedstoneLever(block) || isRedstoneLamp(block) ||
           block == Block::RedstoneBlock || isRepeater(block) || isRedstoneTorch(block) ||
           isRedstoneButton(block) || isRedstonePressurePlate(block) ||
           isDaylightSensor(block) // REDSTONE_NOTE_DAYLIGHT
           || isObserver(block) ||
           isComparator(block); // REDSTONE_OBSERVER_TARGET / REDSTONE_COMPARATOR
}

inline bool isRedstoneWoodButton(ButtonVariant variant) {
    return static_cast<int>(variant) < 12;
}

inline LeverMount supportFaceMount(int face) {
    switch (face) {
    case 2:
        return LeverMount::FloorX;
    case 3:
        return LeverMount::CeilingX;
    case 4:
        return LeverMount::WallSouth;
    case 5:
        return LeverMount::WallNorth;
    case 0:
        return LeverMount::WallEast;
    case 1:
        return LeverMount::WallWest;
    default:
        return LeverMount::FloorX;
    }
}

} // namespace redstone
