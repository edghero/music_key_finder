from html import escape

from theory.scales import NOTES_SHARP, get_note_index

STANDARD_TUNING = [
    ("e", 64),
    ("B", 59),
    ("G", 55),
    ("D", 50),
    ("A", 45),
    ("E", 40),
]
POSITION_COLORS = ("#2563eb", "#087c60", "#ad2374")


def get_fret_note(open_note, fret):
    note_index = (get_note_index(open_note) + fret) % len(NOTES_SHARP)
    return NOTES_SHARP[note_index]


def _position_outline(position, frets, offset):
    left = [max(0, row[0] - 0.2) + 0.015 for row in position]
    right = [row[-1] + 0.785 for row in position]

    def edge(offsets, inset, direction):
        points = [(offsets[0] + direction * inset, 0.02 + inset)]
        for boundary, (above, below) in enumerate(zip(offsets, offsets[1:]), start=1):
            if above != below:
                # Inset the horizontal step toward the wider of the two rows.
                step = -inset if direction * (below - above) > 0 else inset
                points.extend([
                    (above + direction * inset, boundary + step),
                    (below + direction * inset, boundary + step),
                ])
        points.append((offsets[-1] + direction * inset, len(position) - 0.02 - inset))
        return points

    # The two closed contours leave the fretboard visible inside the outline.
    outer = edge(left, offset, 1) + edge(right, offset, -1)[::-1]
    inner = edge(right, offset + 0.06, -1) + edge(left, offset + 0.06, 1)[::-1]
    points = outer + [outer[0]] + inner + [inner[0], outer[0]]
    return ", ".join(f"{100 * x / (frets + 0.8):.3f}% {100 * y / len(position):.3f}%" for x, y in points)


def render_fretboard_html(
    highlight_notes, root_note=None, title="Guitar Fretboard", frets=12, note_labels=None, *,
    selectable=False, positions=(), root_notes=(),
):
    if positions:
        frets = max(frets, max(row[-1] for _, position in positions for row in position))
    labels = note_labels or highlight_notes
    highlighted_notes = {
        get_note_index(note): label
        for note, label in zip(highlight_notes, labels)
    }
    root_indexes = {get_note_index(note) for note in root_notes}
    if root_note:
        root_indexes.add(get_note_index(root_note))
    fret_numbers = "".join(
        f'<div class="fret-number">{fret}</div>'
        for fret in range(frets + 1)
    )

    string_rows = []
    tag = "button" if selectable else "div"
    for string_number, (string_label, open_midi) in enumerate(STANDARD_TUNING, start=1):
        open_note = NOTES_SHARP[open_midi % len(NOTES_SHARP)]
        fret_cells = []

        for fret in range(frets + 1):
            note = get_fret_note(open_note, fret)
            note_index = get_note_index(note)
            is_highlighted = note_index in highlighted_notes
            is_root = note_index in root_indexes
            classes = ["fret-cell"]

            if fret == 0:
                classes.append("open-fret")
            if is_highlighted:
                classes.append("highlighted")
            if is_root:
                classes.append("root-note")

            label = note if selectable else highlighted_notes.get(note_index, "")
            attributes = ""
            if selectable:
                midi_note = open_midi + fret
                pressed = str(is_highlighted).lower()
                name = f"{note}, string {string_number}, {'open' if fret == 0 else f'fret {fret}'}"
                attributes = (
                    f' type="button" data-note="{note_index}" data-midi="{midi_note}"'
                    f' aria-label="{escape(name)}" aria-pressed="{pressed}"'
                )
            fret_cells.append(
                f'<{tag} class="{" ".join(classes)}"{attributes}>'
                f'<span class="string-line"></span>'
                f'<span class="note-dot">{escape(label)}</span>'
                f"</{tag}>"
            )

        string_rows.append(
            f"""
            <div class="fretboard-row">
                <div class="string-label">{escape(string_label)}</div>
                <div class="frets">{''.join(fret_cells)}</div>
            </div>
            """
        )

    marker_cells = []
    for fret in range(frets + 1):
        marker = "dot" if fret % 12 in (3, 5, 7, 9) else ""
        marker = "double-dot" if fret and fret % 12 == 0 else marker
        marker_cells.append(f'<div class="fret-marker {marker}"></div>')

    title_html = f'<p class="guitar-title">{escape(title)}</p>' if title else ""
    top_margin = "1.25rem" if title else "0"
    min_grid_width = max(720, 44 * (frets + 0.8))
    open_width = "minmax(0, 0.8fr)" if positions else "0.8fr"
    fret_width = "minmax(0, 1fr)" if positions else "minmax(44px, 1fr)"
    lassos, legend_items = [], []
    for index, ((label, position), color) in enumerate(zip(positions, POSITION_COLORS)):
        # Give shared edges separate lines where positions overlap.
        outline = _position_outline(position, frets, offset=0.08 * index)
        lassos.append(
            f'<div class="position-lasso" aria-hidden="true" '
            f'style="background: {color}; clip-path: polygon(evenodd, {outline})"></div>'
        )
        legend_items.append(
            f'<span><i aria-hidden="true" style="background: {color}"></i>{escape(label)}</span>'
        )
    legend = f'<div class="position-legend">{"".join(legend_items)}</div>' if len(positions) > 1 else ""

    return f"""
    <style>
        .guitar-wrapper {{
            margin-top: {top_margin};
            width: 100%;
            max-width: 980px;
        }}

        .guitar-title {{
            margin: 0 0 0.45rem 0;
            font-size: 1rem;
            font-weight: 600;
        }}

        .fretboard {{
            width: 100%;
            overflow-x: auto;
            padding: 0.75rem 0.75rem 0.6rem;
            border: 1px solid #c7cbd1;
            border-radius: 8px;
            background: #f9fafb;
        }}

        .fret-numbers,
        .marker-row,
        .frets {{
            display: grid;
            grid-template-columns: {open_width} repeat({frets}, {fret_width});
            min-width: {min_grid_width:g}px;
        }}

        .fretboard-strings {{
            position: relative;
            min-width: calc({min_grid_width:g}px + 2rem);
        }}

        .position-lasso {{
            position: absolute;
            inset: 0 0 0 2rem;
            pointer-events: none;
        }}

        .position-legend {{
            display: flex;
            flex-wrap: wrap;
            gap: 0.35rem 1rem;
            margin: 0 0 0.5rem;
            font: 0.85rem system-ui, sans-serif;
            color-scheme: light dark;
            color: CanvasText;
        }}

        .position-legend span {{
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
        }}

        .position-legend i {{
            width: 0.9rem;
            height: 0.2rem;
            border-radius: 2px;
        }}

        .fret-numbers,
        .marker-row {{
            margin-left: 2rem;
        }}

        .fret-number {{
            min-height: 1.15rem;
            color: #64748b;
            font-size: 0.72rem;
            font-weight: 700;
            text-align: center;
        }}

        .fretboard-row {{
            display: grid;
            grid-template-columns: 2rem 1fr;
            align-items: center;
        }}

        .string-label {{
            color: #475569;
            font-size: 0.78rem;
            font-weight: 700;
            text-align: center;
        }}

        .fret-cell {{
            position: relative;
            box-sizing: border-box;
            min-height: 42px;
            border-left: 2px solid #c9a227;
            display: flex;
            align-items: center;
            justify-content: center;
        }}

        .fret-cell:last-child {{
            border-right: 2px solid #c9a227;
        }}

        .open-fret {{
            border-left: 5px solid #475569;
            background: rgba(226, 232, 240, 0.45);
        }}

        .string-line {{
            position: absolute;
            left: 0;
            right: 0;
            top: 50%;
            height: 2px;
            transform: translateY(-50%);
            background: #94a3b8;
        }}

        .note-dot {{
            position: relative;
            z-index: 1;
            display: none;
            min-width: 30px;
            height: 30px;
            padding: 0 0.35rem;
            align-items: center;
            justify-content: center;
            border-radius: 999px;
            background: #0f172a;
            color: #f8fafc;
            font-size: 0.72rem;
            font-weight: 800;
            line-height: 30px;
            text-align: center;
            box-shadow: 0 2px 6px rgba(15, 23, 42, 0.24);
        }}

        .highlighted .note-dot {{
            display: inline-flex;
        }}

        .root-note .note-dot {{
            background: #f59e0b;
            color: #111827;
            outline: 2px solid #92400e;
            outline-offset: 1px;
        }}

        .fret-marker {{
            min-height: 18px;
            display: flex;
            align-items: center;
            justify-content: center;
        }}

        .fret-marker.dot::after {{
            content: "";
            width: 7px;
            height: 7px;
            border-radius: 999px;
            background: #cbd5e1;
        }}

        .fret-marker.double-dot::after {{
            content: "";
            width: 18px;
            height: 7px;
            border-radius: 999px;
            background: linear-gradient(90deg, #cbd5e1 0 7px, transparent 7px 11px, #cbd5e1 11px 18px);
        }}
    </style>
    <div class="guitar-wrapper">
        {title_html}
        {legend}
        <div class="fretboard">
            <div class="fret-numbers">{fret_numbers}</div>
            <div class="fretboard-strings">
                {''.join(string_rows)}
                {''.join(lassos)}
            </div>
            <div class="marker-row">{''.join(marker_cells)}</div>
        </div>
    </div>
    """
