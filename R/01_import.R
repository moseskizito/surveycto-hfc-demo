# 01_import.R: read the SurveyCTO exports and the sample list

read_export <- function(path) {
  df <- read.csv(path, check.names = FALSE, stringsAsFactors = FALSE, na.strings = "")
  names(df) <- tolower(names(df))
  df
}

# ---- main survey (SurveyCTO wide export)
survey <- read_export(file.path(paths$raw, "vht_household_survey_WIDE.csv"))
names(survey) <- sub("^gps-", "gps_", names(survey))        # gps-Latitude -> gps_latitude
survey$submitted <- as.POSIXct(survey$submissiondate, format = "%b %d, %Y %I:%M:%S %p", tz = "UTC")
stopifnot(!anyNA(survey$submitted), !anyDuplicated(survey$key))

outcome_labels <- c("1" = "Complete", "2" = "Partial", "3" = "Refused", "4" = "Nobody home",
                    "5" = "Respondent unavailable", "6" = "Dwelling vacant or not found", "7" = "Household moved")

# ---- sample list (the form's preload file)
preload <- read.csv(file.path(paths$form, "hh_preload.csv"), stringsAsFactors = FALSE)
stopifnot(!anyDuplicated(preload$hhid))

# ---- back-checks
backcheck <- read_export(file.path(paths$raw, "vht_backcheck_WIDE.csv"))
for (v in c("hhsize", "roof", "n_nets", "vht_visit", "key")) {
  names(backcheck)[names(backcheck) == v] <- paste0("bc_", v)
}
stopifnot(!anyDuplicated(backcheck$hhid))

complete <- survey[survey$visit_outcome == 1, ]              # most checks use completed interviews
