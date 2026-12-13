/* stream [size_KiB=4096] [passes=1]
 * WSL: gcc -std=c11 -O2 -fno-unroll-loops -fno-tree-vectorize -static stream.c -o stream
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

LOAD_FN static uint64_t stream_load(const volatile uint64_t *p)
{
    return *p;
}

int main(int argc, char **argv)
{
    size_t kib = argc > 1 ? positive(argv[1], 65536) : 4096;
    size_t passes = argc > 2 ? positive(argv[2], 1000000) : 1;
    size_t nbytes = bytes(kib);
    if (argc > 3 || !nbytes || !passes) {
        fprintf(stderr, "usage: %s [size_KiB=4096] [passes=1]\n"
                "size: 1..65536 KiB; passes: 1..1000000\n", argv[0]);
        return EXIT_FAILURE;
    }
    volatile uint64_t *a = aligned_alloc(64, nbytes);
    if (!a) { perror("aligned_alloc"); return EXIT_FAILURE; }
    size_t words = nbytes / sizeof(*a);
    uint64_t per_pass = 0;
    for (size_t i = 0; i < words; ++i) {
        uint64_t value = (uint64_t)i + 1;
        a[i] = value;
        if (i % 8 == 0) per_pass += value;
    }
    uint64_t expected = per_pass * (uint64_t)passes;
    uint64_t sum = 0;
    ROI_BEGIN();
    for (size_t p = 0; p < passes; ++p)
        for (size_t i = 0; i < words; i += 8)
            sum += stream_load(&a[i]);
    ROI_END();
    printf("stream size_KiB=%zu passes=%zu checksum=%" PRIu64
           " expected=%" PRIu64 "\n", kib, passes, sum, expected);
    free((void *)a);
    if (sum != expected) {
        fputs("checksum mismatch\n", stderr);
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}
