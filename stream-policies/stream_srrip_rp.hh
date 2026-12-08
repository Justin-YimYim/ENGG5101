// SPDX-License-Identifier: BSD-3-Clause
#ifndef GEM5_STREAMSRRIP_HH
#define GEM5_STREAMSRRIP_HH
#include "mem/cache/replacement_policies/brrip_rp.hh"
#include "mem/cache/replacement_policies/stream_training.hh"
namespace gem5 {
struct StreamSRRIPRPParams;
namespace replacement_policy {
class StreamSRRIP : public BRRIP
{
    StreamTraining training;
  public:
    using Params = StreamSRRIPRPParams;
    explicit StreamSRRIP(const Params &p);
    using BRRIP::reset;
    using BRRIP::touch;
    void reset(const std::shared_ptr<ReplacementData> &data,
               const PacketPtr pkt) override;
    void touch(const std::shared_ptr<ReplacementData> &data,
               const PacketPtr pkt) override;
};
} // namespace replacement_policy
} // namespace gem5
#endif
