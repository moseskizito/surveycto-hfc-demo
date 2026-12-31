# 03_textaudit.R: paradata - how long the enumerator spent reading the consent statement
# Each completed interview has a SurveyCTO text audit file (one row per field, with seconds spent on it).

audited <- complete[!is.na(complete$text_audit) & complete$text_audit != "", id_cols]
audit_files <- gsub("\\\\", "/", complete$text_audit[!is.na(complete$text_audit) & complete$text_audit != ""])

audited$consent_seconds <- vapply(audit_files, function(f) {
  ta <- read.csv(file.path(paths$raw, f), check.names = FALSE)
  secs <- ta[["Total duration (seconds)"]][ta[["Field name"]] == "consent"]
  if (length(secs)) mean(secs) else NA_real_
}, numeric(1), USE.NAMES = FALSE)

rushed <- audited[!is.na(audited$consent_seconds) & audited$consent_seconds < th[["consent_min_seconds"]], ]
save_check("textaudit", rushed[order(rushed$enum_id, rushed$hhid), ])
