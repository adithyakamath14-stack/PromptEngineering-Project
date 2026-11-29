"""Day 22: access-and-benefit-sharing checklist (SRS FR-H1). Fixed rules, no language model; see rules.py.

    python -m src.rag.abs_helper --check
    python -m src.rag.abs_helper who=indian purpose=commercial resource=wild
"""
from __future__ import annotations

from dataclasses import dataclass

from src.rag import rules as engine
from src.rag import trust
from src.rag.rules import NeedAnswer, Rule, opt

CANNOT = ("A checklist cannot be given from these answers and the documents in this system. Check with the National "
          "Biodiversity Authority, your State Biodiversity Board or a qualified professional.")

R = {
    # ---- the Act: who needs what ----
    "s3": Rule(
        "Non-citizens, non-resident Indians and foreign or foreign-controlled bodies need prior approval of the "
        "National Biodiversity Authority to obtain Indian biological resources or associated knowledge for research, "
        "commercial use, or bio-survey and bio-utilisation (section 3).", "BD-001", 8,
        "without previous approval of the National Biodiversity Authority, obtain any biological resource"),
    "s4": Rule(
        "Results of research on Indian biological resources or associated traditional knowledge may not be shared or "
        "transferred for money or otherwise to those persons without the Authority's prior written approval; the "
        "section has stated exceptions, including codified traditional knowledge for Indians (section 4).", "BD-001",
        8, "No person or entity shall share or transfer any result of the research on any biological resource"),
    "s7": Rule(
        "Persons not listed in section 3(2) give prior intimation to the State Biodiversity Board before accessing a "
        "biological resource and associated knowledge for commercial utilisation (section 7).", "BD-001", 9,
        "for commercial utilisation, without giving prior intimation to the"),
    "s7_exempt": Rule(
        "Section 7 does not apply to codified traditional knowledge, cultivated medicinal plants and their products, "
        "local people and communities of the area including growers and cultivators, or vaids, hakims and registered "
        "AYUSH practitioners practising for sustenance and livelihood.", "BD-001", 9,
        "shall not apply to the codified traditional knowledge, cultivated medicinal plants"),
    "s7_cert": Rule(
        "For cultivated medicinal plants the exemption is available only with a certificate of origin from the "
        "Biodiversity Management Committee.", "BD-001", 10,
        "the exemption under sub-section (1) shall be available only if a certificate of origin is obtained"),
    "s6_approval": Rule(
        "Persons listed in section 3(2) need the Authority's prior approval before an intellectual property right is "
        "granted for an invention based on research or information on an Indian biological resource or associated "
        "traditional knowledge (section 6(1)).", "BD-001", 9,
        "shall obtain prior approval of the National Biodiversity Authority before grant of such intellectual"),
    "s6_register": Rule(
        "Persons covered by section 7 register with the Authority before such an intellectual property right is "
        "granted (section 6(1A)).", "BD-001", 9,
        "shall register with the National Biodiversity Authority before grant of such intellectual property rights"),
    "s6_commercial": Rule(
        "Having obtained the right, they need the Authority's prior approval at the time of commercialisation "
        "(section 6(1B)).", "BD-001", 9,
        "shall obtain prior approval of the National Biodiversity Authority at the time of commercialisation"),
    "s6_pvp": Rule(
        "Section 6 does not apply to applications for rights under a law on protection of plant varieties.",
        "BD-001", 9,
        "shall not apply to any person making an application for any right under any law relating to protection of"),
    # ---- the Rules: forms ----
    "form1": Rule(
        "Access for research or bio-survey and bio-utilisation: apply on the Authority's web portal in Form 1.",
        "BD-002", 53, "shall make an application on the web portal of the Authority in Form 1"),
    "form2": Rule(
        "Access for commercial utilisation: apply on the Authority's web portal in Form 2.", "BD-002", 53,
        "for commercial utilisation shall make an application on the web portal of the Authority in Form 2"),
    "form3": Rule(
        "Sharing or transferring research results to persons in section 3(2): apply for prior approval in Form 3.",
        "BD-002", 55,
        "Form 3 for seeking prior approval of the Authority by any person for sharing or transferring the results"),
    "form7": Rule(
        "Approval before grant of an intellectual property right (section 3(2) persons): Form 7 on the web portal.",
        "BD-002", 55, "by applying on the web portal of the Authority in Form 7"),
    "form8": Rule(
        "Registration before grant of an intellectual property right (section 7 persons): Form 8 on the web portal.",
        "BD-002", 56, "shall register on the web portal of the Authority in Form 8"),
    "form9": Rule(
        "Approval at the time of commercialising the right (section 7 persons): Form 9 on the web portal.", "BD-002",
        56, "obtain prior approval by applying on the web portal of the Authority in Form 9"),
    "form_b": Rule(
        "The prior intimation is given on the web portal in Form B, with a fee of two thousand rupees for an "
        "individual and five thousand rupees for an entity, consenting to the mutually agreed terms.", "BD-003", 17,
        "give prior intimation to the Board or Council through a web portal in Form B along with the fee"),
    "form_b_time": Rule(
        "If the Board or Council does not respond within fifteen days, the intimation is deemed approved for one year.",
        "BD-003", 18, "it shall be deemed to have been approved for a period of one year"),
    "form_11a": Rule(
        "Apply to the Biodiversity Management Committee for the certificate of origin in Form 11A on the web portal "
        "(fee 200 rupees); this replaced the earlier procedure from 1 November 2025.", "BD-004", 4,
        "shall be made to the Biodiversity Management Committee along with the fee in Form 11A"),
    # ---- the Regulations: benefit sharing ----
    "share_s3_commercial": Rule(
        "Benefit sharing for commercial utilisation (section 3), by annual turnover, as a share of annual gross "
        "ex-factory sale price excluding taxes: up to 5 crore rupees nil; above 5 to 50 crore 0.2%; above 50 to 250 "
        "crore 0.4%; above 250 crore 0.6%. Higher rules apply to high-value or threatened resources.", "BD-003", 17,
        "Up to 5 crore Nil 2. Above 5 crore to 50 crore 0.2%"),
    "share_s7_commercial": Rule(
        "Benefit sharing for commercial utilisation, by annual turnover, as a share of annual gross ex-factory sale "
        "price excluding taxes: up to 5 crore rupees nil; above 5 to 50 crore 0.2%; above 50 to 250 crore 0.4%; above "
        "250 crore 0.6%. There are provisos for notified products and for high-value or threatened resources.",
        "BD-003", 18, "Up to 5 crore Nil 2. Above 5 crore to 50 crore 0.2%"),
    "annual_statement": Rule(
        "A person with annual turnover above one crore rupees files an annual statement of the biological resource "
        "consumed in Form A.", "BD-003", 18, "turnover of more than one crore rupees shall submit an annual statement"),
    "share_transfer": Rule(
        "For sharing or transferring research results, monetary or non-monetary benefit is agreed with the Authority; "
        "where money is received on the transfer, up to five percent of it is paid to the Authority.", "BD-003", 19,
        "the applicant shall pay to the Authority up to five percent. of the monetary consideration"),
    "share_ipr_s3": Rule(
        "Benefit sharing on commercialising the right (section 3 persons) is set case by case: up to one percent of "
        "ex-factory sale price if used by the applicant, or up to five percent of licence or assignment fees and "
        "royalty if licensed or assigned.", "BD-003", 19,
        "commercialisation of intellectual property rights by persons covered under section 3 of the Act"),
    "share_ipr_s7": Rule(
        "Benefit sharing on commercialising the right (section 7 persons) is set case by case in the same kind of "
        "ranges (up to one percent of ex-factory sale price, or up to five percent of fees and royalty), with a higher "
        "obligation where traditional knowledge is involved.", "BD-003", 19,
        "commercialisation of intellectual property rights by persons covered under section 7 of the Act"),
}


QUESTIONS = {
    "who": {"text": "Who is accessing or using the biological resource or knowledge?", "help": "", "options": [
        opt("indian", "An Indian citizen, or an Indian body that is not foreign-controlled"),
        opt("foreign", "A non-citizen, non-resident Indian, or a foreign or foreign-controlled body"),
        opt("practitioner", "A vaid, hakim, registered AYUSH practitioner practising for livelihood, or a local "
                            "community member or grower"),
        opt("unsure", "Not sure")]},
    "purpose": {"text": "What do you plan to do?", "help": "Run the checklist again for each activity.", "options": [
        opt("research", "Research, or bio-survey and bio-utilisation"),
        opt("commercial", "Commercial utilisation, for example making a product"),
        opt("ipr", "Apply for a patent or another intellectual property right"),
        opt("transfer", "Share or transfer research results to a foreign person or body"),
        opt("unsure", "Not sure")]},
    "resource": {"text": "What are you using?", "help": "", "options": [
        opt("wild", "A biological resource from India that is not cultivated, or knowledge about it"),
        opt("cultivated", "Cultivated medicinal plants or their products"),
        opt("codified", "Only codified traditional knowledge"),
        opt("unsure", "Not sure")]},
}


@dataclass
class Outcome:
    duty: tuple = ()
    form: tuple = ()
    benefit: tuple = ()
    reason: str = ""
    note: str = ""


def decide(answers: dict[str, str]) -> Outcome:
    """Walk the question tree. Raises NeedAnswer for the next question that is still open."""
    ask = engine.asker(answers)
    who = ask("who")
    if who == "unsure":
        return Outcome(reason="Which duties apply depends first on who you are under section 3(2).")
    purpose = ask("purpose")
    if purpose == "unsure":
        return Outcome(reason="The activity decides which approval, intimation or registration applies.")
    if purpose == "transfer":
        return Outcome(("s4",), ("form3",), ("share_transfer",))
    if who == "foreign":
        if purpose == "research":
            return Outcome(("s3",), ("form1",))
        if purpose == "commercial":
            return Outcome(("s3",), ("form2",), ("share_s3_commercial", "annual_statement"))
        return Outcome(("s6_approval", "s6_pvp"), ("form7",), ("share_ipr_s3",))
    if purpose == "research":
        return Outcome(("s3", "s7"), note="The section 3 approval is for the persons it lists, and the section 7 "
                       "intimation is for commercial utilisation. This checklist has no separate step for your "
                       "research; check whether another provision applies, for example before sharing results or "
                       "applying for a right.")
    if purpose == "ipr":
        note = ("You said you are in a group that section 7 exempts from prior intimation. Check with the Authority "
                "whether section 6 registration applies to you.") if who == "practitioner" else ""
        return Outcome(("s6_register", "s6_commercial", "s6_pvp"), ("form8", "form9"), ("share_ipr_s7",), note=note)
    if who == "practitioner":
        return Outcome(("s7_exempt", "s7_cert"), note="The exemption for practitioners covers those practising for "
                       "sustenance and livelihood; other commercial activity may fall under section 7.")
    resource = ask("resource")
    if resource == "unsure":
        return Outcome(reason="Whether the resource is cultivated, codified knowledge or other decides whether "
                              "section 7 applies.")
    if resource == "wild":
        return Outcome(("s7",), ("form_b", "form_b_time"), ("share_s7_commercial", "annual_statement"))
    if resource == "cultivated":
        return Outcome(("s7_exempt", "s7_cert"), ("form_11a",))
    return Outcome(("s7_exempt",))


def checklist(answers: dict, verified: dict[str, dict]) -> dict:
    """The /abs response (SRS section 6). `verified` comes from rules.verify_rules()."""
    answers = engine.check_answers(answers, QUESTIONS)
    try:
        outcome = decide(answers)
    except NeedAnswer as need:
        return engine.need_more(need.question, QUESTIONS)
    pointers = trust.links_for(("biodiversity_abs",))
    unverified = [r for r in outcome.duty if r not in verified]
    if not outcome.duty or unverified:
        reason = outcome.reason or "The source text for this step could not be verified in the current index."
        return engine.empty_reply("cannot_determine", reason=f"{reason} {CANNOT}",
                                  escalation=trust.escalation("cannot_determine"), pointers=pointers)
    return engine.cited_reply(
        "checklist", (("duty", outcome.duty), ("form", outcome.form), ("benefit", outcome.benefit)), R, verified,
        reason=outcome.note, pointers=pointers)


if __name__ == "__main__":
    import sys

    from src.rag.guided_cli import run
    sys.exit(run(R, QUESTIONS, checklist))
