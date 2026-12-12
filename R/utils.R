#' Convert to numbers without coercion warnings
#'
#' @param v A vector.
#' @return A numeric vector; values that are not plain numbers become `NA`.
#' @keywords internal
#' @noRd
as_num <- function(v) {
  v <- trimws(as.character(v))
  out <- rep(NA_real_, length(v))
  ok <- !is.na(v) & grepl("^-?[0-9]+(\\.[0-9]+)?$", v)
  out[ok] <- as.numeric(v[ok])
  out
}
