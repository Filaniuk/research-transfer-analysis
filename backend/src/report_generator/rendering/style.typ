// Shared look of every section: colours, fonts and the few text helpers.
#let ink = rgb("#1f2a33")
#let accent = rgb("#163d33")
#let muted = rgb("#6b7785")
#let rule = luma(215)
#let tint = rgb("#f5f7f8")
// smallest text anywhere in the report, kept readable in print
#let small = 9pt
#let sans = "Carlito"
#let serif = "Liberation Serif"

#let labels = (
  de: (
    kicker: "Forschungsbericht",
    leads: "Projektleitung",
    institutions: "Beteiligte Institutionen",
    focus: "Schwerpunkt",
    contact: "Kontakt",
    coordinator: "Koordination",
    page: "Seite",
    of: "von",
  ),
  en: (
    kicker: "Research report",
    leads: "Project leads",
    institutions: "Participating institutions",
    focus: "Focus",
    contact: "Contact",
    coordinator: "Coordinator",
    page: "Page",
    of: "of",
  ),
)

// the only inline markup model text may use: **bold**
#let rich(text) = text.split("**").enumerate().map(((index, part)) => if calc.odd(index) { strong(part) } else { part }).join()

// tracking above 0.12em splits words into letters for PDF search, copy and screen readers
#let label(text, fill: muted) = std.text(font: sans, size: small, weight: "bold", tracking: 0.1em, fill: fill, upper(text))
