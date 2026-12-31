# Codebook: VHT household survey (demo)

Generated from `form/build_forms.py`. Labels are shown in English; the form also has Luganda and French.

| Field | Type | Question (English) | Asked when | Allowed values / choices |
|---|---|---|---|---|
| `starttime` | start |  |  |  |
| `endtime` | end |  |  |  |
| `deviceid` | deviceid |  |  |  |
| `text_audit` | text audit |  |  |  |
| `duration` | calculate |  |  | `duration()` |
| `enum_id` | select_one enumerators | Enumerator |  | 101 = Enumerator 101; 102 = Enumerator 102; 103 = Enumerator 103; 104 = Enumerator 104; 105 = Enumerator 105; 106 = Enumerator 106; 107 = Enumerator 107; 108 = Enumerator 108 |
| `hhid` | integer | Household ID (from the sample list) |  | . >= 1001 and . <= 1999 |
| `hh_head_pre` | calculate |  |  | `pulldata('hh_preload', 'head_name', 'hhid', ${hhid})` |
| `village_pre` | calculate |  |  | `pulldata('hh_preload', 'village', 'hhid', ${hhid})` |
| `confirm_hh` | select_one yesno | Is this the household of ${hh_head_pre} in ${village_pre}? |  | 1 = Yes; 0 = No |
| `contact` | select_one contact | Result of the visit | ${confirm_hh} = 1 | 1 = Respondent available; 4 = Nobody at home; 5 = Respondent not available; 6 = Dwelling vacant or not found; 7 = Household has moved |
| `consent` | select_one yesno | Read the consent statement. Does the respondent agree to take part? | ${contact} = 1 | 1 = Yes; 0 = No |
| `resp_age` | integer | How old are you? |  | . >= 18 and . <= 110 |
| `hhsize` | integer | How many people live in this household? |  | . >= 1 and . <= 30 |
| `roster` | repeat group | Household member |  | repeated ${hhsize} times |
| `member_name` | text | First name |  |  |
| `member_sex` | select_one sex | Sex of ${member_name} |  | 1 = Male; 2 = Female |
| `member_age` | integer | Age of ${member_name} in completed years |  | . >= 0 and . <= 110 |
| `member_rel` | select_one rel | Relationship of ${member_name} to the household head |  | 1 = Head; 2 = Spouse; 3 = Child; 4 = Other relative; 5 = Not related |
| `n_children_u5` | integer | How many children under five live in this household? |  | . >= 0 and . <= ${hhsize} |
| `n_nets` | integer | How many mosquito nets does this household have? |  | . >= 0 and . <= 20 |
| `nets_slept` | integer | How many people slept under a mosquito net last night? |  | . >= 0 and . <= 30 |
| `child_fever` | select_one yesno | In the last two weeks, did any child under five in this household have a fever? | ${n_children_u5} > 0 | 1 = Yes; 0 = No |
| `fever_tested` | select_one yesno | Was the child tested for malaria? | ${child_fever} = 1 | 1 = Yes; 0 = No |
| `first_care` | select_one care | Where was the child first taken for care? | ${child_fever} = 1 | 1 = Village health team member; 2 = Health facility; 3 = Pharmacy or drug shop; 4 = Traditional healer; 5 = Nowhere |
| `vht_visit` | select_one yesno | Did a village health team member visit this household in the last month? |  | 1 = Yes; 0 = No |
| `roof` | select_one roof | Main roof material (observe) |  | 1 = Iron sheets; 2 = Grass or thatch; 3 = Tiles |
| `gps` | geopoint | Record the location of the dwelling |  |  |
| `interview_done` | select_one yesno | Did the respondent answer every section? |  | 1 = Yes; 0 = No |
| `visit_outcome` | calculate |  |  | `if(${confirm_hh} != 1, 6, if(${contact} != 1, ${contact}, if(${consent} != 1, 3, if(${interview_done} = 1, 1, 2))))` |
| `comments` | text | Enumerator comments (optional) |  |  |
