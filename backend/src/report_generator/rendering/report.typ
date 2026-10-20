// Fixed report layout; all content comes as JSON through sys.inputs.report and is set as plain text.
// Paths starting with "/" resolve from the report_generator package, where each phase keeps its own block.
#import "/rendering/style.typ": *
#import "/sections/phase_01_overview/overview.typ": overview

#let data = json(bytes(sys.inputs.report))
#let text-labels = labels.at(data.language)

#set document(title: data.overview.title)
#set text(font: serif, size: 9.5pt, fill: ink, lang: data.language)
#set par(justify: true, leading: 0.6em, spacing: 0.9em)
#set page(
  paper: "a4",
  margin: (x: 1.6cm, top: 1.5cm, bottom: 1.8cm),
  footer: context {
    set text(font: sans, size: small, weight: "regular", fill: muted.transparentize(40%))
    line(length: 100%, stroke: 0.4pt + rule)
    grid(
      columns: (1fr, auto),
      data.footer, [#text-labels.page #counter(page).display() #text-labels.of #counter(page).final().first()],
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

#overview(data.overview, text-labels)

#if data.sections.len() > 0 { pagebreak() }
#for (index, section) in data.sections.enumerate() {
  section-header(index + 1, section.title, section.subtitle)
  for paragraph in section.paragraphs [#rich(paragraph) #parbreak()]
}
