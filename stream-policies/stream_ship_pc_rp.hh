// SPDX-License-Identifier: BSD-3-Clause
#ifndef GEM5_STREAMSHIPPC_HH
#define GEM5_STREAMSHIPPC_HH
#include "mem/cache/replacement_policies/ship_rp.hh"
#include "mem/cache/replacement_policies/stream_training.hh"
namespace gem5 {
struct StreamSHiPPCRPParams;
namespace replacement_policy {
class StreamSHiPPC : public SHiPPC
{
    StreamTraining training;
  public:
    using Params = StreamSHiPPCRPParams;
    explicit StreamSHiPPC(const Params &p);
    using SHiPPC::reset;
    void reset(const std::shared_ptr<ReplacementData> &data,
               const PacketPtr pkt) override;
};
} // namespace replacement_policy
} // namespace gem5
#endif
