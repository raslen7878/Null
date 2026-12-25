// MOBAI-FRAMEWORK
#pragma once

#include "entities/ai/goal/Goal.hpp"

#include <algorithm>
#include <array>
#include <cstdint>
#include <memory>
#include <utility>
#include <vector>

// Picks which goals run. Goals are visited in the order they were added; priority only
// decides who may replace whom: a goal replaces a running one that holds the same flag
// only if its priority number is strictly LOWER (and the running one is interruptable).
class GoalSelector {
  public:
    Goal* addGoal(int priority, std::unique_ptr<Goal> goal) {
        goals.push_back(std::make_unique<Wrapped>(priority, std::move(goal)));
        return goals.back()->goal.get();
    }

    template <class T, class... Args> T* add(int priority, Args&&... args) {
        auto goal = std::make_unique<T>(std::forward<Args>(args)...);
        T* raw = goal.get();
        addGoal(priority, std::move(goal));
        return raw;
    }

    void removeGoal(const Goal* toRemove) {
        for (auto& wrapped : goals) {
            if (wrapped->goal.get() != toRemove)
                continue;
            stopWrapped(*wrapped);
            for (Wrapped*& slot : locked) {
                if (slot == wrapped.get())
                    slot = nullptr;
            }
        }
        goals.erase(std::remove_if(goals.begin(), goals.end(),
                                   [&](const std::unique_ptr<Wrapped>& w) {
                                       return w->goal.get() == toRemove;
                                   }),
                    goals.end());
    }

    bool isRunning(const Goal* goal) const {
        for (const auto& wrapped : goals) {
            if (wrapped->goal.get() == goal)
                return wrapped->running;
        }
        return false;
    }

    void disableControlFlag(std::uint8_t flag) {
        disabled = static_cast<std::uint8_t>(disabled | flag);
    }
    void enableControlFlag(std::uint8_t flag) {
        disabled = static_cast<std::uint8_t>(disabled & ~flag);
    }

    // Full selection pass (start/stop goals), then tick everything that is running.
    void tick() {
        for (auto& wrapped : goals) {
            if (!wrapped->running)
                continue;
            if ((wrapped->goal->flags() & disabled) != 0 || !wrapped->goal->canContinueToUse()) {
                stopWrapped(*wrapped);
            }
        }
        for (Wrapped*& slot : locked) {
            if (slot != nullptr && !slot->running)
                slot = nullptr;
        }

        for (auto& wrapped : goals) {
            if (wrapped->running || (wrapped->goal->flags() & disabled) != 0)
                continue;
            if (!canReplaceAllFlags(*wrapped) || !wrapped->goal->canUse())
                continue;
            for (int bit = 0; bit < FlagCount; ++bit) {
                if ((wrapped->goal->flags() & (1u << bit)) == 0)
                    continue;
                if (locked[bit] != nullptr)
                    stopWrapped(*locked[bit]);
                locked[bit] = wrapped.get();
            }
            wrapped->running = true;
            wrapped->goal->start();
        }
        tickRunningGoals(true);
    }

    // Light pass between full ticks: only goals that need it run.
    void tickRunningGoals(bool forceAll) {
        for (auto& wrapped : goals) {
            if (!wrapped->running)
                continue;
            if (!forceAll && !wrapped->goal->requiresUpdateEveryTick())
                continue;
            wrapped->goal->tick();
        }
    }

  private:
    static constexpr int FlagCount = 4;

    struct Wrapped {
        Wrapped(int p, std::unique_ptr<Goal> g) : priority(p), goal(std::move(g)) {}
        int priority;
        std::unique_ptr<Goal> goal;
        bool running{false};
    };

    std::vector<std::unique_ptr<Wrapped>> goals;
    std::array<Wrapped*, FlagCount> locked{};
    std::uint8_t disabled{0};

    static void stopWrapped(Wrapped& wrapped) {
        if (!wrapped.running)
            return;
        wrapped.running = false;
        wrapped.goal->stop();
    }

    bool canReplaceAllFlags(const Wrapped& candidate) const {
        for (int bit = 0; bit < FlagCount; ++bit) {
            if ((candidate.goal->flags() & (1u << bit)) == 0)
                continue;
            const Wrapped* current = locked[bit];
            if (current == nullptr)
                continue;
            if (!(current->goal->isInterruptable() && candidate.priority < current->priority)) {
                return false;
            }
        }
        return true;
    }
};
