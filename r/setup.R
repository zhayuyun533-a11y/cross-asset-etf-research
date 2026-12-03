# Run once in RStudio or with Rscript r/setup.R.
frames <- sys.frames()
source_files <- vapply(frames, function(frame) if (is.null(frame$ofile)) "" else frame$ofile, character(1))
source_files <- source_files[nzchar(source_files)]
entry <- if (length(source_files)) tail(source_files, 1) else sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)[1])
if (!length(source_files)) entry <- gsub("~+~", " ", entry, fixed = TRUE)
example_path <- file.path(dirname(normalizePath(entry, mustWork = TRUE)), "example.R")
packages <- c("jsonlite", "digest", "ggplot2", "knitr", "rmarkdown")
missing <- packages[!vapply(packages, requireNamespace, logical(1), quietly = TRUE)]
if (length(missing)) install.packages(missing, repos = "https://cloud.r-project.org")
remaining <- packages[!vapply(packages, requireNamespace, logical(1), quietly = TRUE)]
if (length(remaining)) stop(paste("R packages are unavailable:", paste(remaining, collapse = ", ")))
cat("R dependencies are ready. Run source(", encodeString(example_path, quote = '"'), ") for the synthetic example.\n", sep = "")
if (!nzchar(Sys.which("quarto"))) cat("Install Quarto from https://quarto.org/docs/get-started/ to render HTML reports.\n")
