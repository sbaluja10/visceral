// Consume the public processor callbacks directly, without rendering a display list.
#include "adapter.h"
#include <mupdf/fitz.h>
#include <mupdf/pdf.h>

static fz_context *ctx;
static int diagnostic;

static void report(void *user, const char *message)
{
    diagnostic = 1;
    fprintf(stderr, "MuPDF: %s\n", message);
}

uint32_t document_init_v1(void)
{
    ctx = fz_new_context(NULL, NULL, FZ_STORE_DEFAULT);
    if (!ctx)
        return 0;
    fz_set_warning_callback(ctx, report, NULL);
    fz_set_error_callback(ctx, report, NULL);
    return OPEN | PAGES | OPERATIONS;
}

void document_drop_v1(void)
{
    fz_drop_context(ctx);
}

typedef struct {
    pdf_processor base;
    Output *out;
    uint32_t count;
} Recorder;

static Output *operation(pdf_processor *proc, uint32_t tag)
{
    Recorder *rec = (Recorder *)proc;
    rec->count++;
    put(rec->out, tag);
    return rec->out;
}

static void string(Output *out, const char *text, size_t length)
{
    put(out, length);
    for (size_t i = 0; i < length; ++i)
        put(out, (uint8_t)text[i]);
}

static void begin_text(fz_context *ctx, pdf_processor *proc) { operation(proc, BT); }
static void end_text(fz_context *ctx, pdf_processor *proc) { operation(proc, ET); }

static void font(fz_context *ctx, pdf_processor *proc, const char *name,
                 pdf_font_desc *desc, float size)
{
    Output *out = operation(proc, TF);
    string(out, name, strlen(name));
    number(out, size);
}

static void move(fz_context *ctx, pdf_processor *proc, float x, float y)
{
    Output *out = operation(proc, TD);
    number(out, x);
    number(out, y);
}

static void show(fz_context *ctx, pdf_processor *proc, char *text, size_t length)
{
    string(operation(proc, TJ), text, length);
}

static void contents(pdf_document *doc, pdf_obj *page, Output *out)
{
    size_t index = out->used;
    put(out, 0);
    if (out->failed)
        return;
    Recorder *rec = pdf_new_processor(ctx, sizeof(*rec));
    rec->out = out;
    rec->base.op_BT = begin_text;
    rec->base.op_ET = end_text;
    rec->base.op_Tf = font;
    rec->base.op_Td = move;
    rec->base.op_Tj = show;
    fz_try(ctx) {
        fz_cookie cookie = {0};
        pdf_obj *resources = pdf_dict_get_inheritable(ctx, page, PDF_NAME(Resources));
        pdf_obj *stm = pdf_dict_get(ctx, page, PDF_NAME(Contents));
        pdf_process_contents(ctx, &rec->base, doc, resources, stm, &cookie, NULL);
        pdf_close_processor(ctx, &rec->base);
        if (cookie.errors || cookie.incomplete)
            out->failed = 1;
        out->words[index] = rec->count;
    }
    fz_always(ctx)
        pdf_drop_processor(ctx, &rec->base);
    fz_catch(ctx)
        fz_rethrow(ctx);
}

uint64_t document_run_v1(uint32_t stage, const uint8_t *pdf, size_t bytes,
                       uint32_t *words, size_t capacity)
{
    Output out = {words, capacity, 0, 0};
    fz_stream *stream = NULL;
    pdf_document *doc = NULL;
    fz_var(stream);
    fz_var(doc);
    fz_try(ctx) {
        stream = fz_open_memory(ctx, pdf, bytes);
        doc = pdf_open_document_with_stream(ctx, stream);
        int count = pdf_count_pages(ctx, doc);
        put(&out, pdf_version(ctx, doc));
        put(&out, count);
        for (int i = 0; stage != OPEN && i < count && !out.failed; ++i) {
            pdf_obj *page = pdf_lookup_page_obj(ctx, doc, i);
            fz_rect box;
            fz_matrix transform;
            pdf_page_obj_transform(ctx, page, &box, &transform);
            box = fz_transform_rect(box, transform);
            number(&out, box.x1 - box.x0);
            number(&out, box.y1 - box.y0);
            if (stage == OPERATIONS)
                contents(doc, page, &out);
        }
        if (pdf_was_repaired(ctx, doc))
            out.failed = 1;
    }
    fz_always(ctx) {
        pdf_drop_document(ctx, doc);
        fz_drop_stream(ctx, stream);
    }
    fz_catch(ctx) {
        fz_report_error(ctx);
        return 0;
    }
    return diagnostic || out.failed ? 0 : out.used;
}
