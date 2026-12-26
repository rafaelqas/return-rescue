from pathlib import Path

names = """layout-dashboard files history circle-help calendar-days plus arrow-right
clock-3 circle-check file-question triangle-alert circle-x search sliders-horizontal
chevron-right chevron-down x file-text truck receipt-text package check arrow-left
database snowflake calendar-clock undo-2 book-open shield-check folder-open
circle-alert refresh-cw list-filter arrow-up-down""".split()
svg = ['<svg xmlns="http://www.w3.org/2000/svg">']
for name in names:
    raw = Path(".tmp/node_modules/lucide-static/icons", name + ".svg").read_text()
    body = raw.split("<svg", 1)[1].split(">", 1)[1].split("</svg>")[0]
    svg.append(f'<symbol viewBox="0 0 24 24" id="{name}">{body}</symbol>')
Path("web/icons.svg").write_text("\n".join(svg) + "</svg>", encoding="utf-8")
