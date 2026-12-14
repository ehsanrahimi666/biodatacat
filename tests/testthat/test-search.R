example_file <- system.file("extdata", "catalogue_example.csv.gz", package = "biodatacat")
cat_data <- bd_catalogue(example_file)

test_that("the bundled example catalogue loads with the expected columns", {
  expect_gt(nrow(cat_data), 1000)
  expect_true(all(c("entry_id", "tier", "title", "link", "groups", "data_types", "realms", "regions") %in% names(cat_data)))
  expect_false(anyDuplicated(cat_data$entry_id) > 0)
})

test_that("group search returns entries of the group and, optionally, related groups", {
  b <- bd_search("birds", data = cat_data)
  expect_gt(nrow(b), 0)
  direct <- b[b$match == "group", ]
  expect_true(all(grepl("birds", direct$groups, fixed = TRUE)))
  strict <- bd_search("birds", data = cat_data, related = FALSE)
  expect_true(all(strict$match == "group"))
  expect_lte(nrow(strict), nrow(b))
})

test_that("a broad group includes its narrower groups", {
  ins <- bd_search("insects", data = cat_data)
  expect_true(any(grepl("bees", ins$groups, fixed = TRUE)))
})

test_that("species search matches titles and descriptions", {
  m <- bd_search("Danaus plexippus", data = cat_data)
  expect_true(all(grepl("Danaus plexippus|monarch butterfl", paste(m$title, m$description), ignore.case = TRUE)))
})

test_that("results are ranked", {
  b <- bd_search("butterflies", data = cat_data)
  expect_false(is.unsorted(b$rank))
})

test_that("free text requires every word, and quoted phrases as written", {
  x <- bd_search("pollination network", data = cat_data)
  txt <- paste(x$title, x$description)
  expect_true(all(grepl("\\bpollination\\b", txt, ignore.case = TRUE) & grepl("\\bnetworks?\\b", txt, ignore.case = TRUE)))
  y <- bd_search('"pollination network"', data = cat_data)
  expect_lte(nrow(y), nrow(x))
  expect_true(all(grepl("pollination[ -]+networks?", paste(y$title, y$description), ignore.case = TRUE)))
})

test_that("filters narrow the results", {
  f <- bd_search("fish", data = cat_data)
  m <- bd_filter(f, realm = "marine", supplements = FALSE, years = c(2010, 2026))
  expect_lte(nrow(m), nrow(f))
  expect_true(all(grepl("marine", m$realms, fixed = TRUE)))
  expect_false(any(m$supplement))
  expect_error(bd_filter(f, years = 2020), "two numbers")
})

test_that("the core filter keeps core entries only and extracts rank last", {
  x <- bd_search("plants", data = cat_data)
  k <- bd_filter(x, core = TRUE)
  expect_true(all(k$core))
  expect_false(any(k$record_class == "literature extract"))
  ext <- x[x$record_class == "literature extract", ]
  if (nrow(ext) > 0) expect_true(all(ext$rank == 5L))
})

test_that("counts split multi-valued columns", {
  n <- bd_count(cat_data, "realms")
  expect_true(all(c("realms", "entries") %in% names(n)))
  expect_false(is.unsorted(rev(n$entries)))
  expect_error(bd_count(cat_data, "nonexistent"), "nonexistent")
})

test_that("citations are written in RIS and BibTeX", {
  x <- head(bd_search("plants", data = cat_data), 5)
  ris <- bd_cite(x, "ris")
  expect_equal(sum(ris == "TY  - DATA"), 5)
  bib <- bd_cite(x, "bibtex")
  expect_equal(sum(grepl("^@misc\\{", bib)), 5)
  f <- tempfile(fileext = ".ris")
  expect_identical(bd_cite(x, "ris", file = f), f)
  expect_true(file.exists(f))
})

test_that("BibTeX records escape special characters and keep et al.", {
  x <- data.frame(entry_id = "BDC-000001", title = "Bees & wasps: 50% of {traits}", year = "2020",
                  creators = "Smith, J.; Natural History Museum; Lee, K. et al.", repository = "Zenodo",
                  doi = "10.5281/zenodo.1", link = "https://doi.org/10.5281/zenodo.1")
  bib <- bd_cite(x, "bibtex")
  expect_true(any(bib == "  title = {Bees \\& wasps: 50\\% of \\{traits\\}},"))
  expect_true(any(bib == "  author = {Smith, J. and {Natural History Museum} and Lee, K. and others},"))
  ris <- bd_cite(x, "ris")
  expect_equal(ris[grepl("^AU", ris)], c("AU  - Smith, J.", "AU  - Natural History Museum,", "AU  - Lee, K."))
  z <- transform(x, creators = enc2utf8("Ver\u00edssimo, A.; M\u00fcller, J."), title = enc2utf8("Pe\u00f1a data"))
  f <- tempfile(fileext = ".ris")
  bd_cite(z, "ris", file = f)
  expect_true(any(readLines(f, encoding = "UTF-8") == enc2utf8("AU  - Ver\u00edssimo, A.")))
  y <- transform(x, creators = "Zhixuan Wang; Guizhi Wang")
  expect_equal(grep("^AU", bd_cite(y, "ris"), value = TRUE), c("AU  - Wang, Zhixuan", "AU  - Wang, Guizhi"))
  expect_true(any(bd_cite(y, "bibtex") == "  author = {Wang, Zhixuan and Wang, Guizhi},"))
  w <- transform(x, creators = "Bellis GA; Smith J. R.; --, --")
  expect_equal(grep("^AU", bd_cite(w, "ris"), value = TRUE), c("AU  - Bellis, GA", "AU  - Smith, J. R."))
  expect_true(any(bd_cite(w, "bibtex") == "  author = {Bellis, GA and Smith, J. R.},"))
  u <- transform(x, creators = "NTL LTER Lead PI; Florida Coastal Everglades; Principal Investigator; Professor Of Biology")
  expect_equal(grep("^AU", bd_cite(u, "ris"), value = TRUE),
               c("AU  - NTL LTER Lead PI,", "AU  - Florida Coastal Everglades,", "AU  - Principal Investigator,",
                 "AU  - Professor Of Biology,"))
  p <- transform(x, creators = paste("Wim van der Putten; X. M. Van Der Burgt; Cajo J. F. Ter Braak;",
                                     "Caio C\u00e9sar Pires de Paula; Dr Luke Clifton; Professor Mark Sansom; Hai Van Nguyen"))
  expect_equal(grep("^AU", bd_cite(p, "ris"), value = TRUE),
               c("AU  - van der Putten, Wim", "AU  - Van Der Burgt, X. M.", "AU  - Ter Braak, Cajo J. F.",
                 "AU  - de Paula, Caio C\u00e9sar Pires", "AU  - Clifton, Luke", "AU  - Sansom, Mark",
                 "AU  - Nguyen, Hai Van"))
  q <- transform(x, creators = "A. Batista Filho; Mrs Anika Shain Cook; Smith, Dr Jane; Christina Von Haaren; Dr.Vahida Attar")
  expect_equal(grep("^AU", bd_cite(q, "ris"), value = TRUE),
               c("AU  - Batista Filho, A.", "AU  - Cook, Anika Shain", "AU  - Smith, Jane", "AU  - Von Haaren, Christina",
                 "AU  - Attar, Vahida"))
  expect_true(any(bd_cite(q, "bibtex") == paste0("  author = {Batista Filho, A. and Cook, Anika Shain and Smith, Jane and ",
                                                 "Von Haaren, Christina and Attar, Vahida},")))
  expect_equal(grep("^AU", bd_cite(transform(x, creators = "Marcin Nobis; Pi-Jing Wei; Kristin Boardman"), "ris"),
                    value = TRUE), c("AU  - Nobis, Marcin", "AU  - Wei, Pi-Jing", "AU  - Boardman, Kristin"))
  v <- transform(x, creators = "Ruixian LIU; C. Kenneth Dodd, Jr.; Ivanov IV")
  expect_equal(grep("^AU", bd_cite(v, "ris"), value = TRUE),
               c("AU  - LIU, Ruixian", "AU  - Dodd, C. Kenneth, Jr.", "AU  - Ivanov, IV"))
})

test_that("a release can be registered from a local file", {
  old <- Sys.getenv("R_USER_CACHE_DIR", NA)
  Sys.setenv(R_USER_CACHE_DIR = file.path(tempdir(), "bd-cache"))
  on.exit(if (is.na(old)) Sys.unsetenv("R_USER_CACHE_DIR") else Sys.setenv(R_USER_CACHE_DIR = old), add = TRUE)
  src <- system.file("extdata", "catalogue_example.csv.gz", package = "biodatacat")
  path <- bd_set_catalogue(src)
  expect_true(file.exists(path))
  expect_equal(nrow(bd_catalogue()), nrow(cat_data))
  expect_identical(bd_catalogue()$entry_id, cat_data$entry_id)
  stamp <- readLines(file.path(dirname(path), "release.txt"))
  expect_identical(stamp[1], unname(tools::md5sum(path)))
  expect_identical(stamp[2], "registered copy")
})

test_that("live search drops records already in the catalogue", {
  skip_on_cran()
  skip_on_ci()
  skip_if_not_installed("curl")
  skip_if_offline("api.datacite.org")
  x <- bd_live("Danaus plexippus", n = 50, data = cat_data)
  expect_true(all(x$status == "unchecked"))
  expect_false(any(x$doi %in% tolower(cat_data$doi)))
})

test_that("names covering several groups return all of them without related groups", {
  v <- bd_search("vertebrates", data = cat_data, related = FALSE)
  expect_true(all(v$match == "group"))
  expect_true(any(grepl("birds", v$groups, fixed = TRUE)))
  expect_true(any(grepl("fishes", v$groups, fixed = TRUE)))
})

test_that("special characters in free text are matched literally unless regex = TRUE", {
  expect_no_error(x <- suppressMessages(bd_search("pollen (load", data = cat_data)))
  expect_true(all(grepl("(load", tolower(paste(x$title, x$description)), fixed = TRUE)))
  y <- bd_search("pollination netw.rk", data = cat_data, regex = TRUE)
  expect_true(all(grepl("pollination netw.rk", paste(y$title, y$description), ignore.case = TRUE)))
})
