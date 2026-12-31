"""Build the SurveyCTO XLSForms (household survey and back-check) from the specs below.

Keeping the form as Python lists makes every change reviewable in a git diff; the .xlsx files are what
you upload to SurveyCTO. Run from the repository root:  python form/build_forms.py
"""
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font

HERE = Path(__file__).resolve().parent
LANGS = ["English", "Luganda", "French"]
SURVEY_COLS = (["type", "name"] + [f"label:{l}" for l in LANGS] +
               ["required", "relevance", "constraint", "constraint message:English", "calculation",
                "appearance", "repeat_count"])


def q(type_, name, en="", lg="", fr="", **kw):
    """One survey row. Labels in English, Luganda, French; other columns as keyword arguments."""
    row = {"type": type_, "name": name, "label:English": en, "label:Luganda": lg, "label:French": fr}
    for k, v in kw.items():
        row[k.replace("_msg", " message:English").replace("_", " ") if k.endswith("_msg") else k] = v
    return row


def c(list_name, value, en, lg, fr):
    return {"list_name": list_name, "name": value, "label:English": en, "label:Luganda": lg, "label:French": fr}


# ------------------------------------------------------------------ household survey
SURVEY = [
    q("start", "starttime"),
    q("end", "endtime"),
    q("deviceid", "deviceid"),
    q("text audit", "text_audit", appearance="p=100"),
    q("calculate", "duration", calculation="duration()"),

    q("select_one enumerators", "enum_id", "Enumerator", "Omubuuzi", "Enquêteur", required="yes"),
    q("integer", "hhid", "Household ID (from the sample list)", "Ennamba y'amaka (okuva ku lukalala)",
      "Identifiant du ménage (liste d'échantillon)", required="yes",
      constraint=". >= 1001 and . <= 1999", constraint_msg="Household IDs run from 1001 to 1999."),
    q("calculate", "hh_head_pre", calculation="pulldata('hh_preload', 'head_name', 'hhid', ${hhid})"),
    q("calculate", "village_pre", calculation="pulldata('hh_preload', 'village', 'hhid', ${hhid})"),
    q("select_one yesno", "confirm_hh",
      "Is this the household of ${hh_head_pre} in ${village_pre}?",
      "Gano ge maka ga ${hh_head_pre} e ${village_pre}?",
      "S'agit-il du ménage de ${hh_head_pre} à ${village_pre} ?", required="yes"),
    q("select_one contact", "contact", "Result of the visit", "Ebyavudde mu kukyala", "Résultat de la visite",
      required="yes", relevance="${confirm_hh} = 1"),
    q("select_one yesno", "consent",
      "Read the consent statement. Does the respondent agree to take part?",
      "Soma ebikwata ku kukkiriza. Omuddamu akkiriza okwetaba?",
      "Lisez la déclaration de consentement. Le répondant accepte-t-il de participer ?",
      required="yes", relevance="${contact} = 1"),

    q("begin group", "interview", "Interview", "Okubuuza", "Entretien", relevance="${consent} = 1"),
    q("integer", "resp_age", "How old are you?", "Olina emyaka emeka?", "Quel âge avez-vous ?",
      required="yes", constraint=". >= 18 and . <= 110", constraint_msg="Respondents must be 18 or older."),
    q("integer", "hhsize", "How many people live in this household?", "Abantu bameka ababeera mu maka gano?",
      "Combien de personnes vivent dans ce ménage ?", required="yes",
      constraint=". >= 1 and . <= 30", constraint_msg="Enter a number from 1 to 30."),
    q("begin repeat", "roster", "Household member", "Ow'omu maka", "Membre du ménage", repeat_count="${hhsize}"),
    q("text", "member_name", "First name", "Erinnya erisooka", "Prénom", required="yes"),
    q("select_one sex", "member_sex", "Sex of ${member_name}", "Ekikula kya ${member_name}",
      "Sexe de ${member_name}", required="yes"),
    q("integer", "member_age", "Age of ${member_name} in completed years", "Emyaka gya ${member_name}",
      "Âge de ${member_name} (années révolues)", required="yes", constraint=". >= 0 and . <= 110"),
    q("select_one rel", "member_rel", "Relationship of ${member_name} to the household head",
      "${member_name} akwatagana atya n'omukulu w'amaka?", "Lien de ${member_name} avec le chef de ménage",
      required="yes"),
    q("end repeat", "roster"),
    q("integer", "n_children_u5", "How many children under five live in this household?",
      "Abaana bameka abali wansi w'emyaka etaano ababeera mu maka gano?",
      "Combien d'enfants de moins de cinq ans vivent dans ce ménage ?", required="yes",
      constraint=". >= 0 and . <= ${hhsize}"),
    q("integer", "n_nets", "How many mosquito nets does this household have?",
      "Amaka gano galina obutimba bw'ensiri bumeka?", "Combien de moustiquaires ce ménage possède-t-il ?",
      required="yes", constraint=". >= 0 and . <= 20"),
    q("integer", "nets_slept", "How many people slept under a mosquito net last night?",
      "Abantu bameka abaasula mu katimba k'ensiri ekiro ekiyise?",
      "Combien de personnes ont dormi sous une moustiquaire la nuit dernière ?", required="yes",
      constraint=". >= 0 and . <= 30"),
    q("select_one yesno", "child_fever",
      "In the last two weeks, did any child under five in this household have a fever?",
      "Mu wiiki bbiri eziyise, waliwo omwana ali wansi w'emyaka etaano mu maka gano eyalina omusujja?",
      "Au cours des deux dernières semaines, un enfant de moins de cinq ans de ce ménage a-t-il eu de la fièvre ?",
      required="yes", relevance="${n_children_u5} > 0"),
    q("select_one yesno", "fever_tested", "Was the child tested for malaria?",
      "Omwana yakeberebwa omusujja gw'ensiri?", "L'enfant a-t-il été testé pour le paludisme ?",
      required="yes", relevance="${child_fever} = 1"),
    q("select_one care", "first_care", "Where was the child first taken for care?",
      "Omwana yasooka kutwalibwa wa okujjanjabibwa?", "Où l'enfant a-t-il été emmené en premier pour des soins ?",
      required="yes", relevance="${child_fever} = 1"),
    q("select_one yesno", "vht_visit", "Did a village health team member visit this household in the last month?",
      "Omusawo w'ekyalo (VHT) yakyalako mu maka gano mu mwezi oguwedde?",
      "Un agent de santé communautaire a-t-il visité ce ménage le mois dernier ?", required="yes"),
    q("select_one roof", "roof", "Main roof material (observe)", "Akasolya kakoleddwa mu ki? (laba)",
      "Matériau principal du toit (observer)", required="yes"),
    q("geopoint", "gps", "Record the location of the dwelling", "Wandiika ekifo ennyumba w'eri",
      "Enregistrez l'emplacement du logement", required="yes"),
    q("select_one yesno", "interview_done", "Did the respondent answer every section?",
      "Omuddamu yaddamu ebitundu byonna?", "Le répondant a-t-il répondu à toutes les sections ?", required="yes"),
    q("end group", "interview"),

    q("calculate", "visit_outcome",
      calculation="if(${confirm_hh} != 1, 6, if(${contact} != 1, ${contact}, "
                  "if(${consent} != 1, 3, if(${interview_done} = 1, 1, 2))))"),
    q("text", "comments", "Enumerator comments (optional)", "Ebirowoozo by'omubuuzi (si kya buwaze)",
      "Commentaires de l'enquêteur (facultatif)"),
]

CHOICES = (
    [c("yesno", 1, "Yes", "Yee", "Oui"), c("yesno", 0, "No", "Nedda", "Non")]
    + [c("enumerators", e, f"Enumerator {e}", f"Omubuuzi {e}", f"Enquêteur {e}") for e in range(101, 109)]
    + [c("contact", 1, "Respondent available", "Omuddamu weali", "Répondant disponible"),
       c("contact", 4, "Nobody at home", "Tewali muntu waka", "Personne à la maison"),
       c("contact", 5, "Respondent not available", "Omuddamu taliiwo", "Répondant indisponible"),
       c("contact", 6, "Dwelling vacant or not found", "Ennyumba nkalu oba tezuuliddwa",
         "Logement vide ou introuvable"),
       c("contact", 7, "Household has moved", "Amaka gasenguse", "Le ménage a déménagé")]
    + [c("sex", 1, "Male", "Musajja", "Homme"), c("sex", 2, "Female", "Mukazi", "Femme")]
    + [c("rel", 1, "Head", "Omukulu w'amaka", "Chef de ménage"),
       c("rel", 2, "Spouse", "Omwagalwa (mukyala oba bba)", "Conjoint(e)"),
       c("rel", 3, "Child", "Omwana", "Enfant"),
       c("rel", 4, "Other relative", "Owooluganda omulala", "Autre parent"),
       c("rel", 5, "Not related", "Si wa luganda", "Sans lien de parenté")]
    + [c("care", 1, "Village health team member", "Omusawo w'ekyalo (VHT)", "Agent de santé communautaire"),
       c("care", 2, "Health facility", "Eddwaliro", "Centre de santé"),
       c("care", 3, "Pharmacy or drug shop", "Edduuka ly'eddagala", "Pharmacie"),
       c("care", 4, "Traditional healer", "Omusawo w'ekinnansi", "Guérisseur traditionnel"),
       c("care", 5, "Nowhere", "Tewali we twagenda", "Nulle part")]
    + [c("roof", 1, "Iron sheets", "Amabaati", "Tôle"), c("roof", 2, "Grass or thatch", "Essubi", "Paille"),
       c("roof", 3, "Tiles", "Amategula", "Tuiles")]
)

# ------------------------------------------------------------------ back-check form (short re-interview)
BACKCHECK = [
    q("start", "starttime"),
    q("end", "endtime"),
    q("select_one backcheckers", "bc_id", "Back-checker", "Omukebezi", "Contrôleur", required="yes"),
    q("integer", "hhid", "Household ID", "Ennamba y'amaka", "Identifiant du ménage", required="yes",
      constraint=". >= 1001 and . <= 1999"),
    q("integer", "hhsize", "How many people live in this household?", "Abantu bameka ababeera mu maka gano?",
      "Combien de personnes vivent dans ce ménage ?", required="yes", constraint=". >= 1 and . <= 30"),
    q("select_one roof", "roof", "Main roof material (observe)", "Akasolya kakoleddwa mu ki? (laba)",
      "Matériau principal du toit (observer)", required="yes"),
    q("integer", "n_nets", "How many mosquito nets does this household have?",
      "Amaka gano galina obutimba bw'ensiri bumeka?", "Combien de moustiquaires ce ménage possède-t-il ?",
      required="yes", constraint=". >= 0 and . <= 20"),
    q("select_one yesno", "vht_visit", "Did a village health team member visit this household in the last month?",
      "Omusawo w'ekyalo (VHT) yakyalako mu maka gano mu mwezi oguwedde?",
      "Un agent de santé communautaire a-t-il visité ce ménage le mois dernier ?", required="yes"),
]
BC_CHOICES = ([ch for ch in CHOICES if ch["list_name"] in ("yesno", "roof")] +
              [c("backcheckers", b, f"Back-checker {b}", f"Omukebezi {b}", f"Contrôleur {b}") for b in (201, 202, 203)])


def write_form(path, survey, choices, title, form_id):
    wb = Workbook()
    ws = wb.active
    ws.title = "survey"
    ws.append(SURVEY_COLS)
    for row in survey:
        ws.append([row.get(col, "") for col in SURVEY_COLS])
    ch = wb.create_sheet("choices")
    ch_cols = ["list_name", "name"] + [f"label:{l}" for l in LANGS]
    ch.append(ch_cols)
    for row in choices:
        ch.append([row[col] for col in ch_cols])
    st = wb.create_sheet("settings")
    st.append(["form_title", "form_id", "version", "default_language"])
    st.append([title, form_id, datetime(2026, 11, 1).strftime("%y%m%d%H%M"), "English"])
    for sheet in (ws, ch, st):
        for cell in sheet[1]:
            cell.font = Font(bold=True)
    wb.save(path)


def write_codebook(path):
    """Markdown codebook: every survey field with its type, English label, skip logic and choices."""
    lists = {}
    for ch in CHOICES:
        lists.setdefault(ch["list_name"], []).append(f'{ch["name"]} = {ch["label:English"]}')
    lines = ["# Codebook: VHT household survey (demo)", "",
             "Generated from `form/build_forms.py`. Labels are shown in English; the form also has Luganda and French.",
             "", "| Field | Type | Question (English) | Asked when | Allowed values / choices |", "|---|---|---|---|---|"]
    for row in SURVEY:
        if row["type"] in ("begin group", "end group", "end repeat"):
            continue
        typ = row["type"]
        allowed = row.get("constraint", "")
        if typ.startswith("select_one "):
            allowed = "; ".join(lists[typ.split()[1]])
        if typ == "begin repeat":
            typ, allowed = "repeat group", f"repeated {row.get('repeat_count', '')} times"
        if typ == "calculate":
            allowed = f"`{row.get('calculation', '')}`"
        cells = [f"`{row['name']}`", typ, row.get("label:English", ""), row.get("relevance", ""), allowed]
        lines.append("| " + " | ".join(str(c).replace("|", "\\|") for c in cells) + " |")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    write_codebook(HERE.parent / "docs" / "codebook.md")
    write_form(HERE / "vht_household_survey.xlsx", SURVEY, CHOICES, "VHT household survey (demo)", "vht_hh_demo")
    write_form(HERE / "vht_backcheck.xlsx", BACKCHECK, BC_CHOICES, "VHT household survey back-check (demo)",
               "vht_hh_demo_bc")
    print("wrote form/vht_household_survey.xlsx, form/vht_backcheck.xlsx and docs/codebook.md")
