# Run once in RStudio or with Rscript r/setup.R.
packages <- c("jsonlite", "digest", "ggplot2", "knitr", "rmarkdown")
missing <- packages[!vapply(packages, requireNamespace, logical(1), quietly = TRUE)]
if (length(missing)) install.packages(missing, repos = "https://cloud.r-project.org")
remaining <- packages[!vapply(packages, requireNamespace, logical(1), quietly = TRUE)]
if (length(remaining)) stop(paste("R packages are unavailable:", paste(remaining, collapse = ", ")))
cat("R dependencies are ready. Run source('r/example.R') for the synthetic example.\n")
if (!nzchar(Sys.which("quarto"))) cat("Install Quarto from https://quarto.org/docs/get-started/ to render HTML reports.\n")
