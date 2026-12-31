"""A small PDF with invented text."""

_STREAM = "BT /F1 18 Tf 72 720 Td ({text}) Tj ET"
_OBJECTS = (
    "<</Type/Catalog/Pages 2 0 R>>",
    "<</Type/Pages/Kids[3 0 R]/Count 1>>",
    "<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R"
    "/Resources<</Font<</F1 5 0 R>>>>>>",
    "<</Length {length}>>stream\n{stream}\nendstream",
    "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
)


def letter(text: str) -> bytes:
    """Return a page with one line. ``text`` is plain ASCII without brackets."""
    stream = _STREAM.format(text=text)
    parts = ["%PDF-1.4\n"]
    offsets = []
    for number, body in enumerate(_OBJECTS, start=1):
        offsets.append(sum(map(len, parts)))
        filled = body.replace("{length}", str(len(stream))).replace("{stream}", stream)
        parts.append(f"{number} 0 obj{filled}endobj\n")
    pdf = "".join(parts)
    entries = "".join(f"{offset:010} 00000 n \n" for offset in offsets)
    table = f"xref\n0 6\n0000000000 65535 f \n{entries}"
    trailer = f"trailer<</Size 6/Root 1 0 R>>\nstartxref\n{len(pdf)}\n%%EOF"
    return f"{pdf}{table}{trailer}".encode("ascii")
