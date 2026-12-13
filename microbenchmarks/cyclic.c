/* cyclic [bg_KiB=512] [work_KiB=192] [passes=8]
 * Regression stress test from Proposal: "working sets near cache capacity /
 * cyclic scan around LLC capacity".
 * Outside ROI: initialize work[] and then sweep bg[] (> LLC) so LLC ways hold
 * non-streaming background lines (RRPV=2 / recent ticks) while work[] is cold.
 * Inside ROI: sequentially scan work[] (which FITS in 256 KiB LLC) multiple
 * passes with a constant +64B stride.
 * Plain SRRIP/LRU bring work[] into LLC on pass 1 and hit passes 2..passes;
 * a stride-only stream detector misclassifies the regular scan as non-reusable,
 * inserting at RRPV=3 / tick=1 and causing self-eviction thrashing.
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

static size_t positive(const char *s, size_t limit)
{
    size_t n = 0;
    if (*s == '\0') return 0;
    for (; *s; ++s) {
        if (*s < '0' || *s > '9') return 0;
        size_t d = (size_t)(*s - '0');
        if (n > (limit - d) / 10) return 0;
        n = n * 10 + d;
    }
    return n;
}

static size_t bytes(size_t kib)
{
    if (!kib || kib > 65536 || kib > SIZE_MAX / 1024) return 0;
    size_t n = kib * 1024;
    return n >= 64 && n % 64 == 0 ? n : 0;
}

LOAD_FN static uint64_t bg_load(const volatile uint64_t *p) { return *p; }
LOAD_FN static uint64_t work_load(const volatile uint64_t *p) { return *p; }

int main(int argc, char **argv)
{
    size_t bg_k = argc > 1 ? positive(argv[1], 65536) : 512;
    size_t wk_k = argc > 2 ? positive(argv[2], 65536) : 192;
    size_t passes = argc > 3 ? positive(argv[3], 1000000) : 8;
    size_t bg_b = bytes(bg_k), wk_b = bytes(wk_k);
    if (argc > 4 || !bg_b || !wk_b || !passes) {
        fprintf(stderr, "usage: %s [bg_KiB=512] [work_KiB=192] [passes=8]\n", argv[0]);
        return EXIT_FAILURE;
    }
    volatile uint64_t *work = aligned_alloc(64, wk_b);
    volatile uint64_t *bg = aligned_alloc(64, bg_b);
    if (!work || !bg) {
        fputs("allocation failed\n", stderr);
        free((void *)work); free((void *)bg);
        return EXIT_FAILURE;
    }
    size_t wk_w = wk_b / sizeof(*work), bg_w = bg_b / sizeof(*bg);
    uint64_t per_pass = 0;
    for (size_t i = 0; i < wk_w; ++i) {
        uint64_t v = (uint64_t)i + 3;
        work[i] = v;
        if (i % 8 == 0) per_pass += v;
    }
    /* Fill LLC with background lines using irregular (zigzag) accesses twice
     * so background lines occupy LLC ways with normal priority (RRPV=0/2) and
     * work[] is completely evicted before ROI begins. */
    for (size_t i = 0; i < bg_w; ++i) bg[i] = (uint64_t)i + 1;
    uint64_t bg_sum = 0;
    size_t bg_lines = bg_w / 8;
    for (int rep = 0; rep < 2; ++rep) {
        for (size_t k = 0; k < bg_lines; ++k) {
            size_t idx = (k & 1) ? (bg_lines - 1 - k / 2) : (k / 2);
            bg_sum += bg_load(&bg[idx * 8]);
        }
    }

    uint64_t expected = per_pass * (uint64_t)passes;
    uint64_t sum = 0;
    ROI_BEGIN();
    for (size_t p = 0; p < passes; ++p)
        for (size_t i = 0; i < wk_w; i += 8)
            sum += work_load(&work[i]);
    ROI_END();

    printf("cyclic bg_KiB=%zu work_KiB=%zu passes=%zu checksum=%" PRIu64
           " expected=%" PRIu64 " bg=%" PRIu64 "\n",
           bg_k, wk_k, passes, sum, expected, bg_sum);
    free((void *)work);
    free((void *)bg);
    return sum == expected ? EXIT_SUCCESS : EXIT_FAILURE;
}
