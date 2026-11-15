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
    staff-page: "Profil auf",
    introduction: "Projekteinführung",
    introduction-subtitle: "Worum es im Projekt geht",
    logic: "Projektlogik",
    problem: "Problem",
    approach: "Ansatz",
    goal: "Ziel",
    status: "Aktueller Stand",
    steps: "So geht das Projekt vor",
    technologies: "Technologien",
    outputs: "Was dabei herauskommt",
    planned: "geplant",
    website: "Projektseite",
    beneficiaries: "Wer profitiert",
    relevant-articles: "Relevante Arbeiten",
    relevant-articles-subtitle: "Worauf das Projekt aufbauen kann",
    relevance: "Relevanz",
    article: "Arbeit",
    use: "Nutzen für das Projekt",
    source: "Quelle",
    relevance-levels: (very_high: "sehr hoch", high: "hoch", medium: "mittel"),
    problems: "Probleme und Lösungen",
    problems-subtitle: "Was das Projekt bremst und was hilft",
    current-problems: "Probleme im Projekt",
    risks: "Mögliche Schwierigkeiten",
    problem-status: (open: "offen", partial: "teilweise gelöst", solved: "gelöst"),
    risk: "mögliche Schwierigkeit",
    done: "Ansatz",
    suggestion: "Lösung",
    prevention: "Vorbeugen",
    affects: "Betrifft",
    whole-project: "das ganze Projekt",
    business-models: "Transfer-Geschäftsmodell",
    business-models-subtitle: "Was die Forschung bietet und wie daraus Geld wird",
    core-asset: "Kernasset",
    asset-access: (open: "Open Source", protected: "geschützt"),
    product: "Produkt",
    solution: "Problemlösung",
    money: "Wie wird damit Geld verdient?",
    option: "Option",
    money-flow: "Wer zahlt → Geldfluss",
    criteria: (
      relevance: "Relevanz",
      scalability: "Skalierbarkeit",
      fit: "Passung",
      feasibility: "Umsetzbarkeit",
      entry: "Einstieg",
    ),
    assessment: "Bewertung",
    example-offer: "Beispielangebot",
    unsourced: "Einschätzung",
    competition: "Wettbewerb",
    competition-subtitle: "Wer Ähnliches anbietet, belegt durch Quellen",
    competitors: "Wer bietet Ähnliches an",
    regions: (europe: "Europa", us: "USA", other: "Weitere Länder"),
    headquarters: "Sitz",
    founded: "Seit",
    customers: "Kunden",
    features: "Funktionen im Vergleich",
    feature-groups: (asset: "Kern des Projekts", market: "Weitere Leistungen am Markt"),
    provider: "Anbieter",
    this-project: "Dieses Projekt",
    named: "angeboten, durch eine Quelle belegt",
    unclear: "keine Angabe gefunden",
    evidence: "Belege zur Tabelle",
    evidence-note: "Jeder Haken der Tabelle mit dem wörtlichen Zitat und seiner Quelle.",
    documents-read: "Projektdokumente gelesen",
    pages-read: "Produktseiten der Website gelesen",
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
    staff-page: "Profile on",
    introduction: "Project introduction",
    introduction-subtitle: "What the project is about",
    logic: "Project logic",
    problem: "Problem",
    approach: "Approach",
    goal: "Goal",
    status: "Current state",
    steps: "How the project works",
    technologies: "Technologies",
    outputs: "What comes out of it",
    planned: "planned",
    website: "Project page",
    beneficiaries: "Who benefits",
    relevant-articles: "Relevant articles",
    relevant-articles-subtitle: "What the project can build on",
    relevance: "Relevance",
    article: "Article",
    use: "Use for the project",
    source: "Source",
    relevance-levels: (very_high: "very high", high: "high", medium: "medium"),
    problems: "Problems and solutions",
    problems-subtitle: "What slows the project down and what helps",
    current-problems: "Problems in the project",
    risks: "Possible difficulties",
    problem-status: (open: "open", partial: "partly solved", solved: "solved"),
    risk: "possible difficulty",
    done: "Approach",
    suggestion: "Solution",
    prevention: "Prevent",
    affects: "Affects",
    whole-project: "the whole project",
    business-models: "Transfer business model",
    business-models-subtitle: "What the research offers and how it earns money",
    core-asset: "Core asset",
    asset-access: (open: "Open source", protected: "protected"),
    product: "Product",
    solution: "Problem solved",
    money: "How is money made with it?",
    option: "Option",
    money-flow: "Who pays → money flow",
    criteria: (
      relevance: "Relevance",
      scalability: "Scalability",
      fit: "Fit",
      feasibility: "Feasibility",
      entry: "Entry",
    ),
    assessment: "Assessment",
    example-offer: "Example offer",
    unsourced: "assessment",
    competition: "Competition",
    competition-subtitle: "Who offers something similar, backed by sources",
    competitors: "Who offers something similar",
    regions: (europe: "Europe", us: "USA", other: "Other countries"),
    headquarters: "Head office",
    founded: "Since",
    customers: "Customers",
    features: "Features compared",
    feature-groups: (asset: "Core of the project", market: "Further services on the market"),
    provider: "Provider",
    this-project: "This project",
    named: "offered, backed by a source",
    unclear: "nothing found",
    evidence: "Evidence for the table",
    evidence-note: "Every tick of the table with its verbatim quote and source.",
    documents-read: "project documents read",
    pages-read: "product pages of the website read",
    page: "Page",
    of: "of",
  ),
)

// tracking above 0.12em splits words into letters for PDF search, copy and screen readers
#let label(text, fill: muted) = std.text(font: sans, size: small, weight: "bold", tracking: 0.1em, fill: fill, upper(text))

// Cut with … so it never wraps
#let fit(shown, max) = if shown.clusters().len() > max {
  shown.clusters().slice(0, max - 1).join().trim(regex("[-/._]+"), at: end) + "…"
} else { shown }

// A web address as people read it: no scheme, no www, no trailing slash
#let bare(url) = url.replace(regex("^https?://(www\.)?"), "").trim("/", at: end)

#let explained = state("explained", ())

// Puts a footnote with the plain explanation on the first use of each technical term
#let explain(glossary, body) = glossary.fold(body, (body, entry) => {
  show entry.term: it => it + context {
    if entry.term not in explained.get() {
      explained.update(terms => terms + (entry.term,))
      footnote(entry.explanation)
    }
  }
  body
})

#let subsection = counter("subsection")

// "02 TITLE subtitle" with a rule below; restarts subsection and footnote numbers
#let section-header(number, title, subtitle) = {
  subsection.update(0)
  counter(footnote).update(0)
  block(width: 100%, above: 1.6em, below: 1.1em, inset: (bottom: 0.45em), stroke: (bottom: 0.8pt + accent))[
    #set text(font: sans, size: 11pt, weight: "bold")
    #text(fill: muted)[#if number < 10 [0]#number]
    #h(0.4em)
    #text(fill: accent, tracking: 0.06em)[#upper(title)]
    #h(0.4em)
    #text(font: serif, weight: "regular", style: "italic", fill: muted)[#subtitle]
  ]
}

// "2.1 TITLE", numbered by the template, never by the model
#let subsection-title(section, title) = block(above: 1.8em, below: 0.9em, {
  subsection.step()
  context label([#section.#subsection.get().first() #title], fill: accent)
})
