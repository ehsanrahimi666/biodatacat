#' Export citations for catalogue entries
#'
#' Writes one RIS (for EndNote, Zotero and Mendeley) or BibTeX record per entry.
#' Creators are taken from the `creators` column, as "Surname, Given" or
#' "Given Surname", separated by semicolons; a trailing "et al." becomes "and
#' others" in BibTeX. RIS and BibTeX records give personal names as "Surname,
#' Given": "Given Surname" and "Surname Initials" (such as "Bellis GA") are
#' inverted, and a name that already contains a comma is kept as it is. Titles
#' (Dr, Prof., Professor, Mr, Mrs, Ms, Miss) are removed. Lower-case name
#' particles (such as "van der" or "de"), capitalised pairs (such as "Van Der"
#' or "De La") and Ter, Ten, Von, Dos or Della are kept with the surname, as is
#' the word before a final Junior, Filho, Neto or Sobrinho; a final Jr, Sr, II,
#' III or IV follows the given names. Names of organisations, research sites and
#' roles (with words such as museum, university, survey, LTER, reserve or
#' Principal Investigator, or ending in an acronym in parentheses) are kept
#' whole: in RIS they end with a comma, which EndNote reads as a corporate
#' author, and in BibTeX they are enclosed in braces.
#'
#' Names are converted by rules on their words, so check the creators of the
#' records you cite. An organisation that names none of these words can be
#' inverted; a personal name of more than four words (particles aside) is kept
#' whole; a single capitalised particle such as De, Da, Le or Van is not
#' attached to the surname; a surname written first in capitals (such as "ZHU
#' Mengyao") is read as a given name; and a name that contains a comma,
#' including an organisation name, is kept as it is without the corporate-author
#' marking. LaTeX special characters in BibTeX titles and names are escaped.
#'
#' @param x A data frame of catalogue entries.
#' @param format "ris" or "bibtex".
#' @param file Optional file path. If given, the records are written there and
#'   the path is returned invisibly; otherwise the records are returned as a
#'   character vector.
#' @return A character vector of citation lines, or the file path (invisibly).
#' @examples
#' x <- head(bd_search("bees"), 3)
#' cat(bd_cite(x, "ris"), sep = "\n")
#' @export
bd_cite <- function(x, format = c("ris", "bibtex"), file = NULL) {
  format <- match.arg(format)
  if (!is.data.frame(x)) stop("`x` must be a data frame of catalogue entries.", call. = FALSE)
  v <- lapply(stats::setNames(nm = c("creators", "title", "year", "repository", "doi", "link", "entry_id")),
              function(name) if (name %in% names(x)) chr(x[[name]]) else rep("", nrow(x)))
  creators <- v$creators
  etal <- grepl("\\s*et al\\.?$", creators)
  authors <- strsplit(sub("\\s*et al\\.?$", "", creators), ";\\s*")
  recs <- vapply(seq_len(nrow(x)), function(i) {
    au <- trimws(authors[[i]])
    au <- au[grepl("[[:alpha:]]", au)]
    au <- strip_titles(au)
    org <- is_organisation(au)
    if (format == "ris") {
      lines <- c("TY  - DATA",
                 paste0("TI  - ", v$title[i]),
                 if (length(au)) paste0("AU  - ", ifelse(org, paste0(au, ","), surname_first(au))),
                 if (nzchar(v$year[i])) paste0("PY  - ", v$year[i]),
                 if (nzchar(v$repository[i])) paste0("PB  - ", v$repository[i]),
                 if (nzchar(v$doi[i])) paste0("DO  - ", v$doi[i]),
                 paste0("UR  - ", v$link[i]),
                 "ER  - ", "")
    } else {
      names <- ifelse(org, paste0("{", bib_escape(au), "}"), bib_escape(surname_first(au)))
      if (etal[i]) names <- c(names, "others")
      lines <- c(paste0("@misc{", v$entry_id[i], ","),
                 paste0("  title = {", bib_escape(v$title[i]), "},"),
                 if (length(names)) paste0("  author = {", paste(names, collapse = " and "), "},"),
                 if (nzchar(v$year[i])) paste0("  year = {", v$year[i], "},"),
                 if (nzchar(v$repository[i])) paste0("  publisher = {", bib_escape(v$repository[i]), "},"),
                 if (nzchar(v$doi[i])) paste0("  doi = {", gsub("[{}]", "", v$doi[i]), "},"),
                 paste0("  url = {", gsub("[{}]", "", v$link[i]), "}"),
                 "}", "")
    }
    paste(lines, collapse = "\n")
  }, character(1))
  out <- as.character(unlist(strsplit(recs, "\n", fixed = TRUE)))
  if (is.null(file)) return(out)
  # Write UTF-8 bytes whatever the locale, so that accented names reach the reference manager intact.
  con <- file(file, open = "wb")
  on.exit(close(con), add = TRUE)
  writeLines(enc2utf8(out), con, useBytes = TRUE)
  invisible(file)
}

# Titles before a name ("Dr Jane Smith", "Dr.Jane Smith", "Smith, Prof. Jane") are removed; "Professor of Biology"
# is kept.
strip_titles <- function(name) {
  titles <- "(?:Professor|Prof\\.?|Dr\\.?|Mr\\.?|Mrs\\.?|Ms\\.?|Miss)"
  name <- sub("^(?:Dr|Prof|Mr|Mrs|Ms)\\.(?=[[:upper:]][[:lower:]])", "", name, perl = TRUE)
  name <- sub(paste0("^(?:", titles, "\\s+)+(?![Oo]f\\b)(?=\\S)"), "", name, perl = TRUE)
  sub(paste0(",\\s*(?:", titles, "\\s+)+(?=\\S)"), ", ", name, perl = TRUE)
}

# Name particles that belong to the surname (lower-case, or capitalised in pairs such as "Van Der", or Ter and Ten).
PARTICLES <- paste0("(?:(?:van|von|der|den|de|da|do|dos|das|del|della|di|du|ter|ten|la|le)\\s+)+",
                    "|(?:Van|Von|De|VAN|VON|DE)\\s+(?:(?:Der|Den|De|La|Las|Los|DER|DEN|DE|LA|LAS|LOS)\\s+)+",
                    "|(?:Ter|Ten|Von|Dos|Della|TER|TEN|VON|DOS|DELLA)\\s+")

# Names of organisations, research sites and roles rather than persons: names that contain an organisation word, or
# that have more than four words other than name particles.
is_organisation <- function(name) {
  words <- paste0("(*UCP)institut|universi|museum|team|survey|society|cent(er|re)|agency|department|foundation|",
                  "consortium|network|project|programme|program\\b|service|laborator|group|association|council|ministry|",
                  "commission|office|bureau|organi[sz]ation|committee|partnership|initiative|authority|company|",
                  "corporation|trust|board(?!man)|herbarium|garden|library|archive|observatory|station|facility|gbif|",
                  "\\bobis\\b|\\blter\\b|\\buniwersytet\\b|\\bgovernment\\b|\\bgouvernement\\b|\\bdivision\\b|",
                  "\\bdatabase\\b|\\bencyclopedia\\b|\\bjournals?\\b|\\bnews\\b|\\bexpedition\\b|\\bnation\\b|\\bcanada\\b|",
                  "\\bdaac\\b|\\bgis\\b|\\bmonitoring\\b|\\becosystems?\\b|\\bnational parks?\\b|\\breserv(e|ation)\\b|",
                  "\\bwatershed\\b|\\bexperimental (forest|range)\\b|\\beverglades\\b|\\bsteppe\\b|\\bprairie\\b|",
                  "\\btemperate lakes\\b|\\bhubbard brook\\b|\\bjornada\\b|\\bcoral reef\\b|\\bdry valleys\\b|",
                  "\\bfunda(\u00e7\u00e3o|cao|ci\u00f3n|cion)\\b|\\bfondation\\b|\\bstiftung\\b|\\bcomit[\u00e9e]\\b|\\bcentro\\b|",
                  "\\bnaciona(l|is)\\b|\\bnationale?\\b|(?-i:\\(\\s*[[:upper:]]{2,}\\s*\\)\\s*$)|\\bminist(\u00e9|e|\u00e8)ri(o|um|e)\\b|\\bflora uruguaya\\b|\\b(principal |lead |senior |co-?)?investigators?\\b|\\bbiologists?\\b|",
                  "\\bscientists?\\b|\\bdirectors?\\b|\\bstudents?\\b|\\bstaff\\b|\\btechnicians?\\b|\\bmanagers?\\b|",
                  "\\bprofessional\\b|\\bcurators?\\b|\\bcoordinators?\\b|\\bresearchers?\\b|",
                  "\\b(research|associate|assistant|adjunct|affiliate|emeritus) professors?\\b|\\bprofessors? of\\b")
  core <- trimws(gsub(PARTICLES, " ", paste0(" ", name, " "), perl = TRUE))
  !grepl(",", name) & (grepl(words, name, ignore.case = TRUE, perl = TRUE) | lengths(strsplit(core, "\\s+")) > 4)
}

# "Given Surname" and "Surname Initials" (such as "Bellis GA" or "Smith J. R.") as "Surname, Given"; names of one
# word, or already in "Surname, Given" form, are returned unchanged. A final Jr, Sr, II, III or IV of a name with
# three or more words is kept after the given names; a common short East Asian family name in capitals (such as
# "Ruixian LIU"), a surname of several words in capitals (such as "Maria DE LA CRUZ") and a surname with name
# particles (such as "Wim van der Putten") are read as surnames.
surname_first <- function(name) {
  suffix_rx <- ",?\\s+(Jr\\.?|Sr\\.?|II|III|IV)$"
  words <- lengths(strsplit(trimws(sub(",", " ", name)), "\\s+"))
  has_suffix <- grepl(suffix_rx, name, perl = TRUE) & (words >= 3 | grepl("Jr|Sr", name))
  suffix <- ifelse(has_suffix, sub(paste0("^.*?", suffix_rx), "\\1", name, perl = TRUE), "")
  core <- ifelse(has_suffix, trimws(sub(suffix_rx, "", name, perl = TRUE)), name)
  family_caps <- paste0("\\s(LI|LIU|WU|MA|XU|HU|YU|HE|ZHU|LU|YE|DU|GU|SU|FU|XIE|LIN|SUN|GAO|GUO|LUO|HAN|TAN|CAO|",
                        "DAI|CAI|FAN|PAN|JIN|LEE|KIM|CHO|YAO|WEI|NG|OH|AN|BAE|SEO|YOO|LIM|ONO|ITO|ODA|YIN|QIN|QI|MAO|SHI|",
                        "JIA|XIA|XUE|LEI|YAN|REN|HOU|WAN|TAO|LAI|KOH|TEO|NIE|BAI|MIN|GE|KO|LE|VU|JO|RYU|BUI|NAM|ZOU|DO|",
                        "HO|TO|YI|OU|XI|JI|MU|PU|SHU|CUI|QIU|LIAO|ZHONG)$")
  initials <- "^(.*?\\S)\\s+((?:[[:upper:]]\\.?[ -]?){1,3})$"
  # a surname of several words written in capitals after given names, such as "Maria DE LA CRUZ"
  caps_tail <- "^(.*?[[:lower:]].*?)\\s+([[:upper:]]{2,}(?:\\s+[[:upper:]]{2,})+)$"
  # name particles before the last word belong to the surname, such as "Wim van der Putten" or "Cajo J. F. Ter Braak",
  # and so does the word before a final Junior, Filho, Neto or Sobrinho ("Antonio Silva Neto")
  particle_tail <- paste0("^(.*?\\S)\\s+((?:", PARTICLES, ")\\S+|(?:(?:", PARTICLES, ")?\\S+\\s+",
                          "(?:J\u00fanior|Junior|Filho|Neto|Sobrinho)))$")
  is_caps_tail <- grepl(caps_tail, core, perl = TRUE)
  is_initials <- !is_caps_tail & grepl(initials, core, perl = TRUE) & !grepl(family_caps, core, perl = TRUE)
  inverted <- ifelse(is_caps_tail, sub(caps_tail, "\\2, \\1", core, perl = TRUE),
                     ifelse(is_initials, trimws(sub(initials, "\\1, \\2", core, perl = TRUE)),
                            ifelse(grepl(particle_tail, core, perl = TRUE), sub(particle_tail, "\\2, \\1", core, perl = TRUE),
                                   sub("^(.*\\S)\\s+(\\S+)$", "\\2, \\1", core))))
  inverted <- ifelse(nzchar(suffix), paste0(inverted, ", ", suffix), inverted)
  ifelse(grepl(",", core) | !grepl("\\s", core), ifelse(nzchar(suffix), paste0(core, ", ", suffix), core), inverted)
}

# Escape the characters that LaTeX treats as special in a BibTeX field.
bib_escape <- function(s) {
  s <- gsub("\\", "\001", s, fixed = TRUE)
  s <- gsub("([{}&%$#_])", "\\\\\\1", s)
  s <- gsub("\001", "\\textbackslash{}", s, fixed = TRUE)
  s <- gsub("~", "\\textasciitilde{}", s, fixed = TRUE)
  gsub("^", "\\textasciicircum{}", s, fixed = TRUE)
}
