# Open the RStudio project and source this file, or run Rscript r/example.R.
frames <- sys.frames()
source_files <- vapply(frames, function(frame) if (is.null(frame$ofile)) "" else frame$ofile, character(1))
source_files <- source_files[nzchar(source_files)]
entry <- if (length(source_files)) tail(source_files, 1) else sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)[1])
if (!length(source_files)) entry <- gsub("~+~", " ", entry, fixed = TRUE)
source(file.path(dirname(normalizePath(entry)), "run.R"))
output <- file.path("runs", "r-demo")
etf_main(c("demo", "--output-dir", output))
if (nzchar(Sys.which("quarto"))) etf_main(c("report", "--run-dir", output, "--output", file.path(output, "report.html")))
