/* mixed [hot_KiB=128] [stream_KiB=4096] [chunk_KiB=512] [rounds=1]
 * WSL: gcc -std=c11 -O2 -fno-unroll-loops -fno-tree-vectorize -static mixed.c -o mixed
 * Optional ROI: add -DGEM5_ROI, gem5 include path and matching m5ops library.
 * Default build is standalone; initialization/expectation setup is outside ROI.
 */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

#if defined(GEM5_WORK_ROI) && defined(GEM5_ROI)
#error "Select only one ROI protocol"
#endif
#if defined(GEM5_WORK_ROI)
#include <unistd.h>
#include <gem5/m5ops.h>
#define ROI_BEGIN() m5_work_begin(getpid() - 100, 0)
#define ROI_END() m5_work_end(getpid() - 100, 0)
#elif defined(GEM5_ROI)
#include <gem5/m5ops.h>
#define ROI_BEGIN() m5_reset_stats(0, 0)
#define ROI_END() m5_dump_stats(0, 0)
#else
#define ROI_BEGIN() ((void)0)
#define ROI_END() ((void)0)
#endif

#if defined(__GNUC__) && !defined(__clang__)
#define LOAD_FN __attribute__((noinline, noclone, no_icf))
#elif defined(__clang__)
#define LOAD_FN __attribute__((noinline))
#else
#define LOAD_FN
#endif

/* Decimal only; reject signs, whitespace, zero and values beyond the bound. */
static size_t positive(const char *s, size_t limit)
{
    size_t n = 0;
    if (*s == '\0') return 0;
    for (; *s; ++s) {
        if (*s < '0' || *s > '9') return 0;
        size_t digit = (size_t)(*s - '0');
        if (n > (limit - digit) / 10) return 0;
        n = n * 10 + digit;
    }
    return n;
}

/* Every size is a whole KiB, at least 64 bytes, and a multiple of 64. */
static size_t bytes(size_t kib)
{
    if (!kib || kib > 65536 || kib > SIZE_MAX / 1024) return 0;
    size_t n = kib * 1024;
    return n >= 64 && n % 64 == 0 ? n : 0;
}

/* Distinct load PCs: GCC no_icf also prevents identical-code folding.
 * Zigzag hot sweeps separate irregular reuse from monotonic streaming.
 * Defaults: hot exceeds 32 KiB L1, fits 256 KiB LLC; chunk exceeds LLC.
 * Hot misses can still train the detector; performance gains are not promised.
 */
LOAD_FN static uint64_t hot_load(const volatile uint64_t *p)
{
    return *p;
}

LOAD_FN static uint64_t stream_load(const volatile uint64_t *p)
{
    return *p;
}

int main(int argc, char **argv)
{
    size_t hk = argc > 1 ? positive(argv[1], 65536) : 128;
    size_t sk = argc > 2 ? positive(argv[2], 65536) : 4096;
    size_t ck = argc > 3 ? positive(argv[3], 65536) : 512;
    size_t rounds = argc > 4 ? positive(argv[4], 1000000) : 1;
    size_t hb = bytes(hk), sb = bytes(sk), cb = bytes(ck);
    if (argc > 5 || !hb || !sb || !cb || !rounds) {
        fprintf(stderr, "usage: %s [hot_KiB=128] [stream_KiB=4096] "
                "[chunk_KiB=512] [rounds=1]\n"
                "sizes: 1..65536 KiB; rounds: 1..1000000\n", argv[0]);
        return EXIT_FAILURE;
    }
    volatile uint64_t *hot = aligned_alloc(64, hb);
    volatile uint64_t *stream = aligned_alloc(64, sb);
    if (!hot || !stream) {
        fputs("allocation failed\n", stderr);
        free((void *)hot); free((void *)stream);
        return EXIT_FAILURE;
    }
    uint64_t hs = 0, ss = 0;
    for (size_t i = 0; i < hb / sizeof(*hot); ++i) {
        uint64_t value = (uint64_t)i + 1;
        hot[i] = value;
        if (i % 8 == 0) hs += value;
    }
    for (size_t i = 0; i < sb / sizeof(*stream); ++i) {
        uint64_t value = (uint64_t)i + 17;
        stream[i] = value;
        if (i % 8 == 0) ss += value;
    }
    size_t hot_lines = hb / 64, stream_lines = sb / 64;
    size_t chunk_lines = cb / 64;
    size_t chunks = 1 + (stream_lines - 1) / chunk_lines;
    uint64_t expected = (ss + hs * 2 * (uint64_t)chunks) * (uint64_t)rounds;
    uint64_t warm_expected = hs * 2, warm = 0, sum = 0;
    /* Warm two full hot sweeps before the measured region. */
    for (size_t pass = 0; pass < 2; ++pass)
        for (size_t i = 0; i < hot_lines; ++i) {
            size_t line = (i & 1) ? hot_lines - 1 - i / 2 : i / 2;
            warm += hot_load(&hot[line * 8]);
        }
    ROI_BEGIN();
    for (size_t r = 0; r < rounds; ++r)
        for (size_t start = 0; start < stream_lines; start += chunk_lines) {
            /* Exactly two full hot sweeps per chunk, never per element. */
            for (size_t pass = 0; pass < 2; ++pass)
                for (size_t i = 0; i < hot_lines; ++i) {
                    size_t line = (i & 1) ? hot_lines - 1 - i / 2 : i / 2;
                    sum += hot_load(&hot[line * 8]);
                }
            size_t count = stream_lines - start;
            if (count > chunk_lines) count = chunk_lines;
            for (size_t i = start; i < start + count; ++i)
                sum += stream_load(&stream[i * 8]);
        }
    ROI_END();
    printf("mixed hot_KiB=%zu stream_KiB=%zu chunk_KiB=%zu rounds=%zu "
           "checksum=%" PRIu64 " expected=%" PRIu64 " warm_checksum=%" PRIu64
           "\n", hk, sk, ck, rounds, sum, expected, warm);
    free((void *)hot); free((void *)stream);
    if (sum != expected || warm != warm_expected) {
        fputs("checksum mismatch\n", stderr);
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}
