test_that("the release table lists the files bd_download() needs", {
  rel <- bd_releases()
  expect_true(all(c("version", "doi", "url", "file", "bytes", "md5", "entries") %in% names(rel)))
  expect_gt(nrow(rel), 0)
  expect_true(all(grepl("^10\\.5281/zenodo\\.[0-9]+$", rel$doi)))
  expect_true(all(grepl("^https://zenodo\\.org/records/[0-9]+/files/", rel$url)))
  expect_true(all(grepl("^[0-9a-f]{32}$", rel$md5)))
  expect_false(anyDuplicated(rel$version) > 0)
})

test_that("bd_download() rejects an unknown release", {
  expect_error(bd_download(version = "0.0.0", quiet = TRUE), "Unknown release")
})
