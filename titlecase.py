"""Initial capitals for page headings ("Watch news" -> "Watch News"). Units, brand spellings and short joining words stay as written."""
import re

MINOR = {"a", "an", "and", "as", "at", "but", "by", "for", "from", "in", "of", "on", "or", "the", "to", "vs", "with", "per", "mm", "m", "bph", "k", "kt"}

def title_case(text):
    words = str(text).split(" ")
    out = []
    for i, w in enumerate(words):
        parts = w.split("-")
        def cap(p, first):
            m = re.match(r"^([(\"'“]*)([a-z][a-z'’]*)([^A-Za-z]*)$", p)
            if not m or (m[2] in MINOR and not first): return p
            return m[1] + m[2][0].upper() + m[2][1:] + m[3]
        out.append("-".join(cap(p, i == 0 and j == 0) for j, p in enumerate(parts)))
    return " ".join(out)
