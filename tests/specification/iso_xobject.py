"""Optional cross-check against an indexed page of the published standard."""

from iso_tables import blood, standard


def main():
    reader = standard()  # Digest-pinned PDF, kept outside source and artifacts.
    page = reader.pages[210]
    uses = [args for args, op in page.get_contents().operations if op == b"Do"]
    target = page["/Resources"]["/XObject"].raw_get("/Im0")
    image = target.get_object()
    profile = image["/ColorSpace"][1]
    if (uses != [["/Im0"]] or page.indirect_reference.idnum != 1513
            or (target.idnum, target.generation) != (64699, 0)
            or (reader.xref[0][1513], reader.xref[0][64699]) != (1019537, 8584005)
            or (image["/Subtype"], image["/Width"], image["/Height"], image["/BitsPerComponent"],
                image["/Filter"], image["/ColorSpace"][0], profile.idnum, profile.generation)
            != ("/Image", 163, 124, 8, "/DCTDecode", "/ICCBased", 1177, 0)):
        raise ValueError("Review the published page and its image dictionary")
    result = blood("native", "--tag", "assurance", "-k", "published Im0")
    if result["passed"] != 1:
        raise ValueError("Expected exactly one real XObject lookup")
    print("pypdf and Blood matched /Im0 on PDF page 211, with an opaque 4112-byte stream")


if __name__ == "__main__":
    main()
