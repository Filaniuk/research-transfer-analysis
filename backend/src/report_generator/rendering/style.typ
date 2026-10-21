// Shared look of every section: colours, fonts and the few text helpers.
#let ink = rgb("#1f2a33")
#let accent = rgb("#163d33")
#let muted = rgb("#6b7785")
#let rule = luma(215)
#let tint = rgb("#f5f7f8")
// one colour per column in figures, like the project landscape
#let palette = (rgb("#1f7a6d"), rgb("#2c64a8"), rgb("#b9781a"))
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
    introduction: "Projekteinführung",
    introduction-subtitle: "Worum es im Projekt geht",
    logic: "Projektlogik",
    situation: "Ausgangslage",
    approach: "Ansatz",
    goal: "Ziel",
    status: "Stand",
    timeline: "Zeitplan",
    today: "heute",
    areas: "Arbeitsfelder",
    sources: "Quellen",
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
    introduction: "Project introduction",
    introduction-subtitle: "What the project is about",
    logic: "Project logic",
    situation: "Starting point",
    approach: "Approach",
    goal: "Goal",
    status: "Status",
    timeline: "Timeline",
    today: "today",
    areas: "Work areas",
    sources: "Sources",
    page: "Page",
    of: "of",
  ),
)

// tracking above 0.12em splits words into letters for PDF search, copy and screen readers
#let label(text, fill: muted) = std.text(font: sans, size: small, weight: "bold", tracking: 0.1em, fill: fill, upper(text))

// "02 TITLE subtitle" with a rule below, the same for every numbered section
#let section-header(number, title, subtitle) = block(
  width: 100%,
  above: 1.6em,
  below: 1.1em,
  inset: (bottom: 0.45em),
  stroke: (bottom: 0.8pt + accent),
)[
  #set text(font: sans, size: 11pt, weight: "bold")
  #text(fill: muted)[#if number < 10 [0]#number]
  #h(0.4em)
  #text(fill: accent, tracking: 0.06em)[#upper(title)]
  #h(0.4em)
  #text(font: serif, weight: "regular", style: "italic", fill: muted)[#subtitle]
]
