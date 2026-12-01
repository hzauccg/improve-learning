"""Printed-to-PDF page mapping verified against the supplied editions' footers.

The scans omit blank pages between some chapters. Never infer source ranges
using one constant offset for an entire book.
"""
OFFSETS = {
    'intro': [(9, 8), (270, 7)],
    'basic': [(9, 8)],
    'advanced': [(11, 10), (68, 9), (81, 8), (152, 7), (227, 6)],
}

def printed_page(book, pdf_page):
    segments = OFFSETS[book]
    if pdf_page < segments[0][0]:
        return None
    return pdf_page - next(offset for start, offset in reversed(segments) if pdf_page >= start)

def pdf_page(book, printed, total):
    return next((p for p in range(1, total + 1) if printed_page(book, p) == printed), None)
