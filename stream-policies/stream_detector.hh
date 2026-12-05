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
    };
    std::vector<Entry> table;
    const std::uint64_t blockBytes;
    const unsigned threshold;

  public:
    struct Result {
        bool stream = false;
        bool collision = false;
        bool allocated = false;
    };

    StreamDetector(std::size_t entries = 256, std::uint64_t block_bytes = 64,
                   unsigned confidence_threshold = 2)
        : table(entries), blockBytes(block_bytes), threshold(confidence_threshold)
    {
        if (!entries || !block_bytes || threshold < 1 || threshold > 3)
            throw std::invalid_argument("entries/block bytes > 0; threshold 1..3");
    }

    Result observe(std::uint64_t pc, std::uint64_t address, bool enabled = true)
    {
        Result result;
        if (!enabled)
            return result;
        // Mix low and high PC bits; full PC tag prevents false alias matches.
        auto &e = table[(pc ^ (pc >> 2) ^ (pc >> 16)) % table.size()];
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
        // Avoid implementation-defined unsigned-to-signed conversion/overflow.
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
            // Keep the learned stride until confidence drains. A zero delta
            // never becomes a stream, even while old confidence remains high.
            if (e.confidence == 0) {
                e.stride = delta;
                e.hasStride = delta != 0;
            }
        }
        result.stream = matches && e.confidence >= threshold;
        return result;
    }
};

}} // namespace gem5::replacement_policy
#endif
