example_file <- system.file("extdata", "catalogue_example.csv.gz", package = "biodatacat")
cat_data <- bd_catalogue(example_file)
txt_of <- function(x) paste(x$title, x$description)

test_that("names of parts of a group are narrowed by text within the group", {
  g <- bd_groups()
  pat <- g$narrow[g$alias == "seabirds"]
  s <- bd_search("seabirds", data = cat_data)
  expect_gt(nrow(s), 0)
  expect_true(all(s$match %in% c("subgroup", "related group")))
  expect_true(all(grepl(pat, txt_of(s), ignore.case = TRUE, perl = TRUE)))
  expect_true(all(grepl("birds", s$groups[s$match == "subgroup"], fixed = TRUE)))
  whole <- bd_search("seabirds", data = cat_data, narrow = FALSE)
  expect_gte(nrow(whole), nrow(s))
  expect_true(all(whole$match %in% c("group", "related group")))
})

test_that("topics are searched in all entries", {
  g <- bd_groups()
  for (topic in c("invasive species", "pollination", "fisheries")) {
    x <- bd_search(topic, data = cat_data)
    expect_gt(nrow(x), 0)
    expect_true(all(x$match == "text"))
    expect_true(all(grepl(g$narrow[g$alias == topic], txt_of(x), ignore.case = TRUE, perl = TRUE)))
  }
  p <- bd_search("pollination", data = cat_data)
  expect_gt(length(unique(unlist(strsplit(p$groups, ";", fixed = TRUE)))), 5)
})

test_that("narrowing patterns leave out other meanings of the words", {
  g <- bd_groups()
  pat <- function(alias) paste0("(*UCP)", g$narrow[g$alias == alias])
  no <- function(alias, s) expect_false(grepl(pat(alias), s, ignore.case = TRUE, perl = TRUE), label = paste(alias, "/", s))
  yes <- function(alias, s) expect_true(grepl(pat(alias), s, ignore.case = TRUE, perl = TRUE), label = paste(alias, "/", s))
  no("invasive species", "Non-invasive sampling of hair")
  yes("invasive species", "Invasive plants of Europe")
  no("wasps", "WASP-34b photometry")
  yes("wasps", "Parasitic wasps of Costa Rica")
  no("seabirds", "SeaBird CTD casts in the Baltic")
  yes("seabirds", "Seabird colonies of Svalbard")
  no("sharks", "Water levels of Shark Slough")
  yes("sharks", "Shark bycatch in longline fisheries")
  no("elephants", "Diving of elephant seals")
  yes("elephants", "African elephant movements")
  no("conifers", "Cedar Creek grassland plots")
  no("cod", "Beaches of Cape Cod")
  yes("cod", "Atlantic cod stocks")
  no("salmon", "Salmonella in poultry")
  yes("salmon", "Salmon smolt counts")
  no("shrimps", "SHRIMP U-Pb zircon ages")
  yes("shrimps", "Shrimp trawl surveys")
  no("sea anemones", "Anemone nemorosa flowering")
  yes("sea anemones", "Sea anemone symbionts")
  no("whales", "Whale shark sightings")
  no("rays", "Cosmic rays at the South Pole")
  yes("rays", "Manta ray photo identification")
  no("fisheries", "Electrofishing of stream reaches")
  no("migratory species", "Cell migration assays")
  yes("migratory species", "Bird migration routes")
  no("snakes", "Python code for species distribution models")
})

test_that("the dictionary has unique names and valid patterns", {
  g <- bd_groups()
  expect_false(anyDuplicated(tolower(g$alias)) > 0)
  for (p in c(g$narrow, g$pattern)) if (!is.na(p) && nzchar(p)) expect_no_error(grepl(paste0("(*UCP)", p), "x", perl = TRUE))
  groups <- unique(unlist(strsplit(g$group[!is.na(g$group)], "|", fixed = TRUE)))
  known <- c("*", unique(unlist(strsplit(cat_data$groups[!is.na(cat_data$groups)], ";", fixed = TRUE))))
  expect_true(all(groups[nzchar(groups)] %in% known))
})

test_that("OR, exclusions and wildcards work in free text", {
  a <- bd_search("pollinat*", data = cat_data)
  expect_true(all(grepl("\\bpollinat", txt_of(a), ignore.case = TRUE)))
  o <- bd_search("moth OR butterfly", data = cat_data)
  expect_true(all(grepl("\\b(moths?|butterfl(y|ies))\\b", txt_of(o), ignore.case = TRUE)))
  b <- bd_search("bees -honey", data = cat_data)
  expect_gt(nrow(b), 0)
  expect_false(any(grepl("\\bhoney(s|es)?\\b", txt_of(b), ignore.case = TRUE)))
  b2 <- bd_search("bees -honey*", data = cat_data)
  expect_false(any(grepl("\\bhoney", txt_of(b2), ignore.case = TRUE)))
})

test_that("singular and plural forms match each other", {
  one <- bd_search("pollination network", data = cat_data)
  many <- bd_search("pollination networks", data = cat_data)
  expect_setequal(one$entry_id, many$entry_id)
  sv <- bd_search("surveys", data = cat_data, fields = "title")
  expect_gt(nrow(sv), 0)
  expect_true(all(grepl("\\bsurveys?\\b", sv$title, ignore.case = TRUE)))
  expect_setequal(sv$entry_id, bd_search("survey", data = cat_data, fields = "title")$entry_id)
  rx <- biodatacat:::term_regex("butterflies")
  expect_true(grepl(rx, "a butterfly", perl = TRUE) && grepl(rx, "two butterflies", perl = TRUE))
  rx <- biodatacat:::term_regex("fishes")
  expect_true(grepl(rx, "a fish", perl = TRUE) && grepl(rx, "fishes", perl = TRUE))
})

test_that("word boundaries hold for letters outside ASCII", {
  d <- cat_data[1:3, ]
  d$title <- c("Datos de café en México", "Cafeteria survey", "Kaffee cafés")
  d$description <- NA
  r <- bd_search("café", data = d)
  expect_setequal(r$title, d$title[c(1, 3)])
  r2 <- bd_search("caf", data = d)
  expect_equal(nrow(r2), 0)
})

test_that("long queries are refused with a clear message", {
  expect_error(bd_search(paste(rep("bee", 60), collapse = " "), data = cat_data), "more than 50 terms")
})

test_that("several queries are combined with any or all", {
  any_q <- bd_search(c("bats", "seabirds"), data = cat_data)
  all_q <- bd_search(c("bees", "pesticide*"), combine = "all", data = cat_data)
  expect_true("query" %in% names(any_q))
  expect_equal(nrow(any_q), length(unique(c(bd_search("bats", data = cat_data)$entry_id,
                                            bd_search("seabirds", data = cat_data)$entry_id))))
  expect_true(all(grepl("\\bpesticide", txt_of(all_q), ignore.case = TRUE)))
  expect_true(all(all_q$query == "bees; pesticide*"))
})

test_that("the search index follows changes to the data", {
  d <- cat_data[1:50, ]
  first <- bd_search("zzqxj", data = d)
  expect_equal(nrow(first), 0)
  d$title[7] <- "Records of zzqxj in a test"
  second <- bd_search("zzqxj", data = d)
  expect_equal(second$entry_id, d$entry_id[7])
})

test_that("search fields can be limited to titles", {
  t <- bd_search("pollinator*", data = cat_data, fields = "title")
  expect_true(all(grepl("\\bpollinator", t$title, ignore.case = TRUE)))
  expect_lte(nrow(t), nrow(bd_search("pollinator*", data = cat_data)))
})

test_that("DOIs are found as dataset, version or part, and related-article DOIs", {
  r <- cat_data[!is.na(cat_data$related_paper_dois) & !is.na(cat_data$member_dois), ][1, ]
  own <- bd_search(paste0("https://doi.org/", toupper(r$doi)), data = cat_data)
  expect_true(r$entry_id %in% own$entry_id)
  expect_true(all(own$match == "DOI"))
  d <- bd_doi(c(strsplit(r$related_paper_dois, ";")[[1]][1], r$doi), data = cat_data)
  expect_true(all(c("related article", "dataset") %in% d$doi_role))
  expect_message(bd_doi("10.0000/not.a.doi", data = cat_data), "None of the DOIs")
  expect_error(bd_doi("not a doi", data = cat_data), "Not a DOI")
  nd <- biodatacat:::normalise_doi
  expect_equal(nd(c("doi.org/10.1234/ABC.", "https://dx.doi.org/10.1234%2Fabc", "doi: 10.1234/abc;")),
               rep("10.1234/abc", 3))
  expect_equal(nrow(bd_doi(paste0(r$doi, "."), data = cat_data)), 1L)
})

test_that("scientific names are searched as text unless GBIF is asked", {
  ls <- biodatacat:::looks_scientific
  expect_true(ls("Bombus terrestris"))
  expect_true(ls("Apis mellifera ligustica"))
  expect_false(ls("bombus terrestris"))
  expect_false(ls("Fish traits of Europe"))
  b <- bd_search("Bombus terrestris", data = cat_data)
  expect_true(all(b$match == "text"))
  expect_true(all(grepl("\\bBombus\\b", txt_of(b)) & grepl("\\bterrestris\\b", txt_of(b))))
  i <- bd_search("India fishes", data = cat_data)
  expect_true(all(grepl("\\bIndia\\b", txt_of(i), ignore.case = TRUE) & grepl("\\bfish(es)?\\b", txt_of(i), ignore.case = TRUE)))
})

test_that("taxa get the catalogue group of the catalogue build", {
  tg <- biodatacat:::taxon_group
  expect_equal(tg("Animalia", "Arthropoda", "Insecta", "Hymenoptera", "Apidae"), "bees")
  expect_equal(tg("Animalia", "Arthropoda", "Insecta", "Hymenoptera", "Formicidae"), "other_insects")
  expect_equal(tg("Animalia", "Arthropoda", "Insecta", "Lepidoptera", "Nymphalidae"), "butterflies_moths")
  expect_equal(tg("Animalia", "Chordata", NA, "Perciformes", "Percidae"), "fishes")
  expect_equal(tg("Animalia", "Chordata", "Ascidiacea", "Stolidobranchia", "Styelidae"), "other_invertebrates")
  expect_equal(tg("Plantae", "Tracheophyta", "Magnoliopsida", "Fagales", "Fagaceae"), "vascular_plants")
  expect_equal(tg("Bacteria", "Cyanobacteria", NA, NA, NA), "microorganisms")
})

test_that("filters work", {
  x <- cat_data
  expect_true(all(grepl("birds", bd_filter(x, group = "birds")$groups, fixed = TRUE)))
  expect_true(all(grepl("zenodo", bd_filter(x, repository = "zenodo")$repository, ignore.case = TRUE)))
  expect_true(all(bd_filter(x, open_licence = TRUE)$licence_class %in% c("CC0", "CC BY (any)", "OGL")))
  expect_true(all(bd_filter(x, licence = "CC0")$licence_class == "CC0"))
  expect_true(all(bd_filter(x, record_class = "dataset")$record_class == "dataset"))
  expect_true(all(as.numeric(bd_filter(x, min_citations = 5)$citations) >= 5))
  expect_true(all(as.numeric(bd_filter(x, min_downloads = 100)$downloads) >= 100))
  expect_true(all(!is.na(bd_filter(x, has_doi = TRUE)$doi)))
  expect_true(all(is.na(bd_filter(x, has_doi = FALSE)$doi)))
  expect_equal(nrow(bd_filter(x, has_doi = TRUE)) + nrow(bd_filter(x, has_doi = FALSE)), nrow(x))
  expect_false(any(grepl("\\bmice\\b", txt_of(bd_filter(x, exclude = "\\bmice\\b")), ignore.case = TRUE)))
  k <- bd_filter(x, known_issues = FALSE)
  expect_true(all(is.na(k$known_issue) | !nzchar(k$known_issue)))
  cr <- x$creators[!is.na(x$creators)][1]
  sur <- sub(",.*", "", cr)
  expect_true(all(grepl(sur, bd_filter(x, creator = sur)$creators, fixed = TRUE)))
  m <- bd_filter(x, type = "traits", realm = "marine")
  expect_true(all(grepl("(^|;)traits(;|$)", m$data_types) & grepl("(^|;)marine(;|$)", m$realms)))
})

test_that("bad filter arguments and missing columns give clear errors", {
  expect_error(bd_filter(cat_data, type = NA_character_), "`type`")
  expect_error(bd_filter(cat_data, core = NA), "`core`")
  expect_error(bd_filter(cat_data, years = c(NA, 2020)), "`years`")
  expect_error(bd_filter(cat_data, min_citations = "5"), "`min_citations`")
  expect_error(bd_filter(cat_data[, c("title", "year")], realm = "marine"), "realms")
  expect_error(bd_search("birds", data = cat_data[, c("title", "description")]), "groups")
  expect_error(bd_count(cat_data, "no_such_column"), "no_such_column")
  expect_error(bd_filter(cat_data, text = "(unclosed"), "`text` is not a valid regular expression")
  expect_error(bd_search("(unclosed", data = cat_data, regex = TRUE), "not a valid regular expression")
})

test_that("empty results pass through every function", {
  e <- cat_data[0, ]
  expect_equal(nrow(bd_filter(e, type = "traits", text = "x", years = c(2000, 2020))), 0)
  expect_equal(nrow(bd_count(e, "groups")), 0)
  expect_equal(nrow(bd_count(e, "decade")), 0)
  expect_output(print(bd_summary(e)), "^0 entries")
  expect_equal(bd_cite(e, "ris"), character(0))
  for (ext in c(".csv", ".tsv", ".ris", ".bib")) {
    f <- tempfile(fileext = ext)
    expect_no_error(bd_export(e, f))
    expect_true(file.exists(f))
  }
  expect_true(file.exists(bd_browse(e, open = FALSE)))
  expect_equal(nrow(suppressMessages(bd_search("zzqxj", data = cat_data))), 0)
})

test_that("results can be sorted, counted by decade and summarised", {
  b <- bd_search("birds", data = cat_data)
  n <- bd_sort(b, "newest")
  y <- suppressWarnings(as.numeric(n$year))
  expect_false(is.unsorted(rev(y[!is.na(y)])))
  o <- suppressWarnings(as.numeric(bd_sort(b, "oldest")$year))
  expect_false(is.unsorted(o[!is.na(o)]))
  cit <- suppressWarnings(as.numeric(bd_sort(b, "citations")$citations))
  expect_false(is.unsorted(rev(cit[!is.na(cit)])))
  dl <- suppressWarnings(as.numeric(bd_sort(b, "downloads")$downloads))
  expect_false(is.unsorted(rev(dl[!is.na(dl)])))
  expect_false(is.unsorted(tolower(bd_sort(b, "title")$title)))
  d <- bd_count(b, "decade")
  expect_equal(sum(d$entries), nrow(b))
  decades <- as.numeric(sub("s$", "", d$decade[d$decade != "not stated"]))
  expect_false(is.unsorted(decades))
  s <- bd_summary(b)
  expect_s3_class(s, "bd_summary")
  expect_equal(s$entries, nrow(b))
  out <- capture.output(print(s))
  expect_match(out[1], "^[0-9,]+ entries \\([0-9,]+ in the core set\\)")
  expect_false(any(grepl("\\(\\s+[0-9]", out)))
})

test_that("results are written to a browsable page, opened and exported", {
  b <- utils::head(bd_search("bats", data = cat_data), 20)
  f <- bd_browse(b, open = FALSE)
  page <- paste(readLines(f, encoding = "UTF-8"), collapse = "\n")
  expect_match(page, "<table", fixed = TRUE)
  expect_match(page, b$link[1], fixed = TRUE)
  opened <- character(0)
  old <- options(browser = function(url) opened <<- c(opened, url))
  on.exit(options(old), add = TRUE)
  links <- bd_open(b, rows = 1:2)
  expect_equal(opened, links)
  expect_error(bd_open(b, rows = 1:20, max = 5), "raise `max`")
  csv <- tempfile(fileext = ".csv")
  bd_export(b, csv)
  back <- utils::read.csv(csv, stringsAsFactors = FALSE, encoding = "UTF-8")
  expect_equal(nrow(back), nrow(b))
  tsv <- tempfile(fileext = ".tsv")
  bd_export(b, tsv)
  expect_equal(nrow(utils::read.delim(tsv, stringsAsFactors = FALSE, encoding = "UTF-8")), nrow(b))
  ris <- tempfile(fileext = ".ris")
  bd_export(b, ris)
  expect_equal(sum(grepl("^TY  -", readLines(ris, encoding = "UTF-8"))), nrow(b))
  bib <- tempfile(fileext = ".bib")
  bd_export(b, bib)
  expect_equal(sum(grepl("^@misc\\{", readLines(bib, encoding = "UTF-8"))), nrow(b))
  expect_error(bd_export(b, tempfile(fileext = ".xyz")), "format")
})

test_that("the app searches, filters and reports bad input", {
  skip_if_not_installed("shiny")
  app <- bd_app(data = cat_data, launch = FALSE)
  expect_s3_class(app, "shiny.appobj")
  yrs <- range(suppressWarnings(as.numeric(cat_data$year)), na.rm = TRUE)
  shiny::testServer(app, {
    session$setInputs(query = "bats", fields = "both", related = TRUE, gbif = FALSE, core = FALSE, group = NULL,
                      type = NULL, realm = NULL, region = NULL, access = NULL, open_licence = FALSE, years = yrs,
                      exclude = "", sort = "rank", show = 50)
    expect_equal(nrow(result()), nrow(bd_search("bats", data = cat_data)))
    expect_match(output$count, "entries")
    expect_match(output$table, "<a href=", fixed = TRUE)
    session$setInputs(core = TRUE)
    expect_true(all(result()$core))
    session$setInputs(fields = "title")
    expect_equal(nrow(result()), nrow(bd_filter(bd_search("bats", data = cat_data, fields = "title"), core = TRUE)))
    session$setInputs(show = NA)
    expect_match(output$table, "<table", fixed = TRUE)
    session$setInputs(exclude = "(unclosed")
    expect_error(result(), "regular expression")
  })
})

test_that("live search escapes query syntax", {
  le <- biodatacat:::lucene_escape
  expect_equal(le("bees:"), "bees\\:")
  expect_equal(le("a (b) [c] \"d\" e/f"), "a \\(b\\) \\[c\\] \\\"d\\\" e\\/f")
})

test_that("GBIF lookups and the GBIF live search work", {
  skip_on_cran()
  skip_on_ci()
  skip_if_not_installed("curl")
  skip_if_offline("api.gbif.org")
  t <- bd_taxon("Bombus terrestris")
  expect_equal(t$group, "bees")
  expect_equal(t$rank, "SPECIES")
  g <- bd_live("Danaus plexippus", n = 20, data = cat_data, source = "gbif")
  expect_true(all(g$source == "gbif"))
  expect_equal(rownames(g), as.character(seq_len(nrow(g))))
  s <- bd_search("Bombus terrestris", data = cat_data, gbif = TRUE)
  expect_true(all(s$match %in% c("species", "taxon group")))
  expect_message(x <- bd_search("India fishes", data = cat_data, gbif = TRUE), "searched as text")
  expect_true(all(x$match == "text"))
  expect_no_error(suppressWarnings(bd_live("bees:", n = 5, data = cat_data)))
})
