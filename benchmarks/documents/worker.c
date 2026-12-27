// Isolate native code and peak RSS from Python. Only time document_run_v1.
#define _DARWIN_C_SOURCE
#define _POSIX_C_SOURCE 200809L
#include "adapter.h"
#include <dlfcn.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <time.h>

static uint64_t now(void)
{
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC_RAW, &ts)) {
        perror("clock_gettime");
        exit(1);
    }
    return (uint64_t)ts.tv_sec * 1000000000 + ts.tv_nsec;
}

static uint64_t peak_bytes(void)
{
#ifdef __APPLE__
    struct rusage usage;
    if (getrusage(RUSAGE_SELF, &usage)) {
        perror("getrusage");
        exit(1);
    }
    return usage.ru_maxrss;
#else
    // Linux ru_maxrss may include the launcher before exec. VmHWM is
    // specific to this process image. Read it only after the last sample.
    FILE *file = fopen("/proc/self/status", "r");
    char line[256];
    uint64_t kib;
    while (file && fgets(line, sizeof(line), file)) {
        if (sscanf(line, "VmHWM: %" SCNu64 " kB", &kib) == 1) {
            fclose(file);
            return kib * 1024;
        }
    }
    fprintf(stderr, "missing VmHWM in /proc/self/status\n");
    exit(1);
#endif
}

static void *load(const char *path, int flags)
{
    void *handle = dlopen(path, RTLD_NOW | flags);
    if (!handle) {
        fprintf(stderr, "%s\n", dlerror());
        exit(1);
    }
    return handle;
}

int main(int argc, char **argv)
{
    if (argc != 8)
        return 1;
    // Load exactly the wheel binary the caller fingerprinted.
    if (argv[1][0])
        load(argv[1], RTLD_GLOBAL);
    void *adapter = load(argv[2], RTLD_LOCAL);
    uint32_t (*init)(void) = dlsym(adapter, "document_init_v1");
    uint64_t (*run)(uint32_t, const uint8_t *, size_t, uint32_t *, size_t) =
        dlsym(adapter, "document_run_v1");
    void (*drop)(void) = dlsym(adapter, "document_drop_v1");
    if (!init || !run || !drop) {
        fprintf(stderr, "missing document adapter v1 symbols\n");
        return 1;
    }
    uint32_t stage = strtoul(argv[3], NULL, 10);
    size_t bytes = strtoul(argv[4], NULL, 10), count = strtoul(argv[5], NULL, 10);
    size_t warmups = strtoul(argv[6], NULL, 10), samples = strtoul(argv[7], NULL, 10);
    if (!bytes || !count || count > SIZE_MAX / sizeof(uint32_t) ||
        warmups > 1000000 || samples > 1000000)
        return 1;
    uint8_t *pdf = malloc(bytes);
    uint32_t *expected = malloc(count * sizeof(*expected));
    uint32_t *actual = malloc(count * sizeof(*actual));
    uint64_t *times = calloc(samples + 1, sizeof(*times));
    if (!pdf || !expected || !actual || !times ||
        fread(pdf, 1, bytes, stdin) != bytes ||
        fread(expected, sizeof(*expected), count, stdin) != count)
        return 1;
    uint32_t stages = init();
    if (!stages || (stages & ~(OPEN | PAGES | OPERATIONS | OBJECTS)))
        return 1;
    if (!(stage & stages)) {
        drop();
        puts("{\"unsupported\":true}");
        return 0;
    }

    // A checked untimed preflight precedes every warmup and measurement series.
    for (size_t i = 0; i < 1 + warmups + samples; ++i) {
        memset(actual, 0xff, count * sizeof(*actual));
        int timed = i > warmups;
        uint64_t start = timed ? now() : 0;
        uint64_t used = run(stage, pdf, bytes, actual, count);
        if (timed)
            times[i - warmups - 1] = now() - start;
        if (used != count) {
            fprintf(stderr, "iteration %zu: expected %zu words, got %" PRIu64 "\n", i, count, used);
            return 1;
        }
        for (size_t j = 0; j < count; ++j) {
            if (actual[j] != expected[j]) {
                fprintf(stderr, "iteration %zu word %zu: expected %u, got %u\n",
                        i, j, expected[j], actual[j]);
                return 1;
            }
        }
    }
    drop();
    printf("{\"peak_rss_bytes\":%" PRIu64 ",\"samples_ns\":[", peak_bytes());
    for (size_t i = 0; i < samples; ++i)
        printf("%s%" PRIu64, i ? "," : "", times[i]);
    puts("]}");
    free(times);
    free(actual);
    free(expected);
    free(pdf);
    return 0;
}
