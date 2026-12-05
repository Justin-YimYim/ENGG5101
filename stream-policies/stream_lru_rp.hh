// SPDX-License-Identifier: BSD-3-Clause
#ifndef GEM5_STREAMLRU_HH
#define GEM5_STREAMLRU_HH
#include "mem/cache/replacement_policies/lru_rp.hh"
#include "mem/cache/replacement_policies/stream_training.hh"
namespace gem5 {
struct StreamLRURPParams;
namespace replacement_policy {
class StreamLRU : public LRU
{
    StreamTraining training;
  public:
    using Params = StreamLRURPParams;
    explicit StreamLRU(const Params &p);
    // Keep the base no-packet reset, touch, invalidation and victim selection.
    using LRU::reset;
    void reset(const std::shared_ptr<ReplacementData> &data,
               const PacketPtr pkt) override;
};
} // namespace replacement_policy
} // namespace gem5
#endif
