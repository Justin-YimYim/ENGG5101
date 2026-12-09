// SPDX-License-Identifier: BSD-3-Clause
#include "mem/cache/replacement_policies/stream_ship_pc_rp.hh"
#include "params/StreamSHiPPCRP.hh"
namespace gem5 { namespace replacement_policy {
StreamSHiPPC::StreamSHiPPC(const Params &p)
    : SHiPPC(p), training(this, p.stream_enabled, p.stream_entries,
                         p.stream_block_bytes, p.stream_confidence, false, false)
{}
void
StreamSHiPPC::reset(const std::shared_ptr<ReplacementData> &data,
             const PacketPtr pkt)
{
    // Preserve base insertion, signature/outcome and one base RNG draw.
    SHiP::reset(data, pkt);
    if (training.classify(pkt)) {
        auto line = std::static_pointer_cast<SHiPReplData>(data);
        const auto before = static_cast<unsigned>(line->rrpv);
        line->rrpv.saturate();
        if (before != static_cast<unsigned>(line->rrpv))
            training.insertionChanged();
    }
}
}} // namespace gem5::replacement_policy
