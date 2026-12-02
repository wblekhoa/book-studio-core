"""Write a tiny synthetic EPUB (no third-party content) for eval workspaces."""
import sys
import zipfile

CHAPTER = """<?xml version="1.0" encoding="UTF-8"?>
<html xmlns="http://www.w3.org/1999/xhtml"><head><title>Chapter One</title></head>
<body><section><h1>Make the important choice obvious</h1>
<p>Readers should not have to decode a primary action.</p>
<p>Clarity reduces avoidable hesitation.</p>
<p>A clear label helps people decide quickly.</p></section></body></html>
"""
TITLE = """<?xml version="1.0" encoding="UTF-8"?>
<html xmlns="http://www.w3.org/1999/xhtml"><head><title>Sample Book</title></head>
<body><section><h1>Sample Book</h1><p>A small synthetic book.</p></section></body></html>
"""
OPF = """<?xml version="1.0" encoding="UTF-8"?>
<package version="3.0" unique-identifier="id" xmlns="http://www.idpf.org/2007/opf">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">urn:uuid:book-studio-eval</dc:identifier>
<dc:title>Sample Book</dc:title><dc:language>en</dc:language></metadata>
<manifest><item id="title" href="text/title.xhtml" media-type="application/xhtml+xml"/>
<item id="chapter" href="text/chapter.xhtml" media-type="application/xhtml+xml"/></manifest>
<spine><itemref idref="title"/><itemref idref="chapter"/></spine></package>
"""
CONTAINER = """<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>
"""

GENRES = {
    "genre-technical": (
        "Signal Grid",
        ["Signal Grid uses a cache key. A cache key identifies a saved result.",
         "Signal Grid checks the cache key before each read.",
         "Signal Grid replaces the cache key when the input changes."],
    ),
    "genre-self-help": (
        "One Gentle Step",
        ["You can begin with one small pause. You do not need a perfect morning.",
         "When you feel rushed, let your hands rest. Give yourself a quiet breath.",
         "You may try again tomorrow. Your next small step is enough for today."],
    ),
    "genre-literary": (
        "The Lantern",
        ['The rain had folded the street into silver. Mara held the unlit lantern.',
         '“Will you wait?” she asked. “Until the bell,” Ivo said.',
         'She smiled at the dark glass. Somewhere beyond the roofs, a bell forgot to ring.'],
    ),
}
if len(sys.argv) > 2:
    from html import escape
    title, paragraphs = GENRES[sys.argv[2]]
    CHAPTER = ('<html xmlns="http://www.w3.org/1999/xhtml"><head><title>' + escape(title)
               + '</title></head><body><section><h1>' + escape(title) + '</h1>'
               + ''.join('<p>' + escape(text) + '</p>' for text in paragraphs)
               + '</section></body></html>')

with zipfile.ZipFile(sys.argv[1], "w") as book:
    book.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip", compress_type=zipfile.ZIP_STORED)
    for name, text in (("META-INF/container.xml", CONTAINER), ("OEBPS/content.opf", OPF),
                       ("OEBPS/text/title.xhtml", TITLE), ("OEBPS/text/chapter.xhtml", CHAPTER)):
        book.writestr(name, text, compress_type=zipfile.ZIP_DEFLATED)
