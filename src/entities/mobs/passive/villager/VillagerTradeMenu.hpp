// VILLAGER-TRADES-UI
#pragma once

#include "Inventory.hpp"
#include "MerchantView.hpp"
#include "entities/mobs/passive/villager/VillagerTrades.hpp"

#include <algorithm>
#include <array>
#include <cctype>
#include <cstddef>
#include <functional>
#include <string>

namespace villager_trades {

inline ItemStack makeStack(CraftItem item, int count) {
    ItemStack stack;
    stack.craftItem = item;
    stack.count = count;
    return stack;
}

// The logic of the trading screen (vanilla MerchantMenu + MerchantContainer +
// MerchantResultSlot): two payment slots, a result slot, the selected offer, the scroll.
class TradeMenu {
public:
    static constexpr int VisibleRows = 7;

    std::array<ItemStack, 3> slots{};   // 0, 1 = payment, 2 = result
    int selected{0};
    int scroll{0};

    bool isOpen() const { return trader != nullptr; }
    int offerCount() const { return trader != nullptr ? static_cast<int>(trader->offers.size()) : 0; }

    void open(TraderState& state, int reputation = 0) {
        trader = &state;
        reputationValue = reputation + state.reputation; // fixed while open
        slots = {};
        selected = 0;
        scroll = 0;
        activeIndex = -1;
        futureXp = 0;
        updateSellItem();
    }

    // Payment items go back to the player; what does not fit is dropped.
    void close(Inventory& inventory, const std::function<void(const ItemStack&)>& drop) {
        for (int index = 0; index < 2; ++index) {
            ItemStack stack = slots[static_cast<std::size_t>(index)];
            slots[static_cast<std::size_t>(index)] = {};
            if (!insertStack(inventory, stack) && !stack.empty() && drop) drop(stack);
        }
        slots[2] = {};
        trader = nullptr;
        activeIndex = -1;
        futureXp = 0;
    }

    void scrollBy(int rows) {
        scroll = std::clamp(scroll + rows, 0, std::max(0, offerCount() - VisibleRows));
    }

    // Picks an offer and moves its price from the inventory into the payment slots.
    void selectOffer(int index, Inventory& inventory) {
        if (trader == nullptr || index < 0 || index >= offerCount()) return;
        selected = index;
        updateSellItem();
        // 1) payment items already there go back to the inventory
        for (int slot = 0; slot < 2; ++slot) {
            ItemStack& stack = slots[static_cast<std::size_t>(slot)];
            if (stack.empty()) continue;
            ItemStack moving = stack;
            insertStack(inventory, moving);
            stack = moving;
        }
        // 2) only when both are free: fill them for this offer
        if (slots[0].empty() && slots[1].empty()) {
            const TradeOffer& offer = trader->offers[static_cast<std::size_t>(index)];
            fillPayment(0, offer.wants, inventory);
            if (offer.additionalWants.present()) {
                fillPayment(1, offer.additionalWants, inventory);
            }
        }
        updateSellItem();
    }

    // Click on payment slot 0 or 1.
    void clickPayment(int slot, ItemStack& carried, bool leftClick, bool shift,
                      Inventory& inventory) {
        if (slot < 0 || slot > 1) return;
        ItemStack& target = slots[static_cast<std::size_t>(slot)];
        if (shift && carried.empty()) {
            ItemStack moving = target;
            insertStack(inventory, moving);
            target = moving;
        } else if (leftClick) {
            placeCarried(target, carried);
        } else {
            splitCarried(target, carried);
        }
        updateSellItem();
    }

    // Click on the result slot. Shift trades again and again while the result fits.
    // Returns the number of completed trades. A click that cannot complete a
    // trade is reported separately so the caller can show the villager's anger.
    int clickResult(ItemStack& carried, bool shift, Inventory& inventory, bool* failed = nullptr) {
        if (failed != nullptr) *failed = false;
        if (trader == nullptr) return 0;
        int completed = 0;
        if (shift) {
            for (int guard = 0; guard < 512; ++guard) {
                if (!canTake()) {
                    if (completed == 0 && failed != nullptr) *failed = true;
                    break;
                }
                ItemStack result = slots[2];
                Inventory trial = inventory;   // all or nothing
                if (!insertStack(trial, result)) {
                    if (completed == 0 && failed != nullptr) *failed = true;
                    break;
                }
                inventory = trial;
                completeTrade();
                ++completed;
            }
            return completed;
        }
        if (!canTake()) {
            if (failed != nullptr) *failed = true;
            return 0;
        }
        const ItemStack result = slots[2];
        if (carried.empty()) {
            carried = result;
        } else if (!result.isArmor() && !result.isTool() && result.craftItem != CraftItem::Bow
                   && stacksMerge(carried, result)
                   && carried.count + result.count <= stackLimit(result)) {
            carried.count += result.count;
        } else {
            if (failed != nullptr) *failed = true;
            return 0;
        }
        completeTrade();
        return 1;
    }

    // Finds the offer for the payment slots and puts its result in slot 2
    // (vanilla MerchantContainer.updateSellItem).
    void updateSellItem() {
        activeIndex = -1;
        futureXp = 0;
        slots[2] = {};
        if (trader == nullptr) return;
        ItemStack buyA;
        ItemStack buyB;
        if (slots[0].empty()) {
            buyA = slots[1];
        } else {
            buyA = slots[0];
            buyB = slots[1];
        }
        if (buyA.empty()) return;
        int index = recipeFor(buyA, buyB);
        if (index < 0 || soldOut(index)) {
            activeIndex = index;
            index = recipeFor(buyB, buyA);
        }
        if (index >= 0 && !soldOut(index)) {
            const TradeOffer& offer = trader->offers[static_cast<std::size_t>(index)];
            activeIndex = index;
            slots[2] = toStack(offer.gives);
            futureXp = offer.xp;
        }
    }

    MerchantView view() const {
        MerchantView out;
        out.slots = slots;
        if (trader == nullptr) return out;
        std::string name = VillagerModel::professionName(trader->job());
        if (!name.empty()) name[0] = static_cast<char>(std::toupper(static_cast<unsigned char>(name[0])));
        out.title = name;
        out.level = trader->level;
        out.levelName = levelName(trader->level);
        if (trader->job() == VillagerModel::Profession::None) { // WANDERING_TRADER
            out.title = "Wandering Trader";
            out.levelName = "";
        }
        out.xp = trader->xp;
        out.xpMin = TraderState::xpAtLevelStart(trader->level);
        out.xpMax = TraderState::xpToLevelUp(trader->level);
        out.futureXp = futureXp;
        out.selected = std::clamp(selected, 0, std::max(0, offerCount() - 1));
        out.scroll = std::clamp(scroll, 0, std::max(0, offerCount() - VisibleRows));
        for (const TradeOffer& offer : trader->offers) {
            MerchantOfferView entry;
            entry.costA = toStack(offer.wants);
            entry.costA.count = priceOf(offer);
            if (offer.additionalWants.present()) {
                entry.costB = toStack(offer.additionalWants);
            }
            entry.result = toStack(offer.gives);
            entry.outOfStock = offer.soldOut();
            out.offers.push_back(entry);
        }
        return out;
    }

    static const char* levelName(int level) {
        static const char* const names[] = {"Novice", "Apprentice", "Journeyman", "Expert", "Master"};
        return (level >= 1 && level <= 5) ? names[level - 1] : "";
    }

private:
    TraderState* trader{nullptr};
    int reputationValue{0};
    int activeIndex{-1};
    int futureXp{0};

    static bool isItem(const ItemStack& stack, const TradeStack& wanted) {
        if (wanted.block != Block::Air)
            return stack.type == wanted.block && !stack.isCraftItem() && !stack.isTool() &&
                   !stack.isArmor();
        return stack.isCraftItem() && stack.craftItem == wanted.item;
    }
    static int stackLimit(const ItemStack& stack) {
        return stack.isCraftItem() ? craftItemStackLimit(stack.craftItem)
                                   : Inventory::MaximumStackSize;
    }
    int priceOf(const TradeOffer& offer) const {
        return TraderState::priceFor(offer.wants.count, offer.reputationDiscount, reputationValue,
                                     offer.demand);
    }
    bool soldOut(int index) const {
        return trader->offers[static_cast<std::size_t>(index)].soldOut();
    }

    // vanilla MerchantOffer.satisfiedBy
    bool satisfiedBy(const TradeOffer& offer, const ItemStack& a, const ItemStack& b) const {
        if (!isItem(a, offer.wants) || a.count < priceOf(offer)) return false;
        if (offer.additionalWants.present()) {
            return isItem(b, offer.additionalWants) && b.count >= offer.additionalWants.count;
        }
        return b.empty();
    }

    // vanilla MerchantOffers.getRecipeFor (a hint of 0 scans every offer)
    int recipeFor(const ItemStack& a, const ItemStack& b) const {
        const int size = offerCount();
        if (selected > 0 && selected < size) {
            return satisfiedBy(trader->offers[static_cast<std::size_t>(selected)], a, b)
                ? selected : -1;
        }
        for (int index = 0; index < size; ++index) {
            if (satisfiedBy(trader->offers[static_cast<std::size_t>(index)], a, b)) return index;
        }
        return -1;
    }

    bool paymentFor(const TradeOffer& offer, int& first, int& second) const {
        if (satisfiedBy(offer, slots[0], slots[1])) {
            first = 0;
            second = 1;
            return true;
        }
        if (satisfiedBy(offer, slots[1], slots[0])) {
            first = 1;
            second = 0;
            return true;
        }
        return false;
    }

    bool canTake() const {
        if (trader == nullptr || activeIndex < 0 || slots[2].empty()) return false;
        const TradeOffer& offer = trader->offers[static_cast<std::size_t>(activeIndex)];
        int first = 0;
        int second = 0;
        return !offer.soldOut() && paymentFor(offer, first, second);
    }

    // vanilla MerchantResultSlot.onTake: the payment is used up, the villager gets its xp.
    void completeTrade() {
        const TradeOffer offer = trader->offers[static_cast<std::size_t>(activeIndex)];
        int first = 0;
        int second = 1;
        if (paymentFor(offer, first, second)) {
            ItemStack& a = slots[static_cast<std::size_t>(first)];
            a.count -= priceOf(offer);
            if (a.count <= 0) a = {};
            if (offer.additionalWants.present()) {
                ItemStack& b = slots[static_cast<std::size_t>(second)];
                b.count -= offer.additionalWants.count;
                if (b.count <= 0) b = {};
            }
        }
        trader->recordTrade(static_cast<std::size_t>(activeIndex));
        updateSellItem();
    }

    // vanilla MerchantMenu.moveFromInventoryToPaymentSlot: moves up to a full stack.
    void fillPayment(int slot, const TradeStack& wanted, Inventory& inventory) {
        ItemStack& payment = slots[static_cast<std::size_t>(slot)];
        const int limit = wanted.block != Block::Air ? Inventory::MaximumStackSize
                                                   : craftItemStackLimit(wanted.item);
        for (std::size_t index = 0; index < Inventory::SlotCount; ++index) {
            const ItemStack& held = inventory.slot(index);
            if (!isItem(held, wanted)) continue;
            if (!payment.empty() && !isItem(payment, wanted)) continue;
            const int have = payment.empty() ? 0 : payment.count;
            const int moving = std::min(limit - have, held.count);
            if (moving <= 0) continue;
            if (payment.empty()) {
                payment = toStack(wanted);
                payment.count = 0;
            }
            payment.count += moving;
            inventory.remove(index, moving);
            if (payment.count >= limit) break;
        }
    }
};

}  // namespace villager_trades
