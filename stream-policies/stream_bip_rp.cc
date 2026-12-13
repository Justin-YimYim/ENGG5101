// SPDX-License-Identifier: BSD-3-Clause
#include "mem/cache/replacement_policies/stream_bip_rp.hh"
#include "params/StreamBIPRP.hh"
namespace gem5 { namespace replacement_policy {
StreamBIP::StreamBIP(const Params &p)
    : BIP(p), training(this, p.stream_enabled, p.stream_entries,
                         p.stream_block_bytes, p.stream_confidence, false, false)
{}
void
StreamBIP::reset(const std::shared_ptr<ReplacementData> &data,
             const PacketPtr pkt)
{
    // Preserve base insertion and one base RNG draw.
    BIP::reset(data);
    if (training.classify(pkt)) {
        auto line = std::static_pointer_cast<LRUReplData>(data);
        if (line->lastTouchTick != 1)
            training.insertionChanged();
        line->lastTouchTick = 1;
    }
}
}} // namespace gem5::replacement_policy
