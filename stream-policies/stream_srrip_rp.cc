// SPDX-License-Identifier: BSD-3-Clause
#include "mem/cache/replacement_policies/stream_srrip_rp.hh"
#include "base/logging.hh"
#include "params/StreamSRRIPRP.hh"
namespace gem5 { namespace replacement_policy {
StreamSRRIP::StreamSRRIP(const Params &p)
    : BRRIP(p), training(this, p.stream_enabled, p.stream_entries,
                        p.stream_block_bytes, p.stream_confidence,
                        p.stream_hit_feedback, p.stream_ignore_clean_evict)
{
    fatal_if(p.btp != 100 || p.num_bits != 2 || !p.hit_priority,
             "StreamSRRIP requires btp=100, num_bits=2, hit_priority=True");
}
void
StreamSRRIP::reset(const std::shared_ptr<ReplacementData> &data,
                   const PacketPtr pkt)
{
    BRRIP::reset(data);
    if (training.classify(pkt)) {
        auto line = std::static_pointer_cast<BRRIPReplData>(data);
        const auto before = static_cast<unsigned>(line->rrpv);
        line->rrpv.saturate();
        if (before != static_cast<unsigned>(line->rrpv))
            training.insertionChanged();
    }
}
void
StreamSRRIP::touch(const std::shared_ptr<ReplacementData> &data,
                   const PacketPtr pkt)
{
    if (training.onTouch(pkt))
        return;
    BRRIP::touch(data);
}
}} // namespace gem5::replacement_policy
