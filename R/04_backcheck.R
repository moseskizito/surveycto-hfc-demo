# 04_backcheck.R: compare back-check answers with the original interview
#   type 1 (should not change):          hhsize, roof
#   type 2 (tests enumerator skill):     n_nets
#   type 3 (tests question stability):   vht_visit
# Output: share of answers that differ, by enumerator and variable (enum_id 0 = all enumerators).

bc_vars <- c("hhsize", "roof", "n_nets", "vht_visit")
first <- complete[order(complete$hhid, complete$submitted), ]
first <- first[!duplicated(first$hhid), c("hhid", "enum_id", bc_vars)]   # first copy if sent twice
matched <- merge(first, backcheck, by = "hhid")

long <- do.call(rbind, lapply(bc_vars, function(v) {
  data.frame(hhid = matched$hhid, enum_id = matched$enum_id, variable = v,
             different = as.integer(matched[[v]] != matched[[paste0("bc_", v)]]))
}))
long <- long[!is.na(long$different), ]

tally <- function(by) {
  compared  <- aggregate(long["different"], by = long[by], FUN = length)
  different <- aggregate(long["different"], by = long[by], FUN = sum)
  names(compared)[names(compared) == "different"] <- "compared"
  merge(compared, different, by = by)
}
overall <- tally("variable")
overall$enum_id <- 0
rates <- rbind(overall[, c("enum_id", "variable", "compared", "different")],
               tally(c("enum_id", "variable"))[, c("enum_id", "variable", "compared", "different")])
rates$rate <- rates$different / rates$compared
save_check("backcheck", rates[order(rates$enum_id, rates$variable), ])
