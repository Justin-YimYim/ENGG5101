// SPDX-License-Identifier: BSD-3-Clause
// Production-policy tests; no policy substitutes. Build using gem5 GTest.
#include <gtest/gtest.h>
#include <type_traits>
#include "mem/cache/replacement_policies/stream_lru_rp.hh"
#include "mem/cache/replacement_policies/stream_bip_rp.hh"
#include "mem/cache/replacement_policies/stream_srrip_rp.hh"
#include "mem/cache/replacement_policies/stream_ship_pc_rp.hh"
#include "params/StreamLRURP.hh"
#include "params/StreamBIPRP.hh"
#include "params/StreamSRRIPRP.hh"
#include "params/StreamSHiPPCRP.hh"
#include "sim/eventq.hh"
using namespace gem5;
using namespace gem5::replacement_policy;
namespace {
EventQueue queue("Stream policy regression queue");
template<class P, class B> class Inspect : public P {
  public:
    using P::P;
    using Params = typename P::Params;
    void baseReset(const std::shared_ptr<ReplacementData> &d, PacketPtr pkt) {
        if constexpr (std::is_same_v<B, SHiPPC>) this->SHiP::reset(d, pkt);
        else this->B::reset(d);
    }
    uint64_t priority(const std::shared_ptr<ReplacementData> &d) const {
        if constexpr (std::is_base_of_v<LRU, P>)
            return std::static_pointer_cast<typename P::LRUReplData>(d)->lastTouchTick;
        else
            return std::static_pointer_cast<typename P::BRRIPReplData>(d)->rrpv;
    }
    uint64_t nextRandom() {
        if constexpr (!std::is_same_v<B, LRU>) return this->rng->template random<uint64_t>();
        else return 0;
    }
    unsigned counter(unsigned i) const {
        if constexpr (std::is_same_v<B, SHiPPC>) return this->SHCT.at(i);
        else return 0;
    }
};
using SL = Inspect<StreamLRU, LRU>;
using SB = Inspect<StreamBIP, BIP>;
using SR = Inspect<StreamSRRIP, BRRIP>;
using SS = Inspect<StreamSHiPPC, SHiPPC>;
template<class T> typename T::Params params(bool enabled=true) {
    typename T::Params p{};
    p.eventq_index=0; p.stream_enabled=enabled; p.stream_entries=16;
    p.stream_block_bytes=64; p.stream_confidence=2;
    if constexpr (std::is_same_v<T, SL> || std::is_same_v<T, SR>) {
        p.stream_hit_feedback=false; p.stream_ignore_clean_evict=false;
    }
    if constexpr (!std::is_same_v<T, SL>) p.btp=100;
    if constexpr (std::is_same_v<T, SR> || std::is_same_v<T, SS>) {
        p.num_bits=2; p.hit_priority=true;
    }
    if constexpr (std::is_same_v<T, SS>) {
        p.btp=0; p.shct_size=16; p.insertion_threshold=1;
    }
    return p;
}
double stat(const statistics::Group &rp, const std::string &name) {
    auto info = dynamic_cast<const statistics::ScalarInfo *>(rp.resolveStat("stream." + name));
    EXPECT_NE(info, nullptr);
    return info ? info->value() : -1;
}
struct Access {
    RequestPtr req;
    Packet pkt;
    explicit Access(Addr address, bool pc=true)
        : req(std::make_shared<Request>(address, 64, 0, 0)), pkt(req, MemCmd::ReadResp) {
        if (pc) req->setPC(3);
    }
};
class StreamTest : public ::testing::Test {
  protected:
    void SetUp() override { curEventQueue(&queue); queue.setCurTick(100); }
};
template<class T> void disabled() {
    auto p=params<T>(false);
    T stream(p), base(p);
    auto a=stream.instantiateEntry(), b=base.instantiateEntry();
    for (unsigned i=0; i<64; ++i) {
        Access pkt(i*64);
        stream.reset(a, &pkt.pkt); base.baseReset(b, &pkt.pkt);
        EXPECT_EQ(stream.priority(a), base.priority(b));
        EXPECT_EQ(stream.nextRandom(), base.nextRandom());
    }
    EXPECT_EQ(stat(stream,"packetFills"),64);
    EXPECT_EQ(stat(stream,"disabledFills"),64);
    EXPECT_EQ(stat(stream,"trainedFills"),0);
    EXPECT_EQ(stat(stream,"streamOverrides"),0);
    EXPECT_EQ(stat(stream,"actualInsertionChanges"),0);
}
TEST_F(StreamTest, DisabledExactlyPreservesBaseAndRNG) {
    disabled<SL>(); disabled<SB>(); disabled<SR>(); disabled<SS>();
}
template<class T> void classified(unsigned expectedChanges) {
    auto p=params<T>();
    T stream(p), base(p);
    auto a=stream.instantiateEntry(), b=base.instantiateEntry();
    for (unsigned i=0; i<5; ++i) {
        Access pkt(i*64);
        stream.reset(a, &pkt.pkt); base.baseReset(b, &pkt.pkt);
        if (i<3) {
            EXPECT_EQ(stream.priority(a), base.priority(b));
        }
        EXPECT_EQ(stream.nextRandom(), base.nextRandom());
    }
    EXPECT_EQ(stat(stream,"streamOverrides"),2);
    EXPECT_EQ(stat(stream,"actualInsertionChanges"),expectedChanges);
}
TEST_F(StreamTest, ClassifiedAndActualChangesAreDistinct) {
    classified<SL>(2); classified<SB>(2); classified<SR>(2); classified<SS>(0);
    queue.setCurTick(1);
    classified<SL>(0); classified<SB>(0); // Tick 1 is already minimum valid.
}
TEST_F(StreamTest, BIPNoOpPreservesOneBaseRNGDraw) {
    auto p=params<SB>(); p.btp=0;
    SB rp(p), base(p); auto a=rp.instantiateEntry(), b=base.instantiateEntry();
    for (unsigned i=0; i<16; ++i) {
        Access pkt(i*64); rp.reset(a,&pkt.pkt); base.baseReset(b,&pkt.pkt);
        EXPECT_EQ(rp.priority(a),1); EXPECT_EQ(rp.priority(a),base.priority(b));
        EXPECT_EQ(rp.nextRandom(),base.nextRandom());
    }
    EXPECT_EQ(stat(rp,"streamOverrides"),13);
    EXPECT_EQ(stat(rp,"actualInsertionChanges"),0);
}
TEST_F(StreamTest, SHiPGuidanceKeepsStoredSignatureAndTraining) {
    auto p=params<SS>(); SS rp(p); auto a=rp.instantiateEntry();
    Access seed(0); rp.reset(a,&seed.pkt); rp.touch(a,&seed.pkt);
    EXPECT_EQ(rp.counter(3),1);
    // Begin at next block: fourth fill (block 3) classifies as a stream.
    for (unsigned i=1; i<4; ++i) { Access pkt(i*64); rp.reset(a,&pkt.pkt); }
    EXPECT_EQ(rp.priority(a),3);
    EXPECT_EQ(stat(rp,"actualInsertionChanges"),1);
    Access cross(256); cross.req->setPC(7);
    rp.touch(a,&cross.pkt);
    EXPECT_EQ(rp.counter(3),2); EXPECT_EQ(rp.counter(7),0);
    rp.invalidate(a); EXPECT_EQ(rp.counter(3),2);
}
template<class T> void missingPC() {
    auto p=params<T>(); T rp(p), base(p); auto a=rp.instantiateEntry(), b=base.instantiateEntry();
    Access pkt(0,false); rp.reset(a,&pkt.pkt); base.baseReset(b,&pkt.pkt);
    EXPECT_EQ(rp.priority(a),base.priority(b));
    EXPECT_EQ(rp.nextRandom(),base.nextRandom());
    EXPECT_EQ(stat(rp,"missingPcFills"),1);
    EXPECT_EQ(stat(rp,"streamOverrides"),0);
    EXPECT_EQ(stat(rp,"actualInsertionChanges"),0);
    // A write-only response is ineligible but still receives base insertion.
    Packet write(pkt.req,MemCmd::WriteResp);
    rp.reset(a,&write); base.baseReset(b,&write);
    EXPECT_EQ(rp.priority(a),base.priority(b));
    EXPECT_EQ(stat(rp,"ineligibleFills"),1);
}
TEST_F(StreamTest, IneligibleAndUnclassifiedPreserveBase) {
    missingPC<SL>(); missingPC<SB>(); missingPC<SR>(); missingPC<SS>();
}
template<class T> void hitFeedbackAndCleanEvict() {
    auto p=params<T>();
    p.stream_hit_feedback=true; p.stream_ignore_clean_evict=true;
    T rp(p); auto a=rp.instantiateEntry();
    for (unsigned i=0; i<5; ++i) { Access pkt(i*64); rp.reset(a,&pkt.pkt); }
    EXPECT_EQ(stat(rp,"streamOverrides"),2);
    EXPECT_EQ(stat(rp,"actualInsertionChanges"),2);
    Access hit(256);
    Packet clean(hit.req,MemCmd::CleanEvict);
    const auto before=rp.priority(a);
    rp.touch(a,&clean);
    EXPECT_EQ(rp.priority(a),before);
    EXPECT_EQ(stat(rp,"cleanEvictIgnored"),1);
    EXPECT_EQ(stat(rp,"hitFeedbackEvents"),0);
    rp.touch(a,&hit.pkt);
    EXPECT_EQ(stat(rp,"hitFeedbackEvents"),1);
    if constexpr (std::is_same_v<T, SL>) {
        EXPECT_EQ(rp.priority(a),100);
    } else {
        EXPECT_EQ(rp.priority(a),0);
    }
    for (unsigned i=5; i<9; ++i) { Access pkt(i*64); rp.reset(a,&pkt.pkt); }
    EXPECT_EQ(stat(rp,"hitVetoedFills"),3);
    EXPECT_EQ(stat(rp,"streamOverrides"),2);
    EXPECT_EQ(stat(rp,"actualInsertionChanges"),2);
}
TEST_F(StreamTest, ExistingHitFeedbackAndCleanEvictCallbacksRemainActive) {
    hitFeedbackAndCleanEvict<SL>(); hitFeedbackAndCleanEvict<SR>();
}
} // anonymous namespace
