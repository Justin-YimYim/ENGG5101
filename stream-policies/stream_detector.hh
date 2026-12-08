// SPDX-License-Identifier: BSD-3-Clause
#ifndef GEM5_STREAM_DETECTOR_HH
#define GEM5_STREAM_DETECTOR_HH

#include <cstddef>
#include <cstdint>
#include <limits>
#include <stdexcept>
#include <vector>

namespace gem5 { namespace replacement_policy {

// No gem5 dependencies: addresses and PCs are unsigned 64-bit values.
class StreamDetector
{
    struct Entry {
        bool valid = false;
        bool hasStride = false;
        std::uint64_t tag = 0;
        std::uint64_t lastBlock = 0;
        std::int64_t stride = 0;
        std::uint8_t confidence = 0;
        std::uint16_t reuseCooldown = 0; // 12-bit LLC-capacity reuse guard (0..4095)
    };
    std::vector<Entry> table;
    const std::uint64_t blockBytes;
    const unsigned threshold;
    const std::uint16_t reuseMax;

    std::size_t index(std::uint64_t pc) const
    {
        return (pc ^ (pc >> 2) ^ (pc >> 16)) % table.size();
    }

  public:
    struct Result {
        bool stream = false;
        bool collision = false;
        bool allocated = false;
        bool vetoed = false;
    };

    StreamDetector(std::size_t entries = 256, std::uint64_t block_bytes = 64,
                   unsigned confidence_threshold = 2, bool hit_feedback = false)
        : table(entries), blockBytes(block_bytes), threshold(confidence_threshold),
          reuseMax(hit_feedback ? 4095 : 0)
    {
        if (!entries || !block_bytes || threshold < 1 || threshold > 3)
            throw std::invalid_argument("entries/block bytes > 0; threshold 1..3");
    }

    // Observe an LLC demand hit: only updates existing matching PC entries
    // so hits never introduce extra PC-table collisions.
    bool observeHit(std::uint64_t pc, bool enabled = true)
    {
        if (!enabled || reuseMax == 0)
            return false;
        auto &e = table[index(pc)];
        if (!e.valid || e.tag != pc)
            return false;
        e.reuseCooldown = reuseMax;
        e.confidence = 0;
        return true;
    }

    Result observe(std::uint64_t pc, std::uint64_t address, bool enabled = true)
    {
        Result result;
        if (!enabled)
            return result;
        auto &e = table[index(pc)];
        const auto block = address / blockBytes;
        if (!e.valid || e.tag != pc) {
            result.collision = e.valid;
            result.allocated = true;
            e = Entry{};
            e.valid = true;
            e.tag = pc;
            e.lastBlock = block;
            return result;
        }
        const bool forward = block >= e.lastBlock;
        const auto magnitude = forward ? block - e.lastBlock : e.lastBlock - block;
        e.lastBlock = block;
        if (magnitude > std::uint64_t(std::numeric_limits<std::int64_t>::max())) {
            e.hasStride = false;
            e.confidence = 0;
            return result;
        }
        const auto delta = forward ? std::int64_t(magnitude) : -std::int64_t(magnitude);
        const bool matches = e.hasStride && delta != 0 && delta == e.stride;
        if (matches) {
            if (e.confidence < 3)
                ++e.confidence;
        } else {
            if (e.confidence > 0)
                --e.confidence;
            if (e.confidence == 0) {
                e.stride = delta;
                e.hasStride = delta != 0;
            }
        }
        const bool raw_stream = matches && e.confidence >= threshold;
        if (reuseMax > 0 && e.reuseCooldown > 0) {
            --e.reuseCooldown;
            if (raw_stream)
                result.vetoed = true;
            result.stream = false;
            return result;
        }
        result.stream = raw_stream;
        return result;
    }
};

}} // namespace gem5::replacement_policy
#endif
