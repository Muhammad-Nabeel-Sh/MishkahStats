// Interface language for the app chrome (navigation, page names, status messages).
// Analysis output stays in English: statistical tables, footnotes and the methods
// text are written for publication, and their wording is validated in English only.
import { derived, writable } from "svelte/store";

export const LOCALES = [
  { code: "en", name: "English" },
  { code: "es", name: "Español" },
  { code: "fr", name: "Français" },
  { code: "de", name: "Deutsch" },
  { code: "pt", name: "Português" },
] as const;

export type Locale = (typeof LOCALES)[number]["code"];

const en = {
  "nav.workflow": "Workflow",
  "nav.calculators": "Calculators",
  "nav.design": "Design",
  "nav.reference": "Reference",
  "nav.reporting": "Reporting",
  "nav.automation": "Automation",
  "page.data": "Data",
  "page.tables": "Data Tables",
  "page.analyze": "Analyze",
  "page.output": "Output",
  "page.calculator": "Power & Sample Size",
  "page.distributions": "Distributions",
  "page.meta_analysis": "Meta-Analysis",
  "page.trial_design": "Trial Design",
  "page.doe": "Design of Experiments",
  "page.finder": "Test finder",
  "page.test_catalog": "Test Catalog",
  "page.glossary": "Glossary",
  "page.study_designs": "Study designs",
  "page.modules": "Modules",
  "page.graph_builder": "Graph Builder",
  "page.graph_explorer": "Graph Explorer",
  "page.reporting": "Publication Tables",
  "page.tabulation": "Tabulation",
  "page.script": "Script editor",
  "page.pipelines": "Pipelines",
  "page.run_history": "Run history",
  "page.scheduler": "Scheduler",
  "app.skip": "Skip to main content",
  "app.primary": "Primary",
  "app.home": "Statistics Desktop — go to Data",
  "app.language": "Interface language",
  "app.outputNote": "Results stay in English.",
  "engine.online": "Engine online",
  "engine.offline": "Engine offline",
  "engine.checking": "Checking engine…",
  "engine.unreachable": "The local analysis engine is unreachable. Pages may show failed requests until it comes back.",
  "engine.retry": "Retry connection",
};

export type MessageKey = keyof typeof en;

const es: Record<MessageKey, string> = {
  "nav.workflow": "Flujo de trabajo",
  "nav.calculators": "Calculadoras",
  "nav.design": "Diseño",
  "nav.reference": "Referencia",
  "nav.reporting": "Informes",
  "nav.automation": "Automatización",
  "page.data": "Datos",
  "page.tables": "Tablas de datos",
  "page.analyze": "Analizar",
  "page.output": "Resultados",
  "page.calculator": "Potencia y tamaño muestral",
  "page.distributions": "Distribuciones",
  "page.meta_analysis": "Metaanálisis",
  "page.trial_design": "Diseño de ensayos",
  "page.doe": "Diseño de experimentos",
  "page.finder": "Buscador de pruebas",
  "page.test_catalog": "Catálogo de pruebas",
  "page.glossary": "Glosario",
  "page.study_designs": "Diseños de estudio",
  "page.modules": "Módulos",
  "page.graph_builder": "Constructor de gráficos",
  "page.graph_explorer": "Explorador de gráficos",
  "page.reporting": "Tablas para publicación",
  "page.tabulation": "Tabulación",
  "page.script": "Editor de scripts",
  "page.pipelines": "Flujos de procesamiento",
  "page.run_history": "Historial de ejecuciones",
  "page.scheduler": "Programador",
  "app.skip": "Saltar al contenido principal",
  "app.primary": "Principal",
  "app.home": "Statistics Desktop — ir a Datos",
  "app.language": "Idioma de la interfaz",
  "app.outputNote": "Los resultados se muestran en inglés.",
  "engine.online": "Motor conectado",
  "engine.offline": "Motor desconectado",
  "engine.checking": "Comprobando el motor…",
  "engine.unreachable": "No se puede contactar con el motor de análisis local. Las páginas pueden mostrar errores hasta que vuelva.",
  "engine.retry": "Reintentar conexión",
};

const fr: Record<MessageKey, string> = {
  "nav.workflow": "Flux de travail",
  "nav.calculators": "Calculateurs",
  "nav.design": "Conception",
  "nav.reference": "Référence",
  "nav.reporting": "Rapports",
  "nav.automation": "Automatisation",
  "page.data": "Données",
  "page.tables": "Tableaux de données",
  "page.analyze": "Analyser",
  "page.output": "Résultats",
  "page.calculator": "Puissance et effectif",
  "page.distributions": "Lois de probabilité",
  "page.meta_analysis": "Méta-analyse",
  "page.trial_design": "Conception d'essais",
  "page.doe": "Plans d'expériences",
  "page.finder": "Choisir un test",
  "page.test_catalog": "Catalogue des tests",
  "page.glossary": "Glossaire",
  "page.study_designs": "Types d'études",
  "page.modules": "Modules",
  "page.graph_builder": "Création de graphiques",
  "page.graph_explorer": "Explorateur de graphiques",
  "page.reporting": "Tableaux pour publication",
  "page.tabulation": "Tabulation",
  "page.script": "Éditeur de scripts",
  "page.pipelines": "Chaînes de traitement",
  "page.run_history": "Historique des exécutions",
  "page.scheduler": "Planificateur",
  "app.skip": "Aller au contenu principal",
  "app.primary": "Principale",
  "app.home": "Statistics Desktop — aller aux Données",
  "app.language": "Langue de l'interface",
  "app.outputNote": "Les résultats restent en anglais.",
  "engine.online": "Moteur connecté",
  "engine.offline": "Moteur hors ligne",
  "engine.checking": "Vérification du moteur…",
  "engine.unreachable": "Le moteur d'analyse local est injoignable. Les pages peuvent afficher des erreurs jusqu'à son retour.",
  "engine.retry": "Réessayer la connexion",
};

const de: Record<MessageKey, string> = {
  "nav.workflow": "Arbeitsablauf",
  "nav.calculators": "Rechner",
  "nav.design": "Planung",
  "nav.reference": "Nachschlagen",
  "nav.reporting": "Berichte",
  "nav.automation": "Automatisierung",
  "page.data": "Daten",
  "page.tables": "Datentabellen",
  "page.analyze": "Analysieren",
  "page.output": "Ausgabe",
  "page.calculator": "Power und Fallzahl",
  "page.distributions": "Verteilungen",
  "page.meta_analysis": "Metaanalyse",
  "page.trial_design": "Studienplanung",
  "page.doe": "Versuchsplanung",
  "page.finder": "Testauswahl",
  "page.test_catalog": "Testkatalog",
  "page.glossary": "Glossar",
  "page.study_designs": "Studiendesigns",
  "page.modules": "Module",
  "page.graph_builder": "Diagramm-Editor",
  "page.graph_explorer": "Diagramm-Explorer",
  "page.reporting": "Publikationstabellen",
  "page.tabulation": "Tabellierung",
  "page.script": "Skript-Editor",
  "page.pipelines": "Pipelines",
  "page.run_history": "Verlauf",
  "page.scheduler": "Zeitplaner",
  "app.skip": "Zum Hauptinhalt springen",
  "app.primary": "Hauptnavigation",
  "app.home": "Statistics Desktop — zu den Daten",
  "app.language": "Sprache der Oberfläche",
  "app.outputNote": "Ergebnisse bleiben auf Englisch.",
  "engine.online": "Engine verbunden",
  "engine.offline": "Engine nicht erreichbar",
  "engine.checking": "Engine wird geprüft…",
  "engine.unreachable": "Die lokale Analyse-Engine ist nicht erreichbar. Seiten können Fehler zeigen, bis sie wieder läuft.",
  "engine.retry": "Erneut verbinden",
};

const pt: Record<MessageKey, string> = {
  "nav.workflow": "Fluxo de trabalho",
  "nav.calculators": "Calculadoras",
  "nav.design": "Delineamento",
  "nav.reference": "Referência",
  "nav.reporting": "Relatórios",
  "nav.automation": "Automação",
  "page.data": "Dados",
  "page.tables": "Tabelas de dados",
  "page.analyze": "Analisar",
  "page.output": "Resultados",
  "page.calculator": "Poder e tamanho amostral",
  "page.distributions": "Distribuições",
  "page.meta_analysis": "Metanálise",
  "page.trial_design": "Delineamento de ensaios",
  "page.doe": "Planejamento de experimentos",
  "page.finder": "Localizador de testes",
  "page.test_catalog": "Catálogo de testes",
  "page.glossary": "Glossário",
  "page.study_designs": "Tipos de estudo",
  "page.modules": "Módulos",
  "page.graph_builder": "Construtor de gráficos",
  "page.graph_explorer": "Explorador de gráficos",
  "page.reporting": "Tabelas para publicação",
  "page.tabulation": "Tabulação",
  "page.script": "Editor de scripts",
  "page.pipelines": "Pipelines",
  "page.run_history": "Histórico de execuções",
  "page.scheduler": "Agendador",
  "app.skip": "Ir para o conteúdo principal",
  "app.primary": "Principal",
  "app.home": "Statistics Desktop — ir para Dados",
  "app.language": "Idioma da interface",
  "app.outputNote": "Os resultados permanecem em inglês.",
  "engine.online": "Motor conectado",
  "engine.offline": "Motor desconectado",
  "engine.checking": "Verificando o motor…",
  "engine.unreachable": "O motor de análise local está inacessível. As páginas podem mostrar erros até ele voltar.",
  "engine.retry": "Tentar reconectar",
};

export const MESSAGES: Record<Locale, Record<MessageKey, string>> = { en, es, fr, de, pt };

const STORAGE_KEY = "sd.locale";

function initialLocale(): Locale {
  const codes = LOCALES.map((l) => l.code) as string[];
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved && codes.includes(saved)) return saved as Locale;
  } catch {
    /* storage unavailable */
  }
  const nav = typeof navigator !== "undefined" ? navigator.language?.slice(0, 2) : "";
  return (codes.includes(nav) ? nav : "en") as Locale;
}

export const locale = writable<Locale>(initialLocale());

locale.subscribe((code) => {
  try {
    localStorage.setItem(STORAGE_KEY, code);
  } catch {
    /* storage unavailable */
  }
  if (typeof document !== "undefined") document.documentElement.lang = code;
});

/** Look up a message in a locale, falling back to English. */
export function translate(code: Locale, key: MessageKey): string {
  return MESSAGES[code]?.[key] ?? en[key] ?? key;
}

/** `$t("page.data")` in components. */
export const t = derived(locale, (code) => (key: MessageKey) => translate(code, key));

import { PHRASES } from "./i18n-phrases";

const PHRASE_INDEX: Record<Locale, number> = { en: -1, es: 0, fr: 1, de: 2, pt: 3 };

/** A phrase keyed by its English text, e.g. `$tt("Import")`; English when untranslated. */
export function translatePhrase(code: Locale, english: string): string {
  const i = PHRASE_INDEX[code];
  if (i < 0) return english;
  return PHRASES[english]?.[i] ?? english;
}

export const tt = derived(locale, (code) => (english: string) => translatePhrase(code, english));
