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
      ADD_STAT(streamOverrides, statistics::units::Count::get(), "Classified stream fills (may preserve base priority)"),
      ADD_STAT(actualInsertionChanges, statistics::units::Count::get(),
               "Stream fills whose insertion priority changed"),
      ADD_STAT(hitFeedbackEvents, statistics::units::Count::get(), "Eligible LLC hits updating reuse guard"),
      ADD_STAT(hitVetoedFills, statistics::units::Count::get(), "Stream fills vetoed by hit feedback"),
      ADD_STAT(cleanEvictIgnored, statistics::units::Count::get(), "CleanEvict touches skipped from promotion")
{}

bool
StreamTraining::classify(PacketPtr pkt)
{
    ++stats.packetFills;
    if (!enabled) {
        ++stats.disabledFills;
        return false;
    }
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
    const auto r = detector.observe(pkt->req->getPC(), pkt->getAddr(), true);
    if (r.allocated)
        ++stats.tableAllocations;
    if (r.collision)
        ++stats.collisions;
    if (r.vetoed)
        ++stats.hitVetoedFills;
    if (r.stream)
        ++stats.streamOverrides;
    return r.stream;
}

bool
StreamTraining::onTouch(PacketPtr pkt)
{
    if (!enabled)
        return false;
    if (ignoreCleanEvict && pkt && pkt->isCleanEviction()) {
        ++stats.cleanEvictIgnored;
        return true;
    }
    if (hitFeedback && pkt && pkt->req && pkt->isRead() && !pkt->isWrite() &&
        !pkt->isWriteback() && !pkt->cmd.isPrefetch() &&
        !pkt->req->isPrefetch() && !pkt->req->isInstFetch() &&
        pkt->req->hasPC()) {
        if (detector.observeHit(pkt->req->getPC(), true))
            ++stats.hitFeedbackEvents;
    }
    return false;
}

}} // namespace gem5::replacement_policy
