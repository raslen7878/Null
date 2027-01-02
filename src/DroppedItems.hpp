#pragma once

#include "FenceIcons.hpp" // WOOD_FENCE_ITEMS
#include "Inventory.hpp"
#include "Math.hpp"
#include "SignIcons.hpp" // WOOD_SIGN_ITEMS

#include <GL/glew.h>

#include <array>
#include <cstdint>
#include <filesystem>
#include <functional>
#include <string>
#include <vector>

class World;

struct DroppedItem {
    Block type{Block::Air};
    int count{1};
    Vec3 position{};
    Vec3 velocity{};
    float age{0.0f};
    bool grounded{false};
    float pickupDelay{0.0f}; // seconds before the player may collect it (not saved)
    CraftItem craftItem{CraftItem::None};
    ToolType tool{ToolType::None};
    ArmorType armor{ArmorType::None};
    int durability{0};
    std::uint8_t unbreakingLevel{0};
    bool mending{false};
    std::uint8_t efficiencyLevel{0};
    EnchantmentLevels extraEnchantments{};
    bool projectile{false}; // SNOWBALL_THROW: a thrown snowball in flight (not saved)
    bool netherDimension{false};
};

class DroppedItems {
  public:
    DroppedItems() = default;
    ~DroppedItems();
    DroppedItems(const DroppedItems&) = delete;
    DroppedItems& operator=(const DroppedItems&) = delete;

    bool initializeRenderer();
    void refreshBannerModel(Block item); // BANNER_DESIGNS
    void clearRenderer();
    bool spawn(Block type, Vec3 position);
    bool spawnNether(Block type, Vec3 position);
    bool spawnNetherCraftStack(CraftItem type, int count, Vec3 position);
    void markLastAsNether(bool netherDimension);
    bool spawnCraftStack(CraftItem type, int count, Vec3 position);
    bool spawnCraftStack(CraftItem type, int count, Vec3 position, Vec3 velocity,
                         bool grounded = false, float age = 0.0f, float pickupDelay = 0.0f);
    bool spawnStack(const ItemStack& stack, Vec3 position, Vec3 velocity, bool grounded = false,
                    float age = 0.0f, float pickupDelay = 0.0f);
    bool spawnStack(Block type, int count, Vec3 position, Vec3 velocity, bool grounded = false,
                    float age = 0.0f, float pickupDelay = 0.0f);
    void removeLast();
    // HOPPER_TRANSFER: offers ONE item lying inside the box to `handler`; when the handler
    // takes it, that item loses one count (and disappears at 0). True when one was taken.
    bool takeOneWith(Vec3 boxMin, Vec3 boxMax,
                     const std::function<bool(const ItemStack&)>& handler);
    void burnInLavaNether(const std::function<bool(Vec3)>& inLava); // NETHER_LAVA
    void burnInLava(const World& world);                            // LAVA_MOBS
    // REDSTONE_PISTON_PUSH: gives every item inside the box (min..max) an extra velocity.
    void pushInBox(Vec3 boxMin, Vec3 boxMax, Vec3 velocityChange);
    // SNOWBALL_THROW
    void spawnSnowballProjectile(Vec3 position, Vec3 velocity);
    void spawnProjectile(CraftItem type, Vec3 position, Vec3 velocity); // REDSTONE_ENDER_PEARL
    // hitEntity(position, velocity) returns true when the snowball hit a mob.
    void updateProjectiles(const World& world, float deltaTime,
                           const std::function<bool(Vec3, Vec3)>& hitEntity);
    // PROJECTILE_IMPACT: where thrown snowballs ended (block, water or mob) since the last call.
    struct ProjectileImpact {
        Vec3 position;
        Vec3 velocity;
        CraftItem item{CraftItem::Snowball}; // REDSTONE_ENDER_PEARL: what was thrown
    };
    std::vector<ProjectileImpact> takeProjectileImpacts();
    bool update(const World& world, Inventory& inventory, Vec3 playerPosition, float deltaTime);
    bool update(Inventory& inventory, Vec3 playerPosition, float deltaTime,
                const std::function<bool(Vec3)>& collidesAt, bool netherDimension = false);
    // ENCHANT_ITEM_GLINT: glintTexture = enchanted_glint_item.png (0 = no glint)
    void draw(GLuint program, const Mat4& projection, const Mat4& view, GLuint blockAtlas,
              GLuint uiAtlas, bool netherDimension = false, GLuint glintTexture = 0) const;
    void drawInventoryModel(Block type, float centerX, float centerY, float pixelSize,
                            int viewportWidth, int viewportHeight, GLuint program,
                            GLuint atlas) const;
    // ITEM_IN_HAND: draws one stack in the third-person avatar's right hand. armModel = the
    // right arm's model matrix (PlayerAvatar::rightArmModel).
    void drawHeld(GLuint program, const Mat4& projection, const Mat4& view, GLuint blockAtlas,
                  GLuint uiAtlas, const ItemStack& stack, const Mat4& armModel,
                  int bowFrame = 0, // bowFrame: 0 = idle, 1..3 = pulling picture
                  bool framed = false) const; // ITEM_FRAME: armModel is the whole matrix
    const std::vector<DroppedItem>& items() const {
        return dropped;
    }

  private:
    std::vector<ProjectileImpact> projectileImpacts; // PROJECTILE_IMPACT
    std::vector<DroppedItem> dropped;
    static constexpr std::size_t ModelCount = BlockCount;
    std::array<GLuint, ModelCount> vaos{};
    std::array<GLuint, ModelCount> vbos{};
    std::array<GLsizei, ModelCount> blockVertexCounts{};
    std::array<GLuint, static_cast<std::size_t>(CraftItem::Count)> craftVaos{};
    std::array<GLuint, static_cast<std::size_t>(CraftItem::Count)> craftVbos{};
    static constexpr std::size_t ToolModelCount =
        static_cast<std::size_t>(ToolType::DiamondSpear) + 1; // SPEARS_RENDER
    static constexpr std::size_t ArmorModelCount =
        static_cast<std::size_t>(ArmorType::CopperBoots) + 1;
    std::array<GLuint, ToolModelCount> toolVaos{};
    std::array<GLuint, ToolModelCount> toolVbos{};
    std::array<GLuint, ArmorModelCount> armorVaos{};
    std::array<GLuint, ArmorModelCount> armorVbos{};

  public:
    // VOXEL_ITEMS: one slab of small cubes per flat item (see DroppedItems.cpp).
    struct VoxelModel {
        GLuint vao{0};
        GLuint vbo{0};
        GLuint texture{0}; // 0 = the UI atlas
        GLsizei count{0};
    };

  private:
    std::array<VoxelModel, ToolModelCount> toolVoxels{};
    std::array<VoxelModel, ArmorModelCount> armorVoxels{};
    std::array<VoxelModel, static_cast<std::size_t>(CraftItem::Count)> craftVoxels{};
    std::array<VoxelModel, 3> bowPullingVoxels{};       // BOW_PULLING: the three drawing pictures
    VoxelModel pointedDripstoneVoxel;                   // DRIPSTONE_ITEM
    std::array<VoxelModel, SignItemCount> signVoxels{}; // WOOD_SIGN_ITEMS
    void buildVoxelModels();
    void releaseVoxelModels();
    const VoxelModel* voxelModelFor(const DroppedItem& item) const;
    GLsizei craftVertexCount{0};
    GLsizei toolVertexCount{0};
    GLsizei armorVertexCount{0};

    static bool collides(const World& world, Vec3 center);
};

// REDSTONE_DROWNED_HOLD: draws the held-trident model with an already positioned model matrix
// (hand matrix of a mob). The shader program must already have projection / view set.
void drawHeldTridentModel(GLuint program, const Mat4& model);

bool saveDroppedItems(const std::filesystem::path& worldDirectory,
                      const std::vector<DroppedItem>& items, std::string& error);
bool loadDroppedItems(const std::filesystem::path& worldDirectory, std::vector<DroppedItem>& items,
                      std::string& error);
int collectDroppedItem(Inventory& inventory, DroppedItem& item);
