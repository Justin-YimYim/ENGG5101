# SPDX-License-Identifier: BSD-3-Clause
from m5.objects.ReplacementPolicies import BIPRP, BRRIPRP, LRURP, SHiPPCRP
from m5.params import Param


class StreamSRRIPRP(BRRIPRP):
    type = "StreamSRRIPRP"
    cxx_class = "gem5::replacement_policy::StreamSRRIP"
    cxx_header = "mem/cache/replacement_policies/stream_srrip_rp.hh"
    btp = 100
    num_bits = 2
    hit_priority = True
    stream_enabled = Param.Bool(True, "Enable fill-based stream insertion")
    stream_entries = Param.Unsigned(256, "Direct-mapped full-PC-tagged entries")
    stream_block_bytes = Param.Unsigned(64, "Must match system.cache_line_size")
    stream_confidence = Param.Unsigned(2, "Stream threshold in 1..3")
    stream_hit_feedback = Param.Bool(False, "Enable 4-bit hit-feedback reuse veto")
    stream_ignore_clean_evict = Param.Bool(False, "Ignore CleanEvict in touch() promotion")


class StreamLRURP(LRURP):
    type = "StreamLRURP"
    cxx_class = "gem5::replacement_policy::StreamLRU"
    cxx_header = "mem/cache/replacement_policies/stream_lru_rp.hh"
    stream_enabled = Param.Bool(True, "Enable fill-based stream insertion")
    stream_entries = Param.Unsigned(256, "Direct-mapped full-PC-tagged entries")
    stream_block_bytes = Param.Unsigned(64, "Must match system.cache_line_size")
    stream_confidence = Param.Unsigned(2, "Stream threshold in 1..3")
    stream_hit_feedback = Param.Bool(False, "Enable 4-bit hit-feedback reuse veto")
    stream_ignore_clean_evict = Param.Bool(False, "Ignore CleanEvict in touch() promotion")


class StreamBIPRP(BIPRP):
    type = "StreamBIPRP"
    cxx_class = "gem5::replacement_policy::StreamBIP"
    cxx_header = "mem/cache/replacement_policies/stream_bip_rp.hh"
    stream_enabled = Param.Bool(True, "Enable fill-based stream insertion")
    stream_entries = Param.Unsigned(256, "Direct-mapped full-PC-tagged entries")
    stream_block_bytes = Param.Unsigned(64, "Must match system.cache_line_size")
    stream_confidence = Param.Unsigned(2, "Stream threshold in 1..3")


class StreamSHiPPCRP(SHiPPCRP):
    type = "StreamSHiPPCRP"
    cxx_class = "gem5::replacement_policy::StreamSHiPPC"
    cxx_header = "mem/cache/replacement_policies/stream_ship_pc_rp.hh"
    stream_enabled = Param.Bool(True, "Enable fill-based stream insertion")
    stream_entries = Param.Unsigned(256, "Direct-mapped full-PC-tagged entries")
    stream_block_bytes = Param.Unsigned(64, "Must match system.cache_line_size")
    stream_confidence = Param.Unsigned(2, "Stream threshold in 1..3")
