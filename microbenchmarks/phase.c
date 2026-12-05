/* phase [stream_KiB=4096] [hot_KiB=128] [reuse_passes=8]
 * WSL: gcc -std=c11 -O2 -fno-unroll-loops -fno-tree-vectorize -static phase.c -o phase
 * Optional ROI: add -DGEM5_ROI, gem5 include path and matching m5ops library.
 * Default build is standalone; initialization/expectation setup is outside ROI.
 */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

#ifdef GEM5_ROI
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

/* Both phases call this one physical load instruction (same PC).
 * Sequential reuse may become LLC hits: a miss/fill-trained detector receives
 * NO direct hit feedback, so confidence adaptation is not guaranteed.
 * One ROI spans both phases; no boundary reset interrupts learned state.
 */
LOAD_FN static uint64_t load_word(const volatile uint64_t *p)
{
    return *p;
}

int main(int argc, char **argv)
{
    size_t sk = argc > 1 ? positive(argv[1], 65536) : 4096;
    size_t hk = argc > 2 ? positive(argv[2], 65536) : 128;
    size_t passes = argc > 3 ? positive(argv[3], 1000000) : 8;
    size_t sb = bytes(sk), hb = bytes(hk);
    if (argc > 4 || !sb || !hb || !passes || hb >= sb) {
        fprintf(stderr, "usage: %s [stream_KiB=4096] [hot_KiB=128] "
                "[reuse_passes=8]\n"
                "sizes: 1..65536 KiB, hot < stream; passes: 1..1000000\n", argv[0]);
        return EXIT_FAILURE;
    }
    volatile uint64_t *stream = aligned_alloc(64, sb);
    volatile uint64_t *hot = aligned_alloc(64, hb);
    if (!stream || !hot) {
        fputs("allocation failed\n", stderr);
        free((void *)stream); free((void *)hot);
        return EXIT_FAILURE;
    }
    uint64_t ss = 0, hs = 0;
    size_t sw = sb / sizeof(*stream), hw = hb / sizeof(*hot);
    for (size_t i = 0; i < sw; ++i) {
        uint64_t value = (uint64_t)i + 1;
        stream[i] = value;
        if (i % 8 == 0) ss += value;
    }
    for (size_t i = 0; i < hw; ++i) {
        uint64_t value = (uint64_t)i + 3;
        hot[i] = value;
        if (i % 8 == 0) hs += value;
    }
    uint64_t expected = ss + hs * (uint64_t)passes;
    uint64_t sum = 0;
    ROI_BEGIN();
    for (size_t i = 0; i < sw; i += 8)
        sum += load_word(&stream[i]);
    for (size_t p = 0; p < passes; ++p)
        for (size_t i = 0; i < hw; i += 8)
            sum += load_word(&hot[i]);
    ROI_END();
    printf("phase stream_KiB=%zu hot_KiB=%zu reuse_passes=%zu "
           "checksum=%" PRIu64 " expected=%" PRIu64 "\n",
           sk, hk, passes, sum, expected);
    free((void *)stream); free((void *)hot);
    if (sum != expected) {
        fputs("checksum mismatch\n", stderr);
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}
