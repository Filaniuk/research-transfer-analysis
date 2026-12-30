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
    researchers: "Wissenschaftliche Mitarbeitende",
    institutions: "Beteiligte Institutionen",
    coordinator: "Koordination",
    funder: "Förderer",
    partners: "Weitere Institutionen",
    people: "Beteiligte",
    institution-count: "Institutionen",
    unit-count: "Einrichtungen",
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
    output-kinds: (
      publications: "Publikationen",
      datasets: "Datensätze",
      software: "Software",
      prototypes: "Prototypen",
      awards: "Auszeichnungen",
      patents: "Patente",
    ),
    no-link: "kein Link gefunden",
    no-outputs: "Keine veröffentlichten Ergebnisse gefunden.",
    website: "Projektseite",
    beneficiaries: "Wer profitiert",
    stakeholder-kinds: (government: "Staat", organizations: "Organisationen", people: "Menschen"),
    relevant-articles: "Relevante Arbeiten",
    relevant-articles-subtitle: "Worauf das Projekt aufbauen kann",
    relevance: "Relevanz",
    article: "Arbeit",
    use: "Nutzen für das Projekt",
    source: "Link zum Artikel",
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
    found-in: "Quelle",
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
    business-evidence: "Belege zur Bewertung",
    business-evidence-note: "Warum jede Bewertung so ausfällt, jeder Punkt mit seiner Quelle.",
    business-evidence-basis: "Begründung des Modells",
    business-evidence-back: "zur Bewertung",
    no-evidence: "keine Belege gefunden",
    competition: "Wettbewerb",
    competition-subtitle: "Wer Ähnliches anbietet, belegt durch Quellen",
    competitors: "Wer bietet Ähnliches an",
    regions: (europe: "Europa", us: "USA", other: "Weitere Länder"),
    headquarters: "Sitz",
    founded: "Seit",
    customers: "Kunden",
    features: "Funktionen im Vergleich",
    feature-groups: (asset: "Kern des Projekts", market: "Weitere Leistungen am Markt"),
    capability: "Leistung",
    this-project: "Dieses Projekt",
    named: "durch eine Quelle belegt",    unclear: "keine Angabe gefunden",
    evidence: "Belege zur Tabelle",
    evidence-note: "Jeder Haken der Tabelle mit dem wörtlichen Zitat und seiner Quelle.",
    evidence-basis: "Websuche und Projektdokumente",
    evidence-back: "zur Tabelle",
    documents-read: "Projektdokumente gelesen",
    pages-read: "Produktseiten der Website gelesen",
    market-path: "Weg in den Markt",
    market-path-subtitle: "Welche Schritte nötig sind und wer dabei hilft",
    present-partners: "Bereits beteiligt",
    roadmap: "Von der Forschung zum Markt",
    top-bodies: "Öffentliche Förderer und Programme",
    top-bodies-note: "Staatliche, europäische und gemeinnützige Stellen. Die Symbole zeigen die Schritte oben, bei denen sie helfen.",
    top-investors: "Private Geldgeber",
    top-investors-note: "Wagniskapital und Beteiligungsgesellschaften, die in solche Technik investieren.",
    top-companies: "Unternehmen, die das Produkt potenziell nutzen würden",
    col-body: "Organisation",
    col-investor: "Geldgeber",
    col-company: "Unternehmen",
    col-offer: "Angebot",
    col-does: "Was das Unternehmen tut",
    col-steps: "Schritte",
    entry-kinds: (organisation: "Organisation", programme: "Programm", investor: "Geldgeber", company: "Unternehmen"),
    contact: "Bereits im Kontakt",
    path-steps: (
      (title: "Rechte und Reife klären", goal: "Wem gehören die Ergebnisse? Was soll geschützt werden?"),
      (title: "Technik prüfen und vorführen", goal: "Einen Prototyp bauen, der außerhalb des Labors funktioniert."),
      (title: "Kunden verstehen und Pilotprojekt durchführen", goal: "Mit möglichen Kunden sprechen, dann die Lösung bei einem von ihnen im Testbetrieb erproben."),
      (title: "Weg zum Unternehmen wählen", goal: "Lizenz an eine bestehende Firma oder eigene Ausgründung."),
      (title: "Geld einsammeln", goal: "Zuschüsse, private Geldgeber und Fonds gewinnen."),
      (title: "Verkauf und Wachstum", goal: "Verkauf aufbauen, Normen und Zertifikate erfüllen."),
    ),
    page: "Seite",
    of: "von",
  ),
  en: (
    kicker: "Research report",
    leads: "Project leads",
    researchers: "Researchers",
    institutions: "Participating institutions",
    coordinator: "Coordinator",
    funder: "Funder",
    partners: "Further institutions",
    people: "People",
    institution-count: "Institutions",
    unit-count: "Units",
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
    output-kinds: (
      publications: "Publications",
      datasets: "Datasets",
      software: "Software",
      prototypes: "Prototypes",
      awards: "Awards",
      patents: "Patents",
    ),
    no-link: "no link found",
    no-outputs: "No published results found.",
    website: "Project page",
    beneficiaries: "Who benefits",
    stakeholder-kinds: (government: "Government", organizations: "Organisations", people: "People"),
    relevant-articles: "Relevant articles",
    relevant-articles-subtitle: "What the project can build on",
    relevance: "Relevance",
    article: "Article",
    use: "Use for the project",
    source: "Link to the article",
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
    found-in: "Source",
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
    business-evidence: "Evidence for the assessment",
    business-evidence-note: "Why each score is as it is, every point with its source.",
    business-evidence-basis: "model reasoning",
    business-evidence-back: "to the assessment",
    no-evidence: "no evidence found",
    competition: "Competition",
    competition-subtitle: "Who offers something similar, backed by sources",
    competitors: "Who offers something similar",
    regions: (europe: "Europe", us: "USA", other: "Other countries"),
    headquarters: "Head office",
    founded: "Since",
    customers: "Customers",
    features: "Features compared",
    feature-groups: (asset: "Core of the project", market: "Further services on the market"),
    capability: "Capability",
    this-project: "This project",
    named: "backed by a source",    unclear: "nothing found",
    evidence: "Evidence for the table",
    evidence-note: "Every tick of the table with its verbatim quote and source.",
    evidence-basis: "web search and project documents",
    evidence-back: "to the table",
    documents-read: "project documents read",
    pages-read: "product pages of the website read",
    market-path: "Path to market",
    market-path-subtitle: "Which steps are needed and who helps with them",
    present-partners: "Already involved",
    roadmap: "From research to market",
    top-bodies: "Public funders and programmes",
    top-bodies-note: "State, European and non-profit bodies. The icons show the steps above that they help with.",
    top-investors: "Private investors",
    top-investors-note: "Venture capital and investment firms that invest in this kind of technology.",
    top-companies: "Companies that would use the product",
    col-body: "Organisation",
    col-investor: "Investor",
    col-company: "Company",
    col-offer: "Offer",
    col-does: "What the company does",
    col-steps: "Steps",
    entry-kinds: (organisation: "Organisation", programme: "Programme", investor: "Investor", company: "Company"),
    contact: "Already in contact",
    path-steps: (
      (title: "Clarify rights and readiness", goal: "Who owns the results? What should be protected?"),
      (title: "Test and demonstrate the technology", goal: "Build a prototype that works outside the lab."),
      (title: "Understand customers and run a pilot project", goal: "Talk to possible customers, then try the solution in real operation at one of them."),
      (title: "Choose the way to a company", goal: "License to an existing company or found a spin-out."),
      (title: "Raise money", goal: "Win grants, private investors and funds."),
      (title: "Sales and growth", goal: "Build up sales, meet standards and certificates."),
    ),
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
#let whole-word(term) = {
  let escaped = term.replace(regex("[^\\p{L}\\p{N}\\s]"), it => "\\" + it.text)
  let edge(place) = if term.contains(regex(place)) { "\\b" } else { "" }
  regex(edge("^\\w") + escaped + edge("\\w$") + "(?:-[\\p{L}\\p{N}]+)*")
}

#let explain(glossary, body) = glossary.fold(body, (body, entry) => {
  show whole-word(entry.term): it => it + context {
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

// Title of an evidence appendix, centred: what it rests on in brackets, one button back to what it explains
#let evidence-heading(title, basis, note, target, back) = block(
  width: 100%,
  above: 1.6em,
  sticky: true,
  below: 0.8em,
  inset: (bottom: 0.45em),
  stroke: (bottom: 0.8pt + accent),
  align(center, {
    label(title, fill: accent)
    h(0.4em)
    text(font: sans, size: small, fill: muted)[(#basis)]
    h(0.8em)
    link(target, box(
      stroke: 0.6pt + accent,
      radius: 3pt,
      inset: (x: 0.5em, y: 0.25em),
      text(font: sans, size: small, weight: "bold", fill: accent)[#back ↑],
    ))
    linebreak()
    text(font: sans, size: small, fill: muted, note)
  }),
)

// "2.1 TITLE", numbered by the template, never by the model
#let subsection-title(section, title) = block(above: 1.8em, below: 0.9em, sticky: true, {
  subsection.step()
  context label([#section.#subsection.get().first() #title], fill: accent)
})
