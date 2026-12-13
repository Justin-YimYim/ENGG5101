// SPDX-License-Identifier: BSD-3-Clause
#include "mem/cache/replacement_policies/stream_lru_rp.hh"
#include "base/logging.hh"
#include "params/StreamLRURP.hh"
namespace gem5 { namespace replacement_policy {
StreamLRU::StreamLRU(const Params &p)
    : LRU(p), training(this, p.stream_enabled, p.stream_entries,
                        p.stream_block_bytes, p.stream_confidence,
                        p.stream_hit_feedback, p.stream_ignore_clean_evict)
{
}
void
StreamLRU::reset(const std::shared_ptr<ReplacementData> &data,
                   const PacketPtr pkt)
{
    LRU::reset(data);
    if (training.classify(pkt)) {
        // Upstream BIP convention: zero is reserved for invalid entries.
        auto line = std::static_pointer_cast<LRUReplData>(data);
        if (line->lastTouchTick != 1)
            training.insertionChanged();
        line->lastTouchTick = 1;
    }
}
void
StreamLRU::touch(const std::shared_ptr<ReplacementData> &data,
                   const PacketPtr pkt)
{
    if (training.onTouch(pkt))
        return;
    LRU::touch(data);
}
}} // namespace gem5::replacement_policy
