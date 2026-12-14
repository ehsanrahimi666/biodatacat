#' Look up a taxon in the GBIF Backbone Taxonomy
#'
#' Resolves scientific names with the GBIF species API: the matched name, its
#' rank and status, the accepted name of a synonym, the higher classification,
#' the catalogue group of the taxon and, optionally, its synonyms.
#' [bd_search()] uses it with `gbif = TRUE`. An internet connection is needed.
#'
#' The catalogue group follows the rules used to build the catalogue: bees by
#' family (Apidae, Megachilidae, Halictidae, Andrenidae, Colletidae,
#' Melittidae, Stenotritidae), butterflies and moths (Lepidoptera) and beetles
#' (Coleoptera) by order, other insects by class, vertebrate groups by class,
#' crustaceans by class, molluscs and cnidarians by phylum, other animals as
#' other invertebrates, vascular plants (Tracheophyta), bryophytes, algae and
#' protists (Chromista, Protozoa, Chlorophyta, Rhodophyta, Charophyta) and
#' fungi. Bacteria and archaea are given the group "microorganisms".
#'
#' @param name One or more scientific names.
#' @param synonyms Logical. Also return the synonyms of the accepted name.
#' @return A data frame with one row per name: `query`, `matched_name`,
#'   `canonical_name`, `accepted_name`, `rank`, `status`, `match_type`
#'   ("EXACT", "FUZZY", "HIGHERRANK" or "NONE"), `confidence`, `kingdom`,
#'   `phylum`, `class`, `order`, `family`, `genus`, `group` and `synonyms`
#'   (separated by "; ").
#' @references GBIF Secretariat (2023). GBIF Backbone Taxonomy. Checklist dataset
#'   \doi{10.15468/39omei}. Names are resolved against the current backbone of the GBIF API.
#' @examples
#' \dontrun{
#' bd_taxon(c("Bombus terrestris", "Danaus plexippus"))
#' }
#' @export
bd_taxon <- function(name, synonyms = TRUE) {
  if (!is.character(name) || length(name) < 1L || anyNA(name)) {
    stop("`name` must be one or more scientific names.", call. = FALSE)
  }
  rows <- lapply(name, function(nm) taxon_one(trimws(nm), synonyms))
  do.call(rbind, rows)
}

#' Look up one name
#' @noRd
taxon_one <- function(nm, synonyms) {
  get <- function(path) get_json(paste0("https://api.gbif.org/v1/", path), simplify = TRUE)
  m <- get(paste0("species/match?verbose=false&name=", utils::URLencode(nm, reserved = TRUE)))
  val <- function(x, k) if (is.null(x[[k]])) NA_character_ else as.character(x[[k]])
  out <- data.frame(query = nm, matched_name = val(m, "scientificName"), canonical_name = val(m, "canonicalName"),
                    accepted_name = NA_character_, rank = val(m, "rank"), status = val(m, "status"),
                    match_type = val(m, "matchType"), confidence = suppressWarnings(as.integer(val(m, "confidence"))),
                    kingdom = val(m, "kingdom"), phylum = val(m, "phylum"), class = val(m, "class"),
                    order = val(m, "order"), family = val(m, "family"), genus = val(m, "genus"),
                    group = NA_character_, synonyms = NA_character_, stringsAsFactors = FALSE)
  if (is.na(out$match_type) || out$match_type == "NONE") return(out)
  key <- if (!is.null(m$acceptedUsageKey)) m$acceptedUsageKey else m$usageKey
  out$accepted_name <- if (!is.null(m$acceptedUsageKey)) val(get(paste0("species/", key)), "canonicalName") else out$canonical_name
  out$group <- taxon_group(out$kingdom, out$phylum, out$class, out$order, out$family)
  if (synonyms && !is.null(key)) {
    s <- get(paste0("species/", key, "/synonyms?limit=200"))
    syn <- if (length(s$results) && "canonicalName" %in% names(s$results)) unique(stats::na.omit(s$results$canonicalName)) else character(0)
    out$synonyms <- if (length(syn)) paste(syn, collapse = "; ") else NA_character_
  }
  out
}

# Higher taxa of the GBIF Backbone that define the catalogue groups, checked in this order (as in the catalogue
# build: config/catalogue.yaml, backbone_groups).
GROUP_RULES <- list(
  butterflies_moths = list(order = "Lepidoptera"),
  beetles = list(order = "Coleoptera"),
  other_insects = list(class = "Insecta"),
  mammals = list(class = "Mammalia"),
  birds = list(class = "Aves"),
  reptiles = list(class = c("Reptilia", "Squamata", "Testudines", "Crocodylia", "Sphenodontia"),
                  order = c("Squamata", "Testudines", "Crocodylia", "Sphenodontia")),
  amphibians = list(class = "Amphibia"),
  fishes = list(class = c("Actinopterygii", "Actinopteri", "Elasmobranchii", "Holocephali", "Sarcopterygii",
                          "Dipneusti", "Dipnoi", "Coelacanthi", "Actinistia", "Myxini", "Petromyzonti",
                          "Cephalaspidomorphi")),
  arachnids = list(class = "Arachnida"),
  crustaceans = list(class = c("Malacostraca", "Branchiopoda", "Ostracoda", "Maxillopoda", "Hexanauplia",
                               "Copepoda", "Thecostraca", "Cephalocarida", "Remipedia")),
  molluscs = list(phylum = "Mollusca"),
  cnidarians = list(phylum = "Cnidaria"),
  other_invertebrates = list(kingdom = "Animalia"),
  vascular_plants = list(phylum = "Tracheophyta"),
  bryophytes = list(phylum = c("Bryophyta", "Marchantiophyta", "Anthocerotophyta")),
  algae_protists = list(kingdom = c("Chromista", "Protozoa"), phylum = c("Chlorophyta", "Rhodophyta", "Charophyta")),
  fungi_lichens = list(kingdom = "Fungi"))
BEE_FAMILIES <- c("Apidae", "Megachilidae", "Halictidae", "Andrenidae", "Colletidae", "Melittidae", "Stenotritidae")
INVERTEBRATE_CHORDATES <- c("Ascidiacea", "Thaliacea", "Appendicularia", "Leptocardii")

#' Catalogue group of a taxon from its classification
#' @noRd
taxon_group <- function(kingdom, phylum, class, order, family) {
  ranks <- list(kingdom = kingdom, phylum = phylum, class = class, order = order, family = family)
  if (isTRUE(family %in% BEE_FAMILIES)) return("bees")
  if (isTRUE(kingdom %in% c("Bacteria", "Archaea"))) return("microorganisms")
  if (identical(phylum, "Chordata") && is.na(class) && isTRUE(grepl("iformes$", order))) return("fishes")
  for (g in names(GROUP_RULES)) {
    if (g == "other_invertebrates" && identical(phylum, "Chordata") && !isTRUE(class %in% INVERTEBRATE_CHORDATES)) next
    rule <- GROUP_RULES[[g]]
    for (rank in names(rule)) if (isTRUE(ranks[[rank]] %in% rule[[rank]])) return(g)
  }
  NA_character_
}

# Session cache (search index of the last catalogue searched)
.bd_cache <- new.env(parent = emptyenv())
