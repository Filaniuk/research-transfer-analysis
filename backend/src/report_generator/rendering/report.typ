// Fixed report layout; all content comes as JSON through sys.inputs.report and is set as plain text.
#let data = json(bytes(sys.inputs.report))

#let ink = rgb("#1f2a33")
#let accent = rgb("#163d33")
#let muted = rgb("#6b7785")
#let rule = luma(215)
#let sans = "Carlito"
#let serif = "Liberation Serif"

#set document(title: data.title)
#set text(font: serif, size: 9.5pt, fill: ink, lang: "de")
#set par(justify: true, leading: 0.6em, spacing: 0.9em)
#set page(
  paper: "a4",
  margin: (x: 1.6cm, top: 1.5cm, bottom: 1.8cm),
  footer: context if here().page() > 1 {
    set text(font: sans, size: 7.5pt, fill: muted)
    line(length: 100%, stroke: 0.4pt + rule)
    grid(
      columns: (1fr, auto),
      data.footer, [Seite #counter(page).display() von #counter(page).final().first()],
    )
  },
)

#let section-header(number, title, subtitle) = block(
  width: 100%,
  above: 1.6em,
  below: 0.9em,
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

#for (index, section) in data.sections.enumerate() {
  section-header(index + 1, section.title, section.subtitle)
  for paragraph in section.paragraphs [#paragraph #parbreak()]
}
