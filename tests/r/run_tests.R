# Each test file runs in a fresh R session to avoid hidden state dependencies.
arguments <- commandArgs(TRUE)
files <- list.files("tests/r", pattern = "^test_.*\\.R$", full.names = TRUE)
for (file in files) {
  status <- system2(file.path(R.home("bin"), "Rscript"), shQuote(file))
  if (status != 0L) stop(paste("R tests failed in", file), call. = FALSE)
}
cat(length(files), "native R test files passed.\n")
