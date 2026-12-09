// SPDX-License-Identifier: BSD-3-Clause
#ifndef GEM5_STREAMBIP_HH
#define GEM5_STREAMBIP_HH
#include "mem/cache/replacement_policies/bip_rp.hh"
#include "mem/cache/replacement_policies/stream_training.hh"
namespace gem5 {
struct StreamBIPRPParams;
namespace replacement_policy {
class StreamBIP : public BIP
{
    StreamTraining training;
  public:
    using Params = StreamBIPRPParams;
    explicit StreamBIP(const Params &p);
    using BIP::reset;
    void reset(const std::shared_ptr<ReplacementData> &data,
               const PacketPtr pkt) override;
};
} // namespace replacement_policy
} // namespace gem5
#endif
