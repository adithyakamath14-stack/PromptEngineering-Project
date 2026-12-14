"""Day 24 (FR-P1): the privacy notice, in English and Hindi, served by GET /privacy.

One source for the text so that the notice, the consent check and the audit settings cannot drift apart. `version`
is derived from the text: any change (including the retention period or the contact) asks users to accept again.

The statements about Google quote the Gemini API Additional Terms of Service (effective 23 March 2026) and its
abuse-monitoring page, read on 2026-11-29; the statements about the law cite the Digital Personal Data Protection
Act, 2023. Sources, quotes and open points: docs/PRIVACY.md. Change the text if the service tier changes.
The Hindi text was written for this project and has not been read by a Hindi speaker.
"""
from __future__ import annotations

import hashlib
import json

NOTICE_DATE = "2026-11-29"
ACCOUNT_HEADING = "Accounts"
UPLOAD_HEADING = "Product description PDFs"
UPLOAD_ITEMS = [
    "A PDF you upload on the \"Check a PDF\" page is read by this server to find points to check. It is not sent to "
    "Google or to any language model.",
    "The file and its text are not saved and not written to the usage record; the record notes only that a file was "
    "checked and which official pages were shown.",
    "A question you then choose to send from that page is a fixed sentence with no text from your file, and is handled "
    "like any other question.",
]
LINKS = [
    {"title": "Google: Gemini API Additional Terms of Service", "url": "https://ai.google.dev/gemini-api/terms"},
    {"title": "Google: Gemini API abuse monitoring",
     "url": "https://ai.google.dev/gemini-api/docs/usage-policies"},
]


def _english(days: int, contact: str, logging_on: bool) -> dict:
    kept = [
        f"A usage record of each request: time, type of request, the filters chosen, the document pages cited, whether "
        f"it was refused or failed, and the response time. It is deleted after {days} days.",
        "The usage record does not contain your name, your network (IP) address, product details or your question.",
        f"The text of your question is added to the record only if you tick the second box. Email addresses and long "
        f"numbers are masked; names are not. It is deleted after {days} days or when you delete it.",
    ] if logging_on else ["No usage record is written."]
    return {
        "title": "How your questions are handled",
        "sections": [
            {"heading": "What you send", "items": [
                "Your question, the filters you choose and any product details you add.",
                "Do not enter names, contact details, health information, or a formulation or invention that is not "
                "yet public.",
            ]},
            {"heading": "Who receives it", "items": [
                "This service searches official documents on its own server. To write an answer, or to translate "
                "Hindi, it sends your question, product details and the passages found to Google's Gemini service.",
                "It uses Google's free tier. Google's terms say it uses what is submitted, and the replies, to "
                "provide, improve and develop its products and machine learning technologies, and that human "
                "reviewers may read them. Google asks that no sensitive, confidential or personal information be "
                "submitted.",
                "Google says it keeps prompts and replies for 55 days to detect misuse. This app cannot delete what "
                "has been sent to Google.",
                "Your answers to the product classification and benefit-sharing questions are not sent to Google.",
            ]},
            {"heading": "What is kept here", "items": kept + [
                "Answers are held in the server's memory, to answer a repeated question faster, until it restarts.",
                "Your network address is held in memory for about a minute to limit the rate of requests.",
                "Your browser stores your choices and the reference numbers of any stored questions.",
            ]},
            {"heading": "Why", "items": [
                "To answer your question, to check that the service works and to find faults. Stored question text is "
                "used to improve the answers.",
            ]},
            {"heading": "Your choices and rights", "items": [
                "You can change your choices, delete the questions stored from this browser, or withdraw consent at "
                "any time with \"Privacy notice and choices\" at the bottom of the page. After withdrawal no further "
                "question is sent.",
                "The Digital Personal Data Protection Act, 2023 gives rights to information about your personal data, "
                "to its correction and erasure, to have grievances addressed and to nominate another person "
                "(sections 11 to 14). Its provisions take effect on dates set by government notification.",
                "A grievance is raised with the contact below first; after that you may complain to the Data "
                "Protection Board of India (section 13(3)).",
            ]},
            {"heading": "Contact", "items": [
                contact or "No contact person has been named yet. This is a student demonstration.",
            ]},
            {"heading": "Who may use this", "items": [
                "Only people aged 18 or over.",
                "It is not offered to users in the European Economic Area, Switzerland or the United Kingdom, because "
                "Google's terms require its paid service there.",
            ]},
        ],
        "consent": "I am 18 or older, and I agree that my questions and any product details are sent to Google's "
                   "Gemini service to produce answers.",
        "store": f"Also keep the text of my questions for up to {days} days to help improve this tool (optional).",
    }


def _hindi(days: int, contact: str, logging_on: bool) -> dict:
    kept = [
        f"हर अनुरोध का उपयोग-रिकॉर्ड: समय, अनुरोध का प्रकार, चुने गए फ़िल्टर, उद्धृत दस्तावेज़ पृष्ठ, अनुरोध अस्वीकार या विफल "
        f"हुआ या नहीं, और उत्तर में लगा समय। यह {days} दिन बाद मिटा दिया जाता है।",
        "उपयोग-रिकॉर्ड में आपका नाम, नेटवर्क (IP) पता, उत्पाद का विवरण या आपका प्रश्न नहीं होता।",
        f"आपके प्रश्न का पाठ रिकॉर्ड में तभी जुड़ता है जब आप दूसरे बॉक्स पर निशान लगाते हैं। ईमेल पते और लंबी संख्याएँ छिपा दी "
        f"जाती हैं; नाम नहीं छिपते। यह {days} दिन बाद, या आपके मिटाने पर, मिटा दिया जाता है।",
    ] if logging_on else ["कोई उपयोग-रिकॉर्ड नहीं लिखा जाता।"]
    return {
        "title": "आपके प्रश्नों के साथ क्या होता है",
        "sections": [
            {"heading": "आप क्या भेजते हैं", "items": [
                "आपका प्रश्न, आपके चुने हुए फ़िल्टर और आपका जोड़ा हुआ उत्पाद विवरण।",
                "नाम, संपर्क विवरण, स्वास्थ्य संबंधी जानकारी, या ऐसा नुस्खा या आविष्कार न लिखें जो अभी सार्वजनिक नहीं है।",
            ]},
            {"heading": "यह किसे मिलता है", "items": [
                "यह सेवा आधिकारिक दस्तावेज़ों में अपने सर्वर पर खोज करती है। उत्तर लिखने या हिंदी अनुवाद के लिए आपका प्रश्न, "
                "उत्पाद विवरण और मिले हुए अंश Google की Gemini सेवा को भेजे जाते हैं।",
                "यहाँ Google की निःशुल्क सेवा का उपयोग होता है। Google की शर्तों के अनुसार वह भेजी गई सामग्री और उत्तरों का उपयोग "
                "अपने उत्पाद और मशीन लर्निंग तकनीक उपलब्ध कराने, सुधारने और विकसित करने में करता है, और उसके समीक्षक इन्हें पढ़ "
                "सकते हैं। Google का कहना है कि कोई संवेदनशील, गोपनीय या निजी जानकारी न भेजी जाए।",
                "Google के अनुसार वह दुरुपयोग पकड़ने के लिए प्रश्न और उत्तर 55 दिन तक रखता है। Google को भेजी गई सामग्री यह ऐप "
                "नहीं मिटा सकता।",
                "उत्पाद वर्गीकरण और लाभ-साझेदारी के प्रश्नों के आपके उत्तर Google को नहीं भेजे जाते।",
            ]},
            {"heading": "यहाँ क्या रखा जाता है", "items": kept + [
                "दोहराए गए प्रश्न का जल्दी उत्तर देने के लिए उत्तर सर्वर की मेमोरी में उसके दोबारा चालू होने तक रहते हैं।",
                "अनुरोधों की गति सीमित करने के लिए आपका नेटवर्क पता लगभग एक मिनट तक मेमोरी में रहता है।",
                "आपका ब्राउज़र आपकी पसंद और सहेजे गए प्रश्नों के संदर्भ क्रमांक रखता है।",
            ]},
            {"heading": "क्यों", "items": [
                "आपके प्रश्न का उत्तर देने, सेवा की जाँच करने और खराबी ढूँढने के लिए। सहेजे गए प्रश्न का पाठ उत्तर सुधारने में "
                "काम आता है।",
            ]},
            {"heading": "आपकी पसंद और अधिकार", "items": [
                "पृष्ठ के नीचे \"Privacy notice and choices\" से आप कभी भी अपनी पसंद बदल सकते हैं, इस ब्राउज़र से सहेजे गए "
                "प्रश्न मिटा सकते हैं या सहमति वापस ले सकते हैं। सहमति वापस लेने के बाद कोई और प्रश्न नहीं भेजा जाता।",
                "Digital Personal Data Protection Act, 2023 आपको अपने निजी डेटा की जानकारी, उसमें सुधार और उसे मिटाने, शिकायत "
                "निवारण और किसी अन्य व्यक्ति को नामित करने के अधिकार देता है (धारा 11 से 14)। इसके प्रावधान सरकारी अधिसूचना में "
                "तय तिथियों से लागू होते हैं।",
                "शिकायत पहले नीचे दिए संपर्क से करें; उसके बाद आप Data Protection Board of India में शिकायत कर सकते हैं "
                "(धारा 13(3))।",
            ]},
            {"heading": "संपर्क", "items": [
                contact or "अभी कोई संपर्क व्यक्ति तय नहीं किया गया है। यह छात्रों का प्रदर्शन-प्रोजेक्ट है।",
            ]},
            {"heading": "कौन उपयोग कर सकता है", "items": [
                "केवल 18 वर्ष या उससे अधिक आयु के लोग।",
                "यह European Economic Area, स्विट्ज़रलैंड और यूनाइटेड किंगडम के उपयोगकर्ताओं के लिए नहीं है, क्योंकि Google की "
                "शर्तों के अनुसार वहाँ उसकी सशुल्क सेवा आवश्यक है।",
            ]},
        ],
        "consent": "मेरी आयु 18 वर्ष या अधिक है, और मैं सहमत हूँ कि उत्तर बनाने के लिए मेरे प्रश्न और उत्पाद विवरण Google की "
                   "Gemini सेवा को भेजे जाएँ।",
        "store": f"मेरे प्रश्नों का पाठ भी इस उपकरण को सुधारने के लिए अधिकतम {days} दिन तक रखें (वैकल्पिक)।",
    }


CONTACT_PENDING = "[privacy contact: to be confirmed by the team]"


def _account_section(session_days: int, contact: str) -> list[str]:
    """Shown only when accounts are switched on (FR-U4)."""
    return [
        "Accounts are optional. Everything except the account page works without one.",
        "If you create one we store your email address (in lower case), a one-way hash of your password and the "
        "date the account was created. Nothing else is stored with it.",
        "These are used only to sign you in. Your questions and the usage record are not linked to your account.",
        f"Signing in sets a cookie that lasts up to {session_days} days; the server keeps only a hash of it. "
        "Signing out removes it.",
        "The account is kept until you delete it on the Account page, which removes the email address, the "
        "password hash and your sign-ins.",
        "There is no email check and no password reset in this demonstration. Use a password you do not use "
        "elsewhere.",
        f"Questions about your account data: {contact or CONTACT_PENDING}",
    ]


def notice(retention_days: int, contact: str = "", logging_on: bool = True,
           account_days: int | None = None) -> dict:
    """The GET /privacy body (docs/SRS.md section 6). `account_days` is the session length when accounts are
    switched on, otherwise None and the notice does not mention accounts."""
    contact = contact.strip()
    text = {"en": _english(retention_days, contact, logging_on), "hi": _hindi(retention_days, contact, logging_on)}
    # No machine translation, as for the accounts section below.
    text["en"]["sections"].append({"heading": UPLOAD_HEADING, "items": UPLOAD_ITEMS})
    text["hi"]["sections"].append(
        {"heading": f"{UPLOAD_HEADING} (Hindi translation pending; English text)", "items": UPLOAD_ITEMS})
    if account_days is not None:
        items = _account_section(account_days, contact)
        text["en"]["sections"].append({"heading": ACCOUNT_HEADING, "items": items})
        # No machine translation: the English text is shown, marked, until a Hindi reader has checked a draft
        # (docs/TODO-hindi-privacy.md).
        text["hi"]["sections"].append(
            {"heading": f"{ACCOUNT_HEADING} (Hindi translation pending; English text)", "items": items})
    digest = hashlib.sha256(json.dumps(text, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:8]
    return {"version": f"{NOTICE_DATE}-{digest}", "retention_days": retention_days, "contact": contact,
            "links": LINKS, "text": text}
