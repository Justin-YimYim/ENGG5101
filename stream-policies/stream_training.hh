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
    const bool hitFeedback;
    const bool ignoreCleanEvict;
    StreamDetector detector;
    struct Stats : statistics::Group {
        statistics::Scalar packetFills, disabledFills, ineligibleFills;
        statistics::Scalar eligibleFills, missingPcFills, trainedFills;
        statistics::Scalar tableAllocations, collisions, streamOverrides;
        statistics::Scalar actualInsertionChanges;
        statistics::Scalar hitFeedbackEvents, hitVetoedFills, cleanEvictIgnored;
        explicit Stats(statistics::Group *parent);
    } stats;
  public:
    StreamTraining(statistics::Group *parent, bool enable, unsigned entries,
                   unsigned block_bytes, unsigned threshold,
                   bool hit_feedback = false, bool ignore_clean_evict = false)
        : enabled(enable), hitFeedback(hit_feedback),
          ignoreCleanEvict(ignore_clean_evict),
          detector(entries, block_bytes, threshold, hit_feedback), stats(parent)
    {}
    bool classify(PacketPtr pkt);
    void insertionChanged() { ++stats.actualInsertionChanges; }
    // Returns true if touch() should skip promoting the touched block (CleanEvict).
    bool onTouch(PacketPtr pkt);
};

}} // namespace gem5::replacement_policy
#endif
