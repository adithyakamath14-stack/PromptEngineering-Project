# DRAFT — Hindi text for the account section of the privacy notice

**Needs review by a Hindi reader. Not in the live app.** This is a machine-written draft by Claude of the English
section in `backend/app/privacy.py` (`_account_section`). Until a reader approves it, the Hindi view of the notice
shows the English text, marked as pending.

**शीर्षक:** खाते

- खाता बनाना वैकल्पिक है। खाता पृष्ठ को छोड़कर सब कुछ इसके बिना काम करता है।
- खाता बनाने पर हम आपका ईमेल पता (छोटे अक्षरों में), आपके पासवर्ड का एकतरफ़ा हैश और खाता बनने की तारीख रखते हैं।
  इसके साथ और कुछ नहीं रखा जाता।
- इनका उपयोग केवल आपको साइन इन कराने के लिए होता है। आपके प्रश्न और उपयोग-रिकॉर्ड आपके खाते से नहीं जुड़े होते।
- साइन इन करने पर एक कुकी बनती है जो अधिकतम {session_days} दिन रहती है; सर्वर उसका केवल हैश रखता है। साइन आउट
  करने पर वह हट जाती है।
- खाता तब तक रहता है जब तक आप खाता पृष्ठ पर उसे न मिटाएँ। मिटाने से ईमेल पता, पासवर्ड का हैश और आपके साइन इन हट
  जाते हैं।
- इस प्रदर्शन में ईमेल की जाँच या पासवर्ड रीसेट की सुविधा नहीं है। ऐसा पासवर्ड रखें जो आप कहीं और उपयोग नहीं करते।
- अपने खाते के डेटा के बारे में प्रश्न: [privacy contact: to be confirmed by the team]

## To make it live after review

1. Put the approved Hindi in `backend/app/privacy.py` for `text["hi"]` (replace the English fallback).
2. Update `tests/test_auth.py::test_notice_mentions_accounts_only_when_they_are_on` and the check in
   `frontend/src/components/PrivacyPanel.jsx` that marks the section as English.
3. The notice version changes, so users are asked to accept again.

## Also pending: "Product description PDFs" section (FR-D)
The section added for PDF uploads (`UPLOAD_ITEMS` in `backend/app/privacy.py`) is shown in English inside the Hindi
notice. No Hindi draft has been written.
