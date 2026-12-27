// FPDF_LoadPage parses content. Use GetPageSizeByIndexF for geometry alone.
#include "adapter.h"
#include <fpdf_edit.h>
#include <fpdf_sysfontinfo.h>
#include <fpdf_text.h>

uint32_t document_init_v1(void)
{
    FPDF_InitLibrary();
    // Use only built-in substitutes for the Standard 14 font in these inputs.
    static FPDF_SYSFONTINFO fonts = {.version = 1};
    FPDF_SetSystemFontInfo(&fonts);
    return OPEN | PAGES | OBJECTS;
}

void document_drop_v1(void)
{
    FPDF_DestroyLibrary();
}

static int text_object(FPDF_PAGEOBJECT obj, FPDF_TEXTPAGE text, Output *out)
{
    FS_MATRIX matrix;
    float size;
    FPDF_WCHAR buffer[256];
    if (!obj || FPDFPageObj_GetType(obj) != FPDF_PAGEOBJ_TEXT ||
        !FPDFTextObj_GetFontSize(obj, &size) || !FPDFPageObj_GetMatrix(obj, &matrix))
        return 0;
    unsigned long n = FPDFTextObj_GetText(obj, text, buffer, sizeof(buffer));
    if (n < 2 || n > sizeof(buffer) || n % 2 || buffer[n / 2 - 1])
        return 0;
    put(out, FPDF_PAGEOBJ_TEXT);
    number(out, size);
    number(out, matrix.e);
    number(out, matrix.f);
    put(out, n / 2 - 1);
    for (size_t i = 0; i < n / 2 - 1; ++i)
        put(out, buffer[i]);
    return !out->failed;
}

static int objects(FPDF_DOCUMENT doc, int index, Output *out)
{
    FPDF_PAGE page = FPDF_LoadPage(doc, index);
    if (!page)
        return 0;
    FPDF_TEXTPAGE text = FPDFText_LoadPage(page);
    int count = FPDFPage_CountObjects(page);
    int ok = text && count >= 0;
    put(out, count);
    for (int i = 0; ok && i < count; ++i)
        ok = text_object(FPDFPage_GetObject(page, i), text, out);
    if (text)
        FPDFText_ClosePage(text);
    FPDF_ClosePage(page);
    return ok;
}

uint64_t document_run_v1(uint32_t stage, const uint8_t *pdf, size_t bytes,
                       uint32_t *words, size_t capacity)
{
    FPDF_DOCUMENT doc = FPDF_LoadMemDocument64(pdf, bytes, NULL);
    if (!doc)
        return 0;
    Output out = {words, capacity, 0, 0};
    int version = 0;
    int count = FPDF_GetPageCount(doc);
    if (!FPDF_GetFileVersion(doc, &version) || !FPDF_DocumentHasValidCrossReferenceTable(doc))
        out.failed = 1;
    put(&out, version);
    put(&out, count);
    for (int i = 0; stage != OPEN && i < count && !out.failed; ++i) {
        FS_SIZEF size;
        if (!FPDF_GetPageSizeByIndexF(doc, i, &size)) {
            out.failed = 1;
            break;
        }
        number(&out, size.width);
        number(&out, size.height);
        if (stage == OBJECTS && !objects(doc, i, &out))
            out.failed = 1;
    }
    FPDF_CloseDocument(doc);
    return out.failed ? 0 : out.used;
}
