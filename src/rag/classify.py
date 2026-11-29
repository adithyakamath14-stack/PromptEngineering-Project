"""Day 21: formulation classification (SRS FR-C1..C4). Fixed decision rules, no LLM.

Every statement shown to the user is a `Rule`: our plain-English sentence, plus the document, PDF page and a
short verbatim quote it rests on. A rule is used only if its quote is found in a chunk of that page (FR-C3);
otherwise it is `to_verify` and left out, and a category whose definition cannot be verified is not given.

    python -m src.rag.classify --check                       # verify every rule against chunks.jsonl
    python -m src.rag.classify use=treat route=no basis=fraction
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass

from src.ingestion.registry import document_notices
from src.rag.citations import citation_objects
from src.rag.prompt import DISCLAIMER

LEAD_CHARS = 60    # characters of context shown before the supporting quote
CANNOT = ("The category cannot be determined from these answers and the documents in this system. Check with the "
          "relevant licensing authority or a qualified regulatory professional.")


@dataclass(frozen=True)
class Rule:
    text: str
    doc_id: str
    page: int
    quote: str


R = {
    # ---- classical (generic) ASU medicine ----
    "asu_def": Rule(
        "The Act defines an Ayurvedic, Siddha or Unani drug as a medicine manufactured exclusively in accordance with "
        "the formulae described in the authoritative books specified in the First Schedule.", "AYUSH-001", 7,
        "exclusively in accordance with the formulae described in, the authoritative books of"),
    "asu_licence_apply": Rule(
        "The application for a licence to manufacture such a drug for sale is made in Form 24D to the licensing "
        "authority.", "AYUSH-002", 168, "as defined under clause (a) of section 3 of the Act, in Form 24D"),
    "asu_licence_form": Rule(
        "The manufacturing licence is issued in Form 25D, subject to the conditions of rule 157.", "AYUSH-002", 170,
        "licence to manufacture for sale of any Ayurvedic, Siddha or Unani drags shall be issued in Form 25D"),
    "ev_as_text": Rule(
        "Rule 158B table, formulation used as in the books: safety study not required, published literature required, "
        "proof of effectiveness not required.", "AYUSH-002", 179,
        "as referred in 3(a) As per text As per text Not Required Required Not Required"),
    "ev_new_form": Rule(
        "Rule 158B table, change in dosage form of a classical drug: safety study not required, published literature "
        "required, proof of effectiveness not required.", "AYUSH-002", 179,
        "Any change in dosage form of Ayurveda, Siddha and Unani drugs"),
    "ev_new_use": Rule(
        "Rule 158B table, classical drug used for a new indication: safety study not required, published literature "
        "if required, proof of effectiveness required.", "AYUSH-002", 179,
        "to be used for new indication As per text New Not Required If Required Required"),
    # ---- patent or proprietary ASU medicine ----
    "pp_def": Rule(
        "A patent or proprietary Ayurvedic, Siddha or Unani medicine is a formulation containing only ingredients "
        "mentioned in the formulae of the authoritative books of the First Schedule.", "AYUSH-001", 8,
        "all formulations containing only such ingredients mentioned in the formulae described in the authoritative"),
    "pp_excludes": Rule(
        "That definition excludes medicines given by the parenteral route and formulations that are themselves "
        "included in the authoritative books.", "AYUSH-001", 8,
        "does not include a medicine which is administered by parenteral route"),
    "pp_licence_apply": Rule(
        "The application for a manufacturing licence for a patent or proprietary medicine is made in Form 24D to the "
        "licensing authority.", "AYUSH-002", 168, "sub-clause (i) of clause (h) of section 3 of the Act, in Form 24D"),
    "pp_evidence": Rule(
        "Rule 158B table, patent or proprietary medicine: textual rationale for the indication, safety study not "
        "required, published literature on the ingredients, and a pilot study as per the relevant protocol.",
        "AYUSH-002", 180, "Patent or Proprietary medicine As per text Textual rationale Not Required Of Ingredients"),
    "pp_evidence_e1": Rule(
        "Rule 158B table, drug containing any ingredient of Schedule E(1): safety study, published literature and "
        "proof of effectiveness are required.", "AYUSH-002", 180,
        "drug with any of the ingredients of Schedule E(l)"),
    "balya_def": Rule(
        "Rule 158B counts health-promoting (Balya / Poshak) formulations with ingredients from the First Schedule "
        "books, recommended for promotional and preventive health, under patent or proprietary medicine.",
        "AYUSH-002", 178, "recommended for promotional and preventive health"),
    "balya_evidence": Rule(
        "For Balya and Poshak medicines the applicant submits the textual reference of the ingredients and conducts "
        "safety studies if the product contains a Schedule E(1) ingredient; for textual indications no safety and "
        "effectiveness study is required.", "AYUSH-002", 180,
        "Conduct safety studies in case the product contains of any of the ingredients"),
    "saundarya_def": Rule(
        "Rule 158B counts Saundarya Prasadak formulations with ingredients from the First Schedule books, recommended "
        "for oral, skin, hair and body care, under patent or proprietary medicine.", "AYUSH-002", 178,
        "recommended for oral, skin, hair and body care"),
    "saundarya_evidence": Rule(
        "For Saundarya Prasadak the applicant submits the textual reference of the ingredients and conducts safety "
        "studies if the formulation contains a Schedule E(1) ingredient.", "AYUSH-002", 180,
        "Conduct safety studies, in case the formulation contains of any of the ingredients"),
    "ghana_def": Rule(
        "Rule 158B lists Aushadh Ghana, a dry or wet extract of a plant mentioned in the First Schedule books "
        "(including aqueous or hydro-alcoholic extracts), under patent or proprietary medicine.", "AYUSH-002", 179,
        "extract obtained from plant mentioned in books of First Schedule"),
    "ghana_evidence": Rule(
        "The evidence needed for an Aushadh Ghana depends on the extract (aqueous, hydro-alcoholic or other) and on "
        "whether the indication is new; see the table in Rule 158B.", "AYUSH-002", 181,
        "Other than Hydro/Hydro-Alcohol As specified As specified Required"),
    # ---- phytopharmaceutical and new drugs ----
    "phyto_def": Rule(
        "A phytopharmaceutical drug is a purified and standardised fraction of an extract of a medicinal plant or its "
        "part, with a defined minimum of four bio-active or phytochemical compounds assessed qualitatively and "
        "quantitatively.", "DRG-001", 6,
        "defined minimum four bio-active or phytochemical compounds of an extract of a medicinal plant"),
    "phyto_route": Rule(
        "The definition does not include a drug given by the parenteral route.", "DRG-001", 6,
        "does not include drug administered through parenteral route"),
    "ndct_scope": Rule(
        "The New Drugs and Clinical Trials Rules, 2019 apply to all new drugs and investigational new drugs for human "
        "use.", "DRG-001", 2, "apply to all new drugs, investigational new drugs for human use"),
    "newdrug_def": Rule(
        "\"New drug\" includes a drug, including a phytopharmaceutical drug, that has not been used in India to any "
        "significant extent under the Act and rules and has not been approved as safe and effective for its claims by "
        "the Central Licencing Authority (the definition lists further cases).", "DRG-001", 5,
        "which has not been used in the country to any significant extent"),
    "phyto_apply": Rule(
        "A person who intends to market a phytopharmaceutical drug applies in Form CT-18 to the Central Licencing "
        "Authority with the data in Table 4 of the Second Schedule.", "DRG-001", 65,
        "market phytopharmaceutical drugs shall make an application in CT-18"),
    "newdrug_apply": Rule(
        "A person who intends to manufacture a new drug for sale applies to the Central Licencing Authority for "
        "permission in Form CT-21.", "DRG-001", 69,
        "application for grant of permission to the Central Licencing Authority in Form CT-21"),
    # ---- Ayurveda Aahara ----
    "food_def": Rule(
        "Ayurveda Aahara is food prepared according to the recipes, ingredients or processes described in the "
        "authoritative books listed in Schedule A, including products with other botanical ingredients in line with "
        "that concept.", "FOOD-001", 15,
        "food prepared in accordance with the recipes or ingredients or processes"),
    "food_excludes": Rule(
        "It does not include Ayurvedic drugs or proprietary medicines, cosmetics, narcotic or psychotropic "
        "substances, Schedule E-1 herbs, metal-based medicines, bhasma, pishti or other ingredients the Food Authority "
        "notifies.", "FOOD-001", 15, "does not include Ayurvedic drugs or proprietary Ayurvedic medicines"),
    "food_categories": Rule(
        "It must be formulated according to the categories and requirements in Schedule B.", "FOOD-001", 15,
        "formulate Ayurveda Aahara in accordance with the categories and requirements specified in Schedule B"),
    "food_no_additions": Rule(
        "Vitamins, minerals and amino acids may not be added.", "FOOD-001", 16,
        "No person shall add vitamins, minerals and amino acids to Ayurveda Aahara"),
    "food_no_claims": Rule(
        "Labelling and advertising may not claim that it prevents, treats or cures a human disease.", "FOOD-001", 16,
        "has the property of preventing, treating or curing a human disease"),
    "food_infants": Rule(
        "It may not be made or sold for infants up to twenty-four months of age.", "FOOD-001", 16,
        "intended for administration to infants up to the age of twenty-four months"),
    # ---- cosmetics ----
    "cos_def": Rule(
        "A cosmetic is an article intended to be applied to the human body for cleansing, beautifying, promoting "
        "attractiveness or altering appearance, including components of cosmetics.", "AYUSH-001", 7,
        "intended to be rubbed, poured, sprinkled or sprayed on"),
    "cos_licence": Rule(
        "A person who intends to manufacture cosmetics applies to the State Licensing Authority for a licence "
        "(Form COS-5; Form COS-6 for a loan licence).", "COS-001", 15,
        "to manufacture for sale or for distribution to the state Licensing Authority"),
    "cos_new": Rule(
        "A new cosmetic needs prior permission from the Central Licensing Authority before the State licence.",
        "COS-001", 15, "In case of a new cosmetic, the applicant shall obtain prior permission"),
    # ---- intellectual property ----
    "ip_tk": Rule(
        "Under section 3(p) of the Patents Act, an invention that is in effect traditional knowledge, or an "
        "aggregation or duplication of known properties of traditionally known components, is not patentable.",
        "IP-001", 12, "an invention which, in effect, is traditional knowledge"),
    "ip_admixture": Rule(
        "A substance obtained by mere admixture that only adds up the properties of its components is not an "
        "invention (section 3(e)).", "IP-001", 12, "a substance obtained by a mere admixture resulting only in"),
    "ip_source": Rule(
        "A patent specification must disclose the source and geographical origin of biological material used in the "
        "invention.", "IP-001", 15, "disclose the source and geographical origin of the biological material"),
    "ip_trademark": Rule(
        "A person claiming to be the proprietor of a brand name or mark used or proposed to be used may apply to the "
        "Registrar to register it.", "IP-004", 17,
        "claiming to be the proprietor of a trade mark used or proposed to be used"),
    # ---- access and benefit sharing ----
    "abs_foreign": Rule(
        "Non-citizens, non-resident Indians and foreign or foreign-controlled bodies need prior approval of the "
        "National Biodiversity Authority to obtain Indian biological resources or associated knowledge for research "
        "or commercial use.", "BD-001", 8,
        "without previous approval of the National Biodiversity Authority, obtain any biological resource"),
    "abs_indian": Rule(
        "Others give prior intimation to the State Biodiversity Board before accessing a biological resource for "
        "commercial utilisation.", "BD-001", 9,
        "for commercial utilisation, without giving prior intimation to the"),
    "abs_exempt": Rule(
        "That intimation duty does not apply to codified traditional knowledge, cultivated medicinal plants and their "
        "products, local people and communities, or vaids, hakims and registered AYUSH practitioners practising for "
        "sustenance and livelihood.", "BD-001", 9,
        "shall not apply to the codified traditional knowledge, cultivated medicinal plants"),
    "abs_ip": Rule(
        "Before an intellectual property right is granted for an invention based on an Indian biological resource, "
        "persons in the first group need the Authority's prior approval and others covered by section 7 must register "
        "with it (and obtain approval at commercialisation).", "BD-001", 9,
        "shall register with the National Biodiversity Authority before grant of such intellectual property rights"),
}

ABS = ["abs_foreign", "abs_indian", "abs_exempt", "abs_ip"]
IP_MEDICINE = ["ip_tk", "ip_admixture", "ip_source", "ip_trademark"]


def opt(value: str, label: str) -> dict:
    return {"id": value, "label": label}


YES_NO = [opt("yes", "Yes"), opt("no", "No"), opt("unsure", "Not sure")]

QUESTIONS = {
    "use": {"text": "What is the product mainly meant for?", "help": "", "options": [
        opt("treat", "To diagnose, treat, relieve or prevent a disease"),
        opt("health", "To promote health, strength or preventive health"),
        opt("food", "To be eaten as food or as a diet for a health need"),
        opt("beauty", "To clean or beautify skin, hair, mouth or body"),
        opt("unsure", "Not sure")]},
    "route": {"text": "Is it given by injection or another parenteral route?", "help": "", "options": YES_NO},
    "basis": {"text": "How does the formula relate to the authoritative books?",
              "help": "The books listed in the First Schedule of the Drugs and Cosmetics Act, 1940.", "options": [
                  opt("exact", "Made exactly to a formula described in those books"),
                  opt("ingredients", "A different formula, but every ingredient appears in formulae in those books"),
                  opt("extract", "A simple dry or wet extract of a plant mentioned in those books"),
                  opt("fraction", "A purified, standardised plant fraction with at least four measured compounds"),
                  opt("other", "It has an ingredient that is not in those books, or a new substance"),
                  opt("unsure", "Not sure")]},
    "change": {"text": "Do you change anything from the book formulation?", "help": "", "options": [
        opt("as_text", "No: same dosage form and same use"),
        opt("new_form", "A different dosage form"),
        opt("new_use", "A new indication (use)"),
        opt("unsure", "Not sure")]},
    "schedule_e1": {"text": "Does it contain any ingredient listed in Schedule E(1) of the Drugs and Cosmetics "
                            "Rules?", "help": "Schedule E(1) lists poisonous substances.", "options": YES_NO},
    "food_basis": {"text": "Is it prepared following recipes, ingredients or processes in the books listed in "
                           "Schedule A of the Ayurveda Aahara Regulations?", "help": "", "options": YES_NO},
    "food_excluded": {"text": "Does it contain bhasma, pishti, metal-based medicine, a Schedule E-1 herb or a "
                              "narcotic or psychotropic substance, or is it really a medicine or cosmetic?",
                      "help": "", "options": YES_NO},
    "cos_basis": {"text": "Is it an Ayurveda, Siddha or Unani formulation whose ingredients are all from the books "
                          "in the First Schedule?", "help": "", "options": YES_NO},
}

CATEGORIES = {
    "classical_asu": "Classical (generic) Ayurveda, Siddha or Unani medicine",
    "patent_proprietary": "Patent or proprietary Ayurveda, Siddha or Unani medicine",
    "new_drug": "New or non-classical drug (needs an expert check)",
    "phytopharmaceutical": "Phytopharmaceutical drug",
    "ayurveda_aahara": "Ayurveda Aahara (food)",
    "cosmetic": "Cosmetic",
}


@dataclass
class Outcome:
    category: str | None = None          # None => cannot determine
    definition: tuple = ()
    requirements: tuple = ()
    ip: tuple = ()
    reason: str = ""


class NeedAnswer(Exception):
    def __init__(self, question: str):
        super().__init__(question)
        self.question = question


def decide(answers: dict[str, str]) -> Outcome:
    """Walk the question tree. Raises NeedAnswer for the next question that is still open."""
    def ask(q: str) -> str:
        if q not in answers:
            raise NeedAnswer(q)
        return answers[q]

    def cannot(reason: str) -> Outcome:
        return Outcome(reason=reason)

    use = ask("use")
    if use == "unsure":
        return cannot("The intended use decides which law applies, so it has to be known first.")
    if use == "food":
        basis = ask("food_basis")
        if basis != "yes":
            return cannot("It is not shown to meet the Ayurveda Aahara definition. Rules for other food categories "
                          "(for example nutraceuticals) are not in this system.")
        if ask("food_excluded") != "no":
            return cannot("The Ayurveda Aahara definition excludes some ingredients and product types, and this "
                          "product may be one of them.")
        return Outcome("ayurveda_aahara", ("food_def", "food_excludes"),
                       ("food_categories", "food_no_additions", "food_no_claims", "food_infants"),
                       ("ip_tk", "ip_trademark"))
    if use == "beauty":
        basis = ask("cos_basis")
        if basis == "unsure":
            return cannot("Whether all ingredients come from the First Schedule books decides which licence route "
                          "applies.")
        if basis == "yes":
            return Outcome("patent_proprietary", ("saundarya_def",), ("pp_licence_apply", "saundarya_evidence"),
                           tuple(IP_MEDICINE))
        return Outcome("cosmetic", ("cos_def",), ("cos_licence", "cos_new"), ("ip_tk", "ip_trademark"))

    route = ask("route")
    if route == "unsure":
        return cannot("The route of administration decides which definitions can apply.")
    basis = ask("basis")
    if basis == "unsure":
        return cannot("How the formula relates to the authoritative books decides the category.")
    if use == "health" and (route == "yes" or basis in ("fraction", "other")):
        return cannot("The new-drug and phytopharmaceutical definitions in this system are about disease. A "
                      "health-promotion product of this kind may fall under other rules, for example food rules "
                      "that are not in this system.")
    if route == "yes":
        if basis == "exact":
            return cannot("An injectable form of a book formulation is not settled by the definitions in this system.")
        return Outcome("new_drug", ("pp_excludes", "phyto_route", "newdrug_def"), ("ndct_scope", "newdrug_apply"),
                       tuple(IP_MEDICINE))
    if basis == "exact":
        change = ask("change")
        evidence = {"as_text": ("ev_as_text",), "new_form": ("ev_new_form",), "new_use": ("ev_new_use",)}
        return Outcome("classical_asu", ("asu_def",),
                       ("asu_licence_apply", "asu_licence_form", *evidence.get(change, ())), tuple(IP_MEDICINE))
    if basis == "extract":
        return Outcome("patent_proprietary", ("ghana_def",), ("pp_licence_apply", "ghana_evidence"),
                       tuple(IP_MEDICINE))
    if basis == "ingredients":
        e1 = ask("schedule_e1")
        if use == "health":
            return Outcome("patent_proprietary", ("balya_def", "pp_def"), ("pp_licence_apply", "balya_evidence"),
                           tuple(IP_MEDICINE))
        evidence = {"yes": ("pp_evidence_e1",), "no": ("pp_evidence",)}.get(e1, ("pp_evidence", "pp_evidence_e1"))
        return Outcome("patent_proprietary", ("pp_def", "pp_excludes"), ("pp_licence_apply", *evidence),
                       tuple(IP_MEDICINE))
    if basis == "fraction":
        return Outcome("phytopharmaceutical", ("phyto_def", "phyto_route"),
                       ("newdrug_def", "ndct_scope", "phyto_apply"), tuple(IP_MEDICINE))
    return Outcome("new_drug", ("asu_def", "pp_def", "newdrug_def"), ("ndct_scope", "newdrug_apply"),
                   tuple(IP_MEDICINE))


def passage_around(chunk: dict, quote: str) -> dict:
    """The chunk with its text starting shortly before the quote, so the source panel shows the supporting
    sentence rather than whatever the chunk begins with."""
    text = " ".join(chunk["text"].split())
    at = normalise(text).find(normalise(quote))
    if at <= LEAD_CHARS:
        return {**chunk, "text": text}
    start = text.rfind(" ", 0, at - LEAD_CHARS) + 1
    return {**chunk, "text": "… " + text[start:]}


def normalise(text: str) -> str:
    text = text.translate(str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'"}))
    return re.sub(r"\s+", " ", text).strip().lower()


def verify_rules(chunks: list[dict], rules: dict[str, Rule] = R) -> dict[str, dict]:
    """rule id -> the chunk that contains its quote on its page. Rules without one are to_verify (FR-C3)."""
    by_page: dict[tuple[str, int], list[dict]] = {}
    for c in chunks:
        by_page.setdefault((c.get("doc_id"), c.get("page")), []).append(c)
    found = {}
    for rule_id, rule in rules.items():
        wanted = normalise(rule.quote)
        hit = next((c for c in by_page.get((rule.doc_id, rule.page), []) if wanted in normalise(c["text"])), None)
        if hit is not None:
            found[rule_id] = hit
    return found


def check_answers(answers: dict) -> dict[str, str]:
    for key, value in answers.items():
        if key not in QUESTIONS:
            raise ValueError(f"unknown question {key!r}")
        allowed = [o["id"] for o in QUESTIONS[key]["options"]]
        if value not in allowed:
            raise ValueError(f"answer to {key!r} must be one of {allowed}")
    return dict(answers)


def classify(answers: dict, verified: dict[str, dict]) -> dict:
    """The /classify response (SRS section 6). `verified` comes from verify_rules()."""
    answers = check_answers(answers)
    base = {"next_question": None, "category": None, "statements": [], "citations": [], "notices": [],
            "reason": "", "disclaimer": DISCLAIMER}
    try:
        outcome = decide(answers)
    except NeedAnswer as need:
        return {**base, "status": "need_more", "next_question": {"id": need.question, **QUESTIONS[need.question]}}
    if outcome.category is None:
        return {**base, "status": "cannot_determine", "reason": f"{outcome.reason} {CANNOT}"}
    if not all(r in verified for r in outcome.definition):
        return {**base, "status": "cannot_determine",
                "reason": f"The source text for this category could not be verified in the current index. {CANNOT}"}

    statements, cited, chunks = [], [], []
    sections = (("definition", outcome.definition), ("requirements", outcome.requirements), ("ip", outcome.ip),
                ("abs", tuple(ABS)))
    for topic, ids in sections:
        for rule_id in ids:
            if rule_id not in verified:
                continue                                   # to_verify: never shown
            rule = R[rule_id]
            statements.append({"topic": topic, "text": rule.text, "doc_id": rule.doc_id, "page": rule.page})
            key = (rule.doc_id, rule.page)
            if key not in cited:
                cited.append(key)
                chunks.append(passage_around(verified[rule_id], rule.quote))
    notices = document_notices()
    docs = dict.fromkeys(d for d, _ in cited)
    return {**base, "status": "classified",
            "category": {"id": outcome.category, "label": CATEGORIES[outcome.category]}, "statements": statements,
            "citations": citation_objects(cited, chunks), "notices": [notices[d] for d in docs if d in notices]}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Classify a product from answers such as use=treat basis=exact")
    ap.add_argument("answers", nargs="*", help="question=answer pairs")
    ap.add_argument("--check", action="store_true", help="verify every rule against the indexed text")
    args = ap.parse_args(argv)
    from src.retrieval.corpus import load_chunks
    try:
        verified = verify_rules(load_chunks())
    except (FileNotFoundError, ValueError) as e:
        print(e, file=sys.stderr)
        return 1
    if args.check:
        missing = [k for k in R if k not in verified]
        for k in missing:
            print(f"to_verify  {k}: {R[k].doc_id} p.{R[k].page}  {R[k].quote!r}")
        print(f"{len(R) - len(missing)}/{len(R)} rules verified")
        return 1 if missing else 0
    try:
        out = classify(dict(a.split("=", 1) for a in args.answers), verified)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if out["status"] == "need_more":
        q = out["next_question"]
        print(f"Next question ({q['id']}): {q['text']}")
        for o in q["options"]:
            print(f"  {q['id']}={o['id']}: {o['label']}")
        return 0
    print(out["category"]["label"] if out["category"] else f"Cannot determine: {out['reason']}")
    for s in out["statements"]:
        print(f"  [{s['topic']}] {s['text']} [{s['doc_id']} p.{s['page']}]")
    for n in out["notices"]:
        print(f"  Status note: {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
