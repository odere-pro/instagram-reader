from PIL import ImageDraw, ImageFont

from kernel.models import Arrow, Drawing

INK = "black"
TIER_ROWS = "SABCD"
QUESTION = "?"
Pen = ImageDraw.ImageDraw
Place = tuple[int, int, int, int]


def write(pen: Pen, place: tuple[int, int], text: str, size: int = 30) -> None:
    pen.text(place, text, fill=INK, font=ImageFont.load_default(size))


def _stack(count: int) -> list[Place]:
    return [(230, 230 + 180 * row, 530, 300 + 180 * row) for row in range(count)]


def _tree(count: int) -> list[Place]:
    width = 660 // (count - 1)
    leaves = [(30 + width * n, 700, 10 + width * (n + 1), 770) for n in range(count - 1)]
    return [(260, 400, 460, 470), *leaves]


def _row(count: int) -> list[Place]:
    width = 680 // count
    return [(20 + width * n, 560, width * (n + 1) - 40, 630) for n in range(count)]


LAYOUTS = {"stack": _stack, "tree": _tree, "row": _row}


def _head(pen: Pen, x: int, y: int, dx: int, dy: int) -> None:
    side = ((x - 18 * dx - 10 * dy, y - 18 * dy - 10 * dx),
            (x - 18 * dx + 10 * dy, y - 18 * dy + 10 * dx))
    pen.polygon(((x, y), *side), fill=INK)


def _down(pen: Pen, start: Place, end: Place, label: str) -> None:
    x1, y1 = (start[0] + start[2]) // 2, start[3]
    x2, y2 = (end[0] + end[2]) // 2, end[1]
    pen.line((x1, y1, x2, y2), fill=INK, width=4)
    _head(pen, x2, y2, 0, 1)
    write(pen, (x1 + 16, (y1 + y2) // 2 - 16), label, 24)


def _right(pen: Pen, start: Place, end: Place, label: str) -> None:
    y = (start[1] + start[3]) // 2
    pen.line((start[2], y, end[0], y), fill=INK, width=4)
    _head(pen, end[0], y, 1, 0)
    write(pen, (start[2] + 4, y - 40), label, 24)


def _back(pen: Pen, start: Place, end: Place, label: str) -> None:
    y1, y2 = (start[1] + start[3]) // 2, (end[1] + end[3]) // 2
    pen.line(((start[0], y1), (130, y1), (130, y2), (end[0], y2)), fill=INK, width=4)
    _head(pen, end[0], y2, 1, 0)
    write(pen, (30, (y1 + y2) // 2 - 16), label, 24)


def _arrow(pen: Pen, start: Place, end: Place, label: str) -> None:
    if end[1] > start[1]:
        _down(pen, start, end, label)
    elif end[1] == start[1]:
        _right(pen, start, end, label)
    else:
        _back(pen, start, end, label)


def _drawn(arrow: Arrow, names: set[str]) -> bool:
    return arrow.start in names and arrow.end in names


def _diagram(pen: Pen, drawing: Drawing, layout: str, visible: int) -> None:
    every = LAYOUTS[layout](len(drawing.boxes))
    places = {box.name: place for box, place in zip(drawing.boxes, every, strict=True)}
    grouped = [(box.group, places[box.name]) for box in drawing.boxes if box.group]
    if grouped:
        top, bottom = grouped[0][1][1] - 60, grouped[-1][1][3] + 30
        pen.rectangle((80, top, 660, bottom), outline="orange", width=4)
        write(pen, (92, top + 8), grouped[0][0], 24)
    names = {box.name for box in drawing.boxes[:visible]}
    for arrow in drawing.arrows:
        if _drawn(arrow, names):
            _arrow(pen, places[arrow.start], places[arrow.end], arrow.label)
    for name in (box.name for box in drawing.boxes[:visible]):
        place = places[name]
        pen.rectangle(place, outline=INK, fill="white", width=4)
        write(pen, (place[0] + 14, place[1] + 16), name)


def _tiers(pen: Pen, drawing: Drawing, visible: int) -> None:
    shown = drawing.tiers[:visible]
    for row, tier in enumerate(TIER_ROWS):
        top = 300 + 130 * row
        pen.rectangle((20, top, 120, top + 120), fill="gold", outline=INK)
        write(pen, (55, top + 40), tier, 40)
        pen.rectangle((120, top, 700, top + 120), outline=INK)
        items = [t.item for t in shown if t.tier == tier]
        for place, item in enumerate(items):
            write(pen, (140 + 280 * place, top + 45), item, 26)


def _table(pen: Pen, drawing: Drawing) -> None:
    width = 660 // len(drawing.columns)
    for number, row in enumerate([drawing.columns, *drawing.rows]):
        top = 400 + 80 * number
        for place, text in enumerate(row):
            left = 30 + width * place
            pen.rectangle((left, top, left + width, top + 80), outline=INK)
            write(pen, (left + 16, top + 20), text)


def _app(pen: Pen, drawing: Drawing) -> None:
    pen.rounded_rectangle((40, 300, 680, 900), 40, fill="black")
    for row, texts in enumerate(drawing.rows):
        for place, text in enumerate(texts):
            left, top = 60 + 205 * place, 340 + 180 * row
            pen.rounded_rectangle((left, top, left + 190, top + 160), 20, fill="dimgray")
            pen.ellipse((left + 14, top + 20, left + 44, top + 50), fill="orange")
            pen.text((left + 10, top + 90), text, fill="white", font=ImageFont.load_default(20))


def _whiteboard(pen: Pen, drawing: Drawing) -> None:
    for row, texts in enumerate(drawing.rows):
        top = 260 + 130 * row
        for left in (50, 440):
            pen.line((left, top + 20, left + 60, top + 20), fill="blue", width=4)
            _head(pen, left + 60, top + 20, 1, 0)
        write(pen, (140, top), texts[0], 38)


def _terminal(pen: Pen, drawing: Drawing) -> None:
    pen.rectangle((20, 200, 700, 900), fill="black")
    for row, text in enumerate(text for texts in drawing.rows for text in texts):
        font = ImageFont.load_default(30)
        pen.text((50, 240 + 80 * row), text, fill="lightgreen", font=font)


def _line_chart(pen: Pen, drawing: Drawing) -> None:
    pen.line((80, 300, 80, 800, 680, 800), fill=INK, width=4)
    pen.line((80, 780, 250, 730, 420, 560, 660, 340), fill="blue", width=6)
    for place, text in enumerate(drawing.rows[0]):
        write(pen, (80 + 155 * place, 820), text, 26)


def _card(pen: Pen, drawing: Drawing) -> None:
    pen.rounded_rectangle((60, 300, 660, 360 + 150 * len(drawing.rows)), 30, outline=INK, width=4)
    for row, (label, value) in enumerate(drawing.rows):
        write(pen, (100, 340 + 150 * row), label, 24)
        write(pen, (100, 380 + 150 * row), value, 44)


def _groups(pen: Pen, drawing: Drawing) -> None:
    top = 220
    for group, label, value in drawing.rows:
        if group:
            write(pen, (40, top + 30), group, 36)
            top += 100
        write(pen, (60, top), label, 26)
        pen.rectangle((270, top, 270 + int(float(value) * 4), top + 40), fill="orange")
        write(pen, (600, top), value, 30)
        top += 80


def cover(pen: Pen, text: str) -> None:
    pen.rounded_rectangle((200, 470, 600, 760), 20, fill="purple", outline=INK, width=4)
    pen.text((230, 590), text, fill="white", font=ImageFont.load_default(44))


SPECIAL = {
    "whiteboard": _whiteboard,
    "terminal": _terminal,
    "line-chart": _line_chart,
    "card": _card,
    "groups": _groups,
}


def draw_infographic(pen: Pen, drawing: Drawing, layout: str, visible: int) -> None:
    write(pen, (40, 80), drawing.title, 44)
    if layout in SPECIAL:
        SPECIAL[layout](pen, drawing)
    elif drawing.kind == "diagram":
        _diagram(pen, drawing, layout, visible)
    elif drawing.kind == "tier_list":
        _tiers(pen, drawing, visible)
    elif drawing.kind == "picture":
        _app(pen, drawing)
    else:
        _table(pen, drawing)


def draw_screen(pen: Pen, texts: list[str], cards: int) -> None:
    if cards:
        for card in range(cards):
            pen.rectangle((40 + 130 * card, 600, 150 + 130 * card, 760), outline=INK, width=4)
            write(pen, (80 + 130 * card, 650), QUESTION, 48)
    else:
        pen.ellipse((260, 500, 460, 760), fill="tan", outline=INK, width=4)
        pen.rectangle((180, 760, 540, 1100), fill="steelblue")
    for row, text in enumerate(texts):
        write(pen, (60, 90 + 60 * row), text, 40)
