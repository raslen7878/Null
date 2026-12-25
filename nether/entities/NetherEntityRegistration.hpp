#pragma once

#include "EntityRegistry.hpp"
#include "EntityRenderRegistry.hpp"

namespace nether {

void registerNetherEntities(
    EntityRegistry& entityRegistry,
    EntityRenderRegistry& renderRegistry
);

} // namespace nether
