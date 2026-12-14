#' Search the catalogue in an interactive app
#'
#' Starts a Shiny app in the browser: type a group name, a scientific name, a
#' DOI or free text (with the syntax of [bd_search()]), narrow the results with
#' the filters, open the datasets, and download the results as CSV or as
#' citation records (RIS or BibTeX). Scientific names can be resolved with the
#' GBIF species API to add their synonyms (internet connection needed).
#' The app uses the cached catalogue release (see [bd_download()]) or, without
#' one, the example subset. Needs the shiny package.
#'
#' @param data A catalogue data frame, by default [bd_catalogue()].
#' @param launch Logical. Start the app; with `FALSE`, the app object is
#'   returned without starting it.
#' @param ... Further arguments passed to [shiny::runApp()].
#' @return The app object (invisibly when started).
#' @examples
#' \dontrun{
#' bd_app()
#' }
#' @export
bd_app <- function(data = bd_catalogue(), launch = interactive(), ...) {
  if (!requireNamespace("shiny", quietly = TRUE)) {
    stop("The app needs the shiny package: install.packages(\"shiny\").", call. = FALSE)
  }
  check_columns(data, c("title", "link", "year", "groups", "data_types", "realms", "regions", "access_route",
                        "tier", "supplement", "record_class"), "bd_app()")
  values <- function(col) {
    v <- unique(trimws(unlist(strsplit(chr(data[[col]]), ";", fixed = TRUE))))
    sort(v[nzchar(v)])
  }
  years <- range(as_num(data$year), na.rm = TRUE)
  if (!all(is.finite(years))) years <- c(1900, as.numeric(format(Sys.Date(), "%Y")))
  ui <- shiny::fluidPage(
    shiny::tags$head(shiny::tags$style(shiny::HTML(paste(
      "body{font-family:system-ui,-apple-system,'Segoe UI',sans-serif;}",
      ".well{background:#f4f4f7;border:none;} table a{color:#3D5A80;} h2{color:#3D405B;font-size:1.5rem;}")))),
    shiny::titlePanel("biodatacat: search a global catalogue of biodiversity datasets"),
    shiny::sidebarLayout(
      shiny::sidebarPanel(width = 3,
        shiny::textInput("query", "Group, species, DOI or words", placeholder = "e.g. seabirds, Bombus terrestris"),
        shiny::radioButtons("fields", "Search in", c("Titles and descriptions" = "both", "Titles only" = "title"),
                            inline = TRUE),
        shiny::checkboxInput("related", "Include related groups", TRUE),
        shiny::checkboxInput("gbif", "Add synonyms of scientific names from GBIF (internet)", FALSE),
        shiny::checkboxInput("core", "Core set only", FALSE),
        shiny::selectInput("group", "Taxon groups", values("groups"), multiple = TRUE),
        shiny::selectInput("type", "Data types", values("data_types"), multiple = TRUE),
        shiny::selectInput("realm", "Realms", values("realms"), multiple = TRUE),
        shiny::selectInput("region", "Continents and oceans", values("regions"), multiple = TRUE),
        shiny::selectInput("access", "Access", values("access_route"), multiple = TRUE),
        shiny::checkboxInput("open_licence", "Open licence (CC0, CC BY, OGL)", FALSE),
        shiny::sliderInput("years", "Publication years", min = years[1], max = years[2], value = years, sep = ""),
        shiny::textInput("exclude", "Leave out entries mentioning (regular expression)", ""),
        shiny::selectInput("sort", "Order", c("rank", "newest", "oldest", "citations", "downloads", "title")),
        shiny::numericInput("show", "Rows shown", 200, min = 10, max = 5000, step = 50),
        shiny::downloadButton("csv", "CSV"), shiny::downloadButton("ris", "RIS"), shiny::downloadButton("bib", "BibTeX")),
      shiny::mainPanel(width = 9,
        shiny::textOutput("count"),
        shiny::tags$hr(),
        shiny::tableOutput("table"))))
  server <- function(input, output, session) {
    result <- shiny::reactive({
      q <- trimws(input$query)
      fields <- if (identical(input$fields, "title")) "title" else c("title", "description")
      out <- tryCatch({
        x <- if (nzchar(q)) {
          suppressMessages(bd_search(q, data = data, related = isTRUE(input$related), fields = fields,
                                     gbif = isTRUE(input$gbif)))
        } else {
          data
        }
        x <- bd_filter(x, type = nz(input$type), realm = nz(input$realm), region = nz(input$region),
                       group = nz(input$group), access = nz(input$access), core = isTRUE(input$core),
                       open_licence = isTRUE(input$open_licence),
                       years = if (isTRUE(all.equal(as.numeric(input$years), as.numeric(years)))) NULL else input$years,
                       exclude = if (nzchar(trimws(input$exclude))) input$exclude else NULL)
        bd_sort(x, input$sort)
      }, error = function(e) e)
      shiny::validate(shiny::need(!inherits(out, "error"),
                                  if (inherits(out, "error")) conditionMessage(out) else ""))
      out
    })
    output$count <- shiny::renderText({
      x <- result()
      paste0(format(nrow(x), big.mark = ","), " entries (", format(sum(x$core %in% TRUE), big.mark = ","),
             " in the core set)")
    })
    output$table <- shiny::renderTable({
      n <- suppressWarnings(as.integer(input$show))
      if (is.na(n)) n <- 200L
      x <- utils::head(result(), max(10L, min(5000L, n)))
      if (!nrow(x)) return(NULL)
      esc <- function(s) {
        s <- gsub("&", "&amp;", chr(s), fixed = TRUE)
        s <- gsub("<", "&lt;", s, fixed = TRUE)
        s <- gsub(">", "&gt;", s, fixed = TRUE)
        gsub("\"", "&quot;", s, fixed = TRUE)
      }
      data.frame(Title = ifelse(grepl("^https?://", x$link),
                                paste0('<a href="', esc(x$link), '" target="_blank" rel="noopener">', esc(x$title), "</a>"),
                                esc(x$title)),
                 Year = esc(x$year), Groups = esc(gsub(";", ", ", x$groups)), `Data types` = esc(gsub(";", ", ", x$data_types)),
                 Realms = esc(gsub(";", ", ", x$realms)), Regions = esc(gsub(";", ", ", x$regions)),
                 Repository = esc(x$repository), Access = esc(x$access_route), check.names = FALSE)
    }, sanitize.text.function = function(s) s, striped = TRUE, hover = TRUE, spacing = "s")
    output$csv <- shiny::downloadHandler(function() "biodatacat_results.csv",
                                         function(file) bd_export(result(), file, format = "csv"))
    output$ris <- shiny::downloadHandler(function() "biodatacat_results.ris",
                                         function(file) bd_cite(result(), "ris", file = file))
    output$bib <- shiny::downloadHandler(function() "biodatacat_results.bib",
                                         function(file) bd_cite(result(), "bibtex", file = file))
  }
  app <- shiny::shinyApp(ui, server)
  if (launch) {
    shiny::runApp(app, ...)
    return(invisible(app))
  }
  app
}

#' NULL for empty selections
#' @noRd
nz <- function(v) if (length(v)) v else NULL
