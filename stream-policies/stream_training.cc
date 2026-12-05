// SPDX-License-Identifier: BSD-3-Clause
#include "mem/cache/replacement_policies/stream_training.hh"

namespace gem5 { namespace replacement_policy {

StreamTraining::Stats::Stats(statistics::Group *parent)
    : statistics::Group(parent, "stream"),
      ADD_STAT(packetFills, statistics::units::Count::get(), "Packet reset calls"),
      ADD_STAT(disabledFills, statistics::units::Count::get(), "Detector disabled calls"),
      ADD_STAT(ineligibleFills, statistics::units::Count::get(), "Excluded/null packet calls"),
      ADD_STAT(eligibleFills, statistics::units::Count::get(), "Read-like eligible fills, before PC check"),
      ADD_STAT(missingPcFills, statistics::units::Count::get(), "Eligible fills without PC"),
      ADD_STAT(trainedFills, statistics::units::Count::get(), "Eligible fills with PC observed"),
      ADD_STAT(tableAllocations, statistics::units::Count::get(), "Cold or collision allocations"),
      ADD_STAT(collisions, statistics::units::Count::get(), "Valid full-PC tag replacements"),
      ADD_STAT(streamOverrides, statistics::units::Count::get(), "Stream low-priority insertions")
{}

bool
StreamTraining::classify(PacketPtr pkt)
{
    ++stats.packetFills;
    if (!enabled) {
        ++stats.disabledFills;
        return false;
    }
    // Fill responses do not retain isDemand() command classification.
    // ReadExResp can still be a write-allocate: see docs/semantics.md.
    if (!pkt || !pkt->req || !pkt->isRead() || pkt->isWrite() ||
        pkt->isWriteback() || pkt->cmd.isPrefetch() ||
        pkt->req->isPrefetch() || pkt->req->isInstFetch()) {
        ++stats.ineligibleFills;
        return false;
    }
    ++stats.eligibleFills;
    if (!pkt->req->hasPC()) {
        ++stats.missingPcFills;
        return false;
    }
    ++stats.trainedFills;
    const auto result = detector.observe(pkt->req->getPC(), pkt->getAddr());
    if (result.allocated)
        ++stats.tableAllocations;
    if (result.collision)
        ++stats.collisions;
    if (result.stream)
        ++stats.streamOverrides;
    return result.stream;
}

}} // namespace gem5::replacement_policy
