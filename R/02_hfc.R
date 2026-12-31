# 02_hfc.R: duplicates, sample IDs, interview length, enumerators, outliers, consistency, GPS

id_cols <- c("key", "hhid", "enum_id")

# ---- 1. the same household submitted more than once
dups <- survey[survey$hhid %in% survey$hhid[duplicated(survey$hhid)], ]
dups <- dups[order(dups$hhid, dups$submitted), c(id_cols, "submissiondate", "visit_outcome")]
save_check("duplicates", dups)

# ---- 2. household IDs that are not on the sample list
missing_ids <- survey[!survey$hhid %in% preload$hhid, id_cols]
save_check("not_in_sample", missing_ids[order(missing_ids$hhid), ])

# ---- 3. interview length (completed interviews)
lengths <- complete[, id_cols]
lengths$duration_min <- complete$duration / 60
lengths$flag <- ifelse(lengths$duration_min < th[["min_minutes"]], "too short",
                ifelse(lengths$duration_min > th[["max_minutes"]], "too long", ""))
lengths <- lengths[lengths$flag != "", ]
save_check("durations", lengths[order(lengths$enum_id, lengths$hhid), ])

# ---- 4. enumerator summary: flag anyone much faster than the median enumerator
minutes <- complete$duration / 60
enums <- data.frame(enum_id = sort(unique(complete$enum_id)))
enums$completes <- as.vector(table(complete$enum_id)[as.character(enums$enum_id)])
enums$mean_minutes <- as.vector(tapply(minutes, complete$enum_id, mean)[as.character(enums$enum_id)])
enums$flag <- ifelse(enums$mean_minutes < th[["enum_speed_ratio"]] * median(enums$mean_minutes),
                     "much faster than other enumerators", "")
save_check("enumerators", enums)

# ---- 5. outliers: values more than th["outlier_sd"] SDs from the mean (completed interviews)
outliers <- do.call(rbind, lapply(c("hhsize", "n_nets", "resp_age"), function(v) {
  x <- complete[[v]]
  flagged <- !is.na(x) & abs(x - mean(x, na.rm = TRUE)) > th[["outlier_sd"]] * sd(x, na.rm = TRUE)
  data.frame(complete[flagged, id_cols], value = x[flagged], variable = rep(v, sum(flagged)))
}))
save_check("outliers", outliers[order(outliers$variable, outliers$hhid), ])

# ---- 6. consistency between answers (completed interviews)
ages <- complete[, grep("^member_age_", names(complete))]
rels <- complete[, grep("^member_rel_", names(complete))]
u5_roster <- rowSums(sapply(ages, function(a) a %in% 0:4))
n_heads   <- rowSums(sapply(rels, function(r) r %in% 1))
rules <- list(
  nets_slept_gt_hhsize         = with(complete, !is.na(nets_slept) & !is.na(hhsize) & nets_slept > hhsize),
  u5_count_differs_from_roster = !is.na(complete$n_children_u5) & complete$n_children_u5 != u5_roster,
  not_exactly_one_head         = n_heads != 1
)
consistency <- do.call(rbind, lapply(names(rules), function(name) {
  data.frame(complete[rules[[name]], id_cols], check = rep(name, sum(rules[[name]])))
}))
save_check("consistency", consistency[order(consistency$check, consistency$hhid), ])

# ---- 7. GPS: interviews far from the sampled village (completed interviews, haversine distance)
gps <- merge(complete[, c(id_cols, "gps_latitude", "gps_longitude")],
             preload[, c("hhid", "vill_lat", "vill_lon")], by = "hhid")
rad <- pi / 180
a <- sin((gps$gps_latitude - gps$vill_lat) * rad / 2)^2 +
     cos(gps$vill_lat * rad) * cos(gps$gps_latitude * rad) * sin((gps$gps_longitude - gps$vill_lon) * rad / 2)^2
gps$km <- 2 * 6371 * asin(sqrt(a))
gps <- gps[!is.na(gps$km) & gps$km > th[["gps_max_km"]], c(id_cols, "km")]
save_check("gps", gps[order(gps$hhid), ])
