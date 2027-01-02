"""Original, redistributable page programs for the crawler and installed package.

Each case gives the second page's operators, drawing order and expected reading
text. Keep whitespace exact so that joined words and misplaced cells fail.
"""

LAYOUT_CASES = (
    ("scaled cells", "1 0 0 -1 0 100 cm BT /F 8 Tf 1 0 0 -1 5 12 Tm (Total) Tj ET "
     "q .75 0 0 1 5 30 cm BT /F 8 Tf 1 0 0 -1 0 0 Tm (12) Tj ET Q "
     "q .75 0 0 1 45 30 cm BT /F 8 Tf 1 0 0 -1 0 0 Tm (34) Tj ET Q",
     "Total1234", "Total\n12\t34"),
    ("word gaps", "BT /F 9 Tf 5 50 Td [(Sea) -30 (rch) -300 (terms)] TJ ET",
     "Searchterms", "Search terms"),
    ("bottom first", "BT /F 9 Tf 5 10 Td (End) Tj ET BT 5 30 Td (Body) Tj ET BT 5 50 Td (Title) Tj ET",
     "EndBodyTitle", "Title\nBody\nEnd"),
    ("column first", "BT /F 9 Tf 5 50 Td (May) Tj ET BT 5 30 Td (June) Tj ET "
     "BT 80 50 Td (12) Tj ET BT 80 30 Td (3) Tj ET",
     "MayJune123", "May\t12\nJune\t3"),
)
