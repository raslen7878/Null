#pragma once
// LOOM: banner + dye + chosen pattern -> a painted banner. Header only.
#include "BannerShape.hpp"
#include "Inventory.hpp"

struct LoomOffer {
    bool valid{false};
    int color{0};                    // cloth colour of the banner
    std::vector<BannerLayer> layers; // the layers of the result
};

inline bool loomIsBanner(const ItemStack& stack) {
    return !stack.empty() && !stack.isCraftItem() && !stack.isTool() && !stack.isArmor() &&
           isBannerBlock(stack.type);
}

inline bool loomIsDye(const ItemStack& stack) {
    return !stack.empty() && stack.isCraftItem() && isDyeItem(stack.craftItem);
}

// Nothing is registered here: a design takes an ID only when the result is taken.
inline LoomOffer makeLoomOffer(const ItemStack& banner, const ItemStack& dye, int pattern) {
    LoomOffer offer;
    if (pattern < 0 || !loomIsBanner(banner) || !loomIsDye(dye))
        return offer;
    offer.color = bannerColor(banner.type);
    offer.layers = bannerItemLayers(banner.type);
    if (offer.layers.size() >= BannerMaxLayers)
        return offer;
    offer.layers.push_back({pattern, static_cast<int>(dyeColorOf(dye.craftItem))});
    offer.valid = true;
    return offer;
}
