#ifndef DOCUMENT_ADAPTER_H
#define DOCUMENT_ADAPTER_H
#include <stddef.h>
#include <stdint.h>

// C ABI, one single-threaded worker per engine, input and stage.
// init returns supported stage bits (zero on error). Run opens a fresh
// document and closes it before returning the written word count, or zero.
// Pointers are borrowed for one call. Never exceed capacity, measured in words.
enum { OPEN = 1, PAGES = 2, OPERATIONS = 4, OBJECTS = 8 };
uint32_t document_init_v1(void);
uint64_t document_run_v1(uint32_t stage, const uint8_t *pdf, size_t bytes,
                       uint32_t *words, size_t capacity);
void document_drop_v1(void);

// Native uint32_t words, all numbers integral and nonnegative in this corpus.
// OPEN = version (17 for 1.7), page count.
// PAGES adds width, height per page in document order.
// OPERATIONS adds count and these records immediately after EACH size:
//   BT | TF name-length name-bytes size | TD x y | TJ length bytes | ET
//   One word per byte. Decoded names exclude '/'. TJ here denotes lowercase Tj.
// OBJECTS instead adds count and records: type, size, x, y, length, UTF-16 units.
enum { BT = 1, TF, TD, TJ, ET };

typedef struct {
    uint32_t *words;
    size_t capacity;
    size_t used;
    int failed;
} Output;

static inline void put(Output *out, uint32_t word)
{
    if (out->used < out->capacity)
        out->words[out->used++] = word;
    else
        out->failed = 1;
}

static inline void number(Output *out, float value)
{
    if (!(value >= 0 && value < 0x1p32f) || (uint32_t)value != value)
        out->failed = 1;
    else
        put(out, (uint32_t)value);
}
#endif
