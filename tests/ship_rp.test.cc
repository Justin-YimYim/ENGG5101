// SPDX-License-Identifier: BSD-3-Clause
// Regression tests exercise production SHiPPC, including PR3781 semantics.
#include <gtest/gtest.h>
#include "mem/cache/replacement_policies/ship_rp.hh"
#include "params/SHiPPCRP.hh"
#include "sim/eventq.hh"

using namespace gem5;
using namespace gem5::replacement_policy;
namespace {
EventQueue queue("SHiP regression queue");
class InspectSHiP : public SHiPPC
{
  public:
    using SHiPPC::SHiPPC;
    unsigned counter(unsigned signature) const { return SHCT.at(signature); }
    bool reused(const std::shared_ptr<ReplacementData> &d) const {
        return std::static_pointer_cast<SHiPReplData>(d)->wasReReferenced();
    }
};
SHiPPCRPParams params()
{
    SHiPPCRPParams p{};
    p.eventq_index = 0;
    p.num_bits = 2; p.btp = 0; p.hit_priority = true;
    p.shct_size = 16; p.insertion_threshold = 1;
    return p;
}
struct Access {
    RequestPtr req;
    Packet pkt;
    explicit Access(Addr pc) : req(std::make_shared<Request>(0, 64, 0, 0)),
                               pkt(req, MemCmd::ReadResp) { req->setPC(pc); }
};
class SHiPTest : public ::testing::Test {
  protected:
    void SetUp() override { curEventQueue(&queue); queue.setCurTick(100); }
};
TEST_F(SHiPTest, InitialAndSaturatingStoredSignatureCredit)
{
    auto p = params();
    InspectSHiP rp(p); Access insertion(3), other(7);
    auto d = rp.instantiateEntry();
    for (unsigned i = 0; i < 16; ++i) EXPECT_EQ(rp.counter(i), 0);
    EXPECT_FALSE(rp.reused(d));
    rp.reset(d, &insertion.pkt);
    EXPECT_FALSE(rp.reused(d));
    for (unsigned i = 0; i < 20; ++i) rp.touch(d, &other.pkt);
    EXPECT_EQ(rp.counter(3), 3); // Existing num_bits width is intentionally kept.
    EXPECT_EQ(rp.counter(7), 0);
    EXPECT_TRUE(rp.reused(d));
    rp.invalidate(d);
    EXPECT_EQ(rp.counter(3), 3); // A reused line must not decrement.
}
TEST_F(SHiPTest, DeadLineDecrementsAndSaturatesAtZero)
{
    auto p = params();
    InspectSHiP rp(p); Access a(3), other(7);
    auto d = rp.instantiateEntry();
    rp.reset(d, &a.pkt); rp.touch(d, &other.pkt);
    EXPECT_EQ(rp.counter(3), 1);
    rp.reset(d, &a.pkt); // Resets outcome but keeps the insertion signature.
    EXPECT_FALSE(rp.reused(d));
    rp.invalidate(d);
    EXPECT_EQ(rp.counter(3), 0);
    rp.reset(d, &a.pkt); rp.invalidate(d);
    EXPECT_EQ(rp.counter(3), 0);
}
} // anonymous namespace
