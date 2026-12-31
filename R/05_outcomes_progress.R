# 05_outcomes_progress.R: visit outcomes, response rates and progress against the sample
#   eligible      = complete + partial + refused + non-contact (vacant and moved households are not eligible)
#   response rate = complete / eligible
#   refusal rate  = refused / eligible
#   contact rate  = (complete + partial + refused) / eligible
# These follow the AAPOR Standard Definitions for in-person household surveys, simplified.

visits <- data.frame(enum_id    = survey$enum_id,
                     visits     = 1L,
                     complete   = as.integer(survey$visit_outcome == 1),
                     partial    = as.integer(survey$visit_outcome == 2),
                     refused    = as.integer(survey$visit_outcome == 3),
                     noncontact = as.integer(survey$visit_outcome %in% 4:5),
                     ineligible = as.integer(survey$visit_outcome %in% 6:7))
counts <- c("visits", "complete", "partial", "refused", "noncontact", "ineligible")
rates <- rbind(data.frame(enum_id = 0, t(colSums(visits[counts]))),
               aggregate(visits[counts], by = visits["enum_id"], FUN = sum))
eligible <- with(rates, complete + partial + refused + noncontact)
rates$response_rate <- rates$complete / eligible
rates$refusal_rate  <- rates$refused / eligible
rates$contact_rate  <- (rates$complete + rates$partial + rates$refused) / eligible
save_check("outcome_rates", rates[order(rates$enum_id), ])

# ---- progress against the sample list, by village
best <- aggregate(list(complete = as.integer(survey$visit_outcome == 1)), by = list(hhid = survey$hhid), FUN = max)
hh <- merge(preload[, c("hhid", "village")], best, by = "hhid", all.x = TRUE)
hh$visited  <- as.integer(!is.na(hh$complete))
hh$complete <- ifelse(is.na(hh$complete), 0L, hh$complete)
progress <- data.frame(village = sort(unique(hh$village)))
progress$sample   <- as.vector(table(hh$village)[progress$village])
progress$visited  <- as.vector(tapply(hh$visited, hh$village, sum)[progress$village])
progress$complete <- as.vector(tapply(hh$complete, hh$village, sum)[progress$village])
progress$pending  <- progress$sample - progress$visited
progress$pct_complete <- 100 * progress$complete / progress$sample
save_check("progress", progress)
