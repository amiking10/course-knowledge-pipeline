"""Small bilingual search hints. Only activate translations backed by this course."""
import re
from collections import defaultdict

# Canonical labels and alternatives are navigation metadata, never quotations.
GROUPS = (
    ("virtual memory", "זיכרון וירטואלי", "זכרון וירטואלי"),
    ("spatial locality", "לוקאליות מרחבית", "מקומיות מרחבית"),
    ("temporal locality", "לוקאליות בזמן", "מקומיות בזמן"),
    ("page fault", "page faults", "שגיאת דף", "תקלת דף", "פסיקת דף"),
    ("page table", "page tables", "טבלת דפים", "טבלאות דפים"),
    ("translation lookaside buffer", "TLB", "מטמון תרגום כתובות"),
    ("context switch", "context switching", "החלפת הקשר", "חילוף הקשר"),
    ("lazy allocation", "הקצאה עצלה"),
    ("copy on write", "copy-on-write", "העתקה בכתיבה"),
    ("demand paging", "דפדוף לפי דרישה"),
    ("deadlock", "deadlocks", "קיפאון", "קפאון"),
    ("timer interrupt", "timer interrupts", "פסיקת שעון", "פסיקות שעון"),
    ("kernel address space", "מרחב הכתובות של הגרעין"),
    ("system call arguments", "ארגומנטים לקריאת מערכת"),
    ("buffer cache", "מטמון חוצצים"),
    ("physical memory allocation", "הקצאת זיכרון פיזי"),
    ("file descriptor", "file descriptors", "מתאר קובץ"),
    ("scheduling", "scheduler", "זימון תהליכים", "תזמון תהליכים", "מזמן"),
    ("round robin", "זימון מעגלי"),
    ("shortest remaining time first", "SRTF", "הזמן הנותר הקצר ביותר"),
    ("shortest job first", "SJF", "העבודה הקצרה ביותר תחילה"),
    ("first come first served", "FCFS", "כל הקודם זוכה"),
    ("kernel mode", "מצב גרעין"),
    ("system call", "system calls", "קריאת מערכת", "קריאות מערכת"),
    ("interrupt", "interrupts", "פסיקות", "פסיקה"),
    ("Fourier transform", "התמרת פורייה", "התמרת פוריה", "התמרת פורייר"),
    ("Hilbert transform", "התמרת הילברט"),
    ("complex envelope", "מעטפת מרוכבת", "מעטפת קומפלקסית"),
    ("amplitude modulation", "אפנון תנופה", "אפנון משרעת"),
    ("frequency modulation", "אפנון תדר"),
    ("phase modulation", "אפנון מופע", "אפנון פאזה"),
    ("single sideband", "SSB", "פס צד יחיד"),
    ("signal to noise ratio", "SNR", "יחס אות לרעש"),
    ("bandwidth", "רוחב פס", "רוחב הפס"),
    ("sampling", "דגימה", "דגימות"),
    ("aliasing", "קיפול תדרים"),
    ("radiation pattern", "עקום קרינה", "תבנית קרינה"),
    ("array factor", "גורם מערך", "פקטור המערך"),
    ("polarization", "קיטוב"), ("near field", "שדה קרוב"),
    ("far field", "שדה רחוק"), ("antenna", "antennas", "אנטנות", "אנטנה"),
)
BY_WORD = {word.casefold(): group for group in GROUPS for word in group}
PATTERN = re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, sorted(BY_WORD, key=len, reverse=True))) + r")(?!\w)", re.I)


PREFIXED = re.compile(r"(?<!\w)[ובכלמשה]{1,2}(" + "|".join(
    re.escape(word) for word in sorted(BY_WORD, key=len, reverse=True) if not word.isascii()
) + r")(?!\w)")


def matches(text):
    return {m[0].casefold() for m in PATTERN.finditer(text)}


def vocabulary(bodies):
    found = defaultdict(set)
    for body in bodies:
        for word in matches(body):
            found[BY_WORD[word]].add(word)
    return found


def expand(query, terms):
    if not re.search("[א-ת]", query):
        return query
    # Strip only a prefix attached to a recognized phrase. The leading he in
    # החלפת is part of the term itself, not a removable article.
    phrases = matches(query)
    phrases.update(m[1].casefold() for m in PREFIXED.finditer(query))
    extra = set()
    for phrase in phrases:
        if not re.search("[א-ת]", phrase):
            continue
        group = BY_WORD[phrase]
        observed = terms.get(group, set())
        if not phrases.intersection(observed):
            extra.update(word for word in observed if word.isascii())
    return " ".join([query, *sorted(extra)])
