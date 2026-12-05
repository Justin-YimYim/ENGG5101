// SPDX-License-Identifier: BSD-3-Clause
#include "mem/cache/replacement_policies/stream_lru_rp.hh"
#include "base/logging.hh"
#include "params/StreamLRURP.hh"
namespace gem5 { namespace replacement_policy {
StreamLRU::StreamLRU(const Params &p)
    : LRU(p), training(this, p.stream_enabled, p.stream_entries,
                        p.stream_block_bytes, p.stream_confidence)
{
}
void
StreamLRU::reset(const std::shared_ptr<ReplacementData> &data,
                   const PacketPtr pkt)
{
    LRU::reset(data);
    if (training.classify(pkt)) {
        // Upstream BIP convention: zero is reserved for invalid entries.
        // At tick 0/1 this has the same ordering limitation as upstream BIP.
        std::static_pointer_cast<LRUReplData>(data)->lastTouchTick = 1;
    }
}
}} // namespace gem5::replacement_policy
