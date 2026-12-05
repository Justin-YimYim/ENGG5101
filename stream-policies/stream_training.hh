// SPDX-License-Identifier: BSD-3-Clause
#ifndef GEM5_STREAM_TRAINING_HH
#define GEM5_STREAM_TRAINING_HH

#include "base/statistics.hh"
#include "mem/packet.hh"
#include "mem/cache/replacement_policies/stream_detector.hh"

namespace gem5 { namespace replacement_policy {

// One tracker and one stat group per policy/cache instance, never global.
class StreamTraining
{
    const bool enabled;
    StreamDetector detector;
    struct Stats : statistics::Group {
        statistics::Scalar packetFills, disabledFills, ineligibleFills;
        statistics::Scalar eligibleFills, missingPcFills, trainedFills;
        statistics::Scalar tableAllocations, collisions, streamOverrides;
        explicit Stats(statistics::Group *parent);
    } stats;
  public:
    StreamTraining(statistics::Group *parent, bool enable, unsigned entries,
                   unsigned block_bytes, unsigned threshold)
        : enabled(enable), detector(entries, block_bytes, threshold), stats(parent)
    {}
    bool classify(PacketPtr pkt);
};

}} // namespace gem5::replacement_policy
#endif
