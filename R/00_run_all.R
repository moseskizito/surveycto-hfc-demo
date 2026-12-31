# surveycto-hfc-demo: run every high-frequency check
#
# Run from the repository root:   Rscript R/00_run_all.R
# Needs base R (4.1 or newer). If the writexl package is installed, an Excel report is written as well.
#
# Results go to output/checks/*.csv (and output/hfc_report.xlsx). Then run
#   python simulate/compare_output.py
# to compare them with the reference results in data/expected/.

invisible(Sys.setlocale("LC_TIME", "C"))      # SurveyCTO dates use English month names

root  <- normalizePath(".", winslash = "/")
paths <- list(raw = file.path(root, "data", "raw"),
              form = file.path(root, "form"),
              out = file.path(root, "output"))
dir.create(file.path(paths$out, "checks"), recursive = TRUE, showWarnings = FALSE)

# thresholds live in one file, shared with the Python reference
cfg <- read.csv(file.path(root, "config", "thresholds.csv"), stringsAsFactors = FALSE)
th  <- setNames(cfg$value, cfg$name)

# save one check as a CSV and keep it for the Excel report
results <- list()
save_check <- function(name, df) {
  rownames(df) <- NULL
  if (nrow(df) == 0) df <- data.frame(note = "no issues found")
  write.csv(df, file.path(paths$out, "checks", paste0(name, ".csv")), row.names = FALSE, na = "")
  results[[name]] <<- df
  cat(sprintf("%-14s %4d rows\n", name, if ("note" %in% names(df)) 0L else nrow(df)))
}

for (step in c("01_import.R", "02_hfc.R", "03_textaudit.R", "04_backcheck.R", "05_outcomes_progress.R")) {
  source(file.path(root, "R", step))
}

if (requireNamespace("writexl", quietly = TRUE)) {
  writexl::write_xlsx(results, file.path(paths$out, "hfc_report.xlsx"))
  cat("Excel report: output/hfc_report.xlsx\n")
} else {
  cat("Install the writexl package to get output/hfc_report.xlsx as well.\n")
}
cat("Done. Checks are in output/checks/\n")
