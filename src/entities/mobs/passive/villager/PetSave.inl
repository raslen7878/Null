// PET-SAVE: tamed animals in mobs.dat (included by VillagerSave.cpp).
// Wild animals are not kept: the world spawns them again.

constexpr std::uint16_t WolfType = 2;
constexpr std::uint16_t CatType = 3;
constexpr std::uint16_t ParrotType = 4;
constexpr std::uint16_t NautilusType = 5;

// position, yaw, health, baby, growth left, sitting, collar, variant, saddled
bool writePet(const Entity& entity, std::uint16_t& type, std::vector<std::uint8_t>& data) {
    bool sitting = false;
    bool saddled = false;
    int collar = 0;
    int variant = 0;
    if (const auto* wolf = dynamic_cast<const Wolf*>(&entity); wolf && wolf->isTamed()) {
        type = WolfType;
        sitting = wolf->isSitting();
        collar = wolf->collarColor();
    } else if (const auto* cat = dynamic_cast<const Cat*>(&entity); cat && cat->isTamed()) {
        type = CatType;
        sitting = cat->isSitting();
        collar = cat->collarColor();
        variant = static_cast<int>(cat->coat());
    } else if (const auto* parrot = dynamic_cast<const Parrot*>(&entity);
               parrot && parrot->isTamed()) {
        type = ParrotType;
        variant = static_cast<int>(parrot->coat());
    } else if (const auto* nautilus = dynamic_cast<const Nautilus*>(&entity);
               nautilus && nautilus->isTamed()) {
        type = NautilusType;
        saddled = nautilus->isSaddled();
    } else {
        return false;
    }
    Writer out;
    out.f(entity.position.x);
    out.f(entity.position.y);
    out.f(entity.position.z);
    out.f(entity.yaw);
    out.f(entity.health);
    out.u(entity.isBaby() ? 1 : 0, 1);
    out.f(entity.growthRemaining());
    out.u(sitting ? 1 : 0, 1);
    out.u(static_cast<std::uint32_t>(collar), 1);
    out.u(static_cast<std::uint32_t>(variant), 1);
    out.u(saddled ? 1 : 0, 1);
    data = std::move(out.bytes);
    return true;
}

std::unique_ptr<Entity> readPet(std::uint16_t type, const std::vector<std::uint8_t>& data) {
    Reader in{data};
    Vec3 position{};
    position.x = in.f();
    position.y = in.f();
    position.z = in.f();
    const float yaw = in.f();
    const float health = in.f();
    const bool baby = in.upTo(1, 1) != 0;
    const float growth = std::max(0.0f, in.f());
    const bool sitting = in.upTo(1, 1) != 0;
    const int collar = static_cast<int>(in.upTo(1, 15));
    const std::uint32_t variant = in.u(1);
    const bool saddled = in.upTo(1, 1) != 0;

    std::unique_ptr<Entity> entity;
    if (type == WolfType) {
        auto wolf = std::make_unique<Wolf>(position, baby);
        wolf->tame(sitting);
        wolf->setCollarColor(collar);
        entity = std::move(wolf);
    } else if (type == CatType) {
        if (variant >= static_cast<std::uint32_t>(CatModel::Variant::Count))
            throw std::runtime_error("unknown cat");
        auto cat = std::make_unique<Cat>(position, baby, static_cast<CatModel::Variant>(variant));
        cat->tame(sitting);
        cat->setCollarColor(collar);
        cat->heartBurst = 0;
        entity = std::move(cat);
    } else if (type == ParrotType) {
        if (variant >= static_cast<std::uint32_t>(Parrot::Variant::Count))
            throw std::runtime_error("unknown parrot");
        auto parrot = std::make_unique<Parrot>(position, static_cast<Parrot::Variant>(variant));
        parrot->restoreTamed();
        entity = std::move(parrot);
    } else {
        auto nautilus = std::make_unique<Nautilus>(position, baby);
        nautilus->restoreTamed();
        nautilus->setSaddled(saddled);
        entity = std::move(nautilus);
    }
    entity->yaw = yaw;
    entity->health = std::max(1.0f, health);
    if (entity->isBaby())
        entity->advanceGrowth(std::max(0.0f, entity->growthRemaining() - growth));
    return entity;
}
