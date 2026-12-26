#pragma once
// LOOM: banner + dye + chosen pattern -> a painted banner. Header only.
#include "BannerShape.hpp"
#include "Inventory.hpp"

#include <algorithm>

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

// BANNER_PATTERN_ITEMS: the pattern each item unlocks, in the order of the items.
inline constexpr int LoomItemPattern[BannerPatternItemCount] = {34, 35, 36, 37, 38,
                                                                39, 40, 41, 31, 30};

inline bool loomIsPatternItem(const ItemStack& stack) {
    return !stack.empty() && stack.isCraftItem() && isBannerPatternItem(stack.craftItem);
}

// The patterns the grid offers: only the item's one, or all those that need no item.
inline std::vector<int> loomPatterns(const ItemStack& item) {
    std::vector<int> found;
    if (loomIsPatternItem(item)) {
        const int pattern = LoomItemPattern[bannerPatternItemIndex(item.craftItem)];
        if (!bannerPatternRects(pattern).empty())
            found.push_back(pattern);
        return found;
    }
    for (int pattern : bannerAvailablePatterns()) {
        bool needsItem = false;
        for (int special : LoomItemPattern)
            needsItem = needsItem || special == pattern;
        if (!needsItem)
            found.push_back(pattern);
    }
    return found;
}

// Nothing is registered here: a design takes an ID only when the result is taken.
inline LoomOffer makeLoomOffer(const ItemStack& banner, const ItemStack& dye, int pattern,
                               const ItemStack& item) {
    LoomOffer offer;
    const std::vector<int> allowed = loomPatterns(item);
    if (loomIsPatternItem(item)) // its pattern is chosen for you
        pattern = allowed.empty() ? -1 : allowed.front();
    else if (std::find(allowed.begin(), allowed.end(), pattern) == allowed.end())
        return offer;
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
