from app.domain.verdict import Finding, Verdict
from app.infra.llm.base import RenderedExplanation

_DISCLAIMER_BY_LANG: dict[str, str] = {
    "en": (
        "No known threat was detected in the checks performed. This is not a guarantee of safety."
    ),
    "hi": ("की गई जांच में कोई ज्ञात खतरा नहीं मिला। यह सुरक्षा की पूरी गारंटी नहीं है।"),
    "hinglish": (
        "Jo checks kiye gaye unme koi jaana-pehchana khatra nahi mila. "
        "Yeh safety ki poori guarantee nahi hai."
    ),
}

_VERDICT_DISCLAIMER_GENERAL: dict[str, str] = {
    "en": (
        "This assessment is based on automated pattern checks and is not legal or financial advice."
    ),
    "hi": "यह आकलन स्वचालित जांच पर आधारित है और कानूनी या वित्तीय सलाह नहीं है।",
    "hinglish": (
        "Yeh result automated pattern checks par based hai, legal ya financial advice nahi hai."
    ),
}

_HEADLINES: dict[str, dict[Verdict, str]] = {
    "en": {
        Verdict.HIGH_RISK: "High risk — strong signs of a known scam pattern",
        Verdict.LOOKS_SUSPICIOUS: "Looks suspicious — verify independently before acting",
        Verdict.NO_OBVIOUS_RED_FLAGS: "No obvious red flags found in text checks",
        Verdict.UNABLE_TO_DETERMINE: "Unable to determine — not enough clear information",
    },
    "hi": {
        Verdict.HIGH_RISK: "उच्च जोखिम — यह एक ज्ञात स्कैम पैटर्न जैसा दिखता है",
        Verdict.LOOKS_SUSPICIOUS: "संदिग्ध लगता है — कोई भी कदम उठाने से पहले अलग से जांचें",
        Verdict.NO_OBVIOUS_RED_FLAGS: "टेक्स्ट जांच में कोई स्पष्ट खतरे का संकेत नहीं मिला",
        Verdict.UNABLE_TO_DETERMINE: "निर्णय नहीं हो सका — पर्याप्त स्पष्ट जानकारी उपलब्ध नहीं है",
    },
    "hinglish": {
        Verdict.HIGH_RISK: "High risk — isme scam ke clear signs dikh rahe hain",
        Verdict.LOOKS_SUSPICIOUS: "Suspicious lag raha hai — act karne se pehle verify karein",
        Verdict.NO_OBVIOUS_RED_FLAGS: "Text checks mein koi obvious red flag nahi mila",
        Verdict.UNABLE_TO_DETERMINE: "Confirm nahi kar paye — clear details kam hain",
    },
}

_FINDING_TEXT: dict[str, dict[str, str]] = {
    "en": {
        "exp.fake_kyc_block": (
            "Threatens bank account or KYC suspension while pushing a link or phone number. "
            "Indian banks never ask you to update KYC via random SMS links."
        ),
        "exp.upi_pin_receive": (
            "Asks you to enter your UPI PIN or approve a collect request to receive money. "
            "You only enter a UPI PIN to send money, never to receive it."
        ),
        "exp.qr_receive_scam": (
            "Asks you to scan a QR code to receive money or a refund. "
            "Scanning a UPI QR code always deducts money from your account."
        ),
        "exp.digital_arrest": (
            "Claims police, CBI, TRAI, or customs action and pressures you on a call. "
            "Indian agencies never conduct 'digital arrests' or demand money over video calls."
        ),
        "exp.courier_customs": (
            "Claims a parcel is seized or needs customs/redelivery fees via a link or "
            "personal contact."
        ),
        "exp.fake_job_fee": (
            "Promises easy income or a job offer while asking for a registration, security, "
            "or task fee. Genuine employers do not charge candidates to get hired."
        ),
        "exp.electricity_disconnect": (
            "Threatens immediate electricity disconnection and asks you to call a personal "
            "number or click a link."
        ),
        "exp.apk_remote_access": (
            "Pushes an APK file or remote-access app (like AnyDesk/TeamViewer) that lets "
            "scammers control your phone."
        ),
        "exp.urgency_pressure": (
            "Uses urgent deadline pressure alongside a link or phone number to stop you from "
            "verifying calmly."
        ),
        "exp.impersonation_urgency": (
            "Claims an urgent emergency or new contact number while asking for money or UPI "
            "transfer. Always call the person back on their existing saved number first."
        ),
        "exp.lottery_prize_fee": (
            "Claims you won a prize or lottery and asks for a fee, tax, or personal contact."
        ),
        "exp.url_userinfo": (
            "Uses '@' inside the link to disguise the actual destination website."
        ),
        "exp.url_ip_literal": (
            "Uses a raw numeric IP address instead of a verifiable domain name."
        ),
        "exp.url_punycode": (
            "Uses internationalized lookalike characters (punycode) to mimic another domain."
        ),
        "exp.url_brand_impersonation": (
            "Mimics a well-known Indian bank, UPI, courier, or government brand on an "
            "unofficial domain."
        ),
        "exp.url_shortener": (
            "Uses a link shortener that hides the final destination until opened."
        ),
        "exp.url_suspicious_tld": (
            "Uses a low-cost domain extension frequently abused in phishing campaigns."
        ),
        "exp.url_excessive_subdomains": (
            "Uses deeply nested subdomains, a common technique to hide the true domain."
        ),
        "exp.url_no_https": ("Uses unencrypted HTTP instead of HTTPS."),
        "exp.url_internal_target": (
            "Points to or redirects toward a private or internal network address."
        ),
        "exp.url_tls_error": ("Failed TLS/HTTPS certificate verification during inspection."),
        "exp.url_reputation_flagged": ("Matched an external phishing/malware threat feed."),
    },
    "hi": {
        "exp.fake_kyc_block": (
            "लिंक या नंबर देकर बैंक खाता या केवाईसी बंद होने की धमकी दी गई है। "
            "बैंक कभी अनजान एसएमएस लिंक से केवाईसी नहीं मांगते।"
        ),
        "exp.upi_pin_receive": (
            "पैसे पाने के लिए यूपीआई पिन डालने को कहा जा रहा है। "
            "यूपीआई पिन केवल पैसे भेजने के लिए होता है, पाने के लिए नहीं।"
        ),
        "exp.qr_receive_scam": (
            "पैसे पाने के लिए क्यूआर कोड स्कैन करने को कहा जा रहा है। क्यूआर स्कैन करने से पैसे कटते हैं, मिलते नहीं।"
        ),
        "exp.digital_arrest": (
            "पुलिस, सीबीआई या ट्राई के नाम पर डराकर वीडियो कॉल या पैसे की मांग की जा रही है। "
            "कोई भी सरकारी एजेंसी 'डिजिटल अरेस्ट' नहीं करती।"
        ),
        "exp.courier_customs": ("पार्सल जब्त होने या कस्टम शुल्क के नाम पर पैसे या जानकारी मांगी जा रही है।"),
        "exp.fake_job_fee": ("नौकरी या आसान कमाई के बदले रजिस्ट्रेशन या सिक्योरिटी फीस मांगी जा रही है।"),
        "exp.electricity_disconnect": (
            "आज रात बिजली कटने की धमकी देकर अनजान नंबर पर कॉल करने को कहा जा रहा है।"
        ),
        "exp.apk_remote_access": (
            "एपीके फाइल या स्क्रीन-शेयरिंग ऐप इंस्टॉल करने को कहा जा रहा है जिससे आपका फोन हैक हो सकता है।"
        ),
        "exp.urgency_pressure": ("जल्दबाजी का दबाव बनाकर बिना सोचे लिंक पर क्लिक करने को कहा जा रहा है।"),
        "exp.impersonation_urgency": (
            "आपात स्थिति या नया नंबर बताकर तुरंत पैसे या यूपीआई ट्रांसफर मांगा जा रहा है। "
            "पहले उनके पुराने सेव किए गए नंबर पर कॉल करके पुष्टि करें।"
        ),
        "exp.lottery_prize_fee": (
            "लॉटरी या इनाम जीतने का दावा कर प्रोसेसिंग फीस या टैक्स मांगा जा रहा है।"
        ),
        "exp.url_userinfo": ("लिंक में '@' का उपयोग करके असली वेबसाइट का नाम छिपाया गया है।"),
        "exp.url_ip_literal": ("डोमेन नाम के बजाय सीधे आईपी एड्रेस का उपयोग किया गया है।"),
        "exp.url_punycode": ("दिखने में समान लगने वाले अक्षरों से नकली वेबसाइट बनाई गई है।"),
        "exp.url_brand_impersonation": (
            "किसी जाने-माने भारतीय बैंक, यूपीआई या सरकारी नाम की नकल करके अनजान डोमेन बनाया गया है।"
        ),
        "exp.url_shortener": ("शॉर्ट किए गए लिंक का उपयोग किया गया है जिससे असली वेबसाइट छिपी रहती है।"),
        "exp.url_suspicious_tld": ("सस्ते और संदिग्ध डोमेन एक्सटेंशन का उपयोग किया गया है।"),
        "exp.url_excessive_subdomains": ("असली डोमेन को छिपाने के लिए कई सबडोमेन जोड़े गए हैं।"),
        "exp.url_no_https": ("यह लिंक बिना एन्क्रिप्शन वाले HTTP का उपयोग करता है।"),
        "exp.url_internal_target": ("लिंक निजी या आंतरिक नेटवर्क पते की ओर इशारा करता है।"),
        "exp.url_tls_error": ("जांच के दौरान सुरक्षा प्रमाणपत्र (TLS/HTTPS) सत्यापन विफल रहा।"),
        "exp.url_reputation_flagged": ("बाहरी सुरक्षा सूची में इस लिंक को खतरनाक पाया गया है।"),
    },
    "hinglish": {
        "exp.fake_kyc_block": (
            "Bank account ya KYC block hone ka darr dikha kar link ya call karne ko kaha gaya hai. "
            "Real banks random SMS link se KYC nahi maangte."
        ),
        "exp.upi_pin_receive": (
            "Paise lene ke liye UPI PIN enter karne ya request approve karne ko kaha gaya hai. "
            "UPI PIN sirf paise bhejne ke liye hota hai, receive karne ke liye nahi."
        ),
        "exp.qr_receive_scam": (
            "Paise paane ke liye QR code scan karne ko kaha gaya hai. "
            "QR scan karne se hamesha aapke account se paise kat-te hain."
        ),
        "exp.digital_arrest": (
            "Police, CBI ya TRAI ka naam lekar digital arrest ya warrant ki dhamki di ja rahi hai. "
            "Koi bhi agency video call par arrest ya paison ki maang nahi karti."
        ),
        "exp.courier_customs": (
            "Parcel seize hone ya customs fee ke naam par paise ya click maanga ja raha hai."
        ),
        "exp.fake_job_fee": (
            "Job ya daily earning ke badle registration ya security fee maangi ja rahi hai. "
            "Asli companies job dene ke paise nahi leti."
        ),
        "exp.electricity_disconnect": (
            "Aaj raat bijli katne ka darr dikha kar personal number par call "
            "karne ko kaha gaya hai."
        ),
        "exp.apk_remote_access": (
            "APK file ya AnyDesk/TeamViewer jaisa screen-share app install karne ko kaha gaya hai."
        ),
        "exp.urgency_pressure": (
            "Turant action lene ka pressure banaya ja raha hai taaki aap verify na kar paayein."
        ),
        "exp.impersonation_urgency": (
            "Emergency ya naya number bata kar turant paise ya UPI bhejne ko kaha gaya hai. "
            "Pehle unke purane saved number par call karke confirm karein."
        ),
        "exp.lottery_prize_fee": (
            "Lottery ya prize jeetne ke naam par fee ya tax maanga ja raha hai."
        ),
        "exp.url_userinfo": ("Link mein '@' use karke asli website ka naam chhupaya gaya hai."),
        "exp.url_ip_literal": (
            "Official domain name ke bajay direct IP address use kiya gaya hai."
        ),
        "exp.url_punycode": (
            "Lookalike characters (punycode) se kisi official website ki nakal ki gayi hai."
        ),
        "exp.url_brand_impersonation": (
            "Kisi jaane-maane Indian bank, UPI app ya sarkari portal ki nakal karta "
            "unofficial domain hai."
        ),
        "exp.url_shortener": (
            "Link shortener use kiya gaya hai jo asli destination ko chhupata hai."
        ),
        "exp.url_suspicious_tld": (
            "Aise domain extension ka use hua hai jo phishing scams mein zyada dikhta hai."
        ),
        "exp.url_excessive_subdomains": (
            "Asli domain chhupane ke liye bahut saare subdomains lagaye gaye hain."
        ),
        "exp.url_no_https": ("Yeh link secure HTTPS ke bajay unencrypted HTTP par hai."),
        "exp.url_internal_target": (
            "Yeh link private ya internal network address ki taraf point karta hai."
        ),
        "exp.url_tls_error": (
            "Inspection ke dauran website ka HTTPS/TLS certificate verify nahi ho paaya."
        ),
        "exp.url_reputation_flagged": (
            "External threat feed ne is link ko phishing flag kiya hai."
        ),
    },
}

_ACTIONS: dict[str, dict[str, str]] = {
    "en": {
        "act.contact_bank_official": (
            "Do not click the link. Call your bank using the number on the back "
            "of your debit/credit card."
        ),
        "act.never_enter_pin_to_receive": (
            "Decline the UPI request immediately. Never enter your UPI PIN to receive money."
        ),
        "act.never_scan_qr_to_receive": (
            "Do not scan the QR code. Only scan QR codes when you are paying a trusted merchant."
        ),
        "act.hang_up_dial_1930": (
            "Disconnect immediately and do not transfer money. "
            "Report at cybercrime.gov.in or dial 1930."
        ),
        "act.verify_official_courier": (
            "Verify your tracking ID only on the courier company's official website or app."
        ),
        "act.never_pay_for_job": (
            "Never pay registration, training, or task fees for a job offer."
        ),
        "act.check_official_utility_app": (
            "Check your bill inside your official state electricity board app or website."
        ),
        "act.never_install_apk_or_screenshare": (
            "Never install .apk files from messages or share your screen with strangers."
        ),
        "act.pause_and_verify": (
            "Pause and verify through an official app or phone number you look up yourself."
        ),
        "act.never_pay_to_claim_prize": (
            "Ignore prize claims asking for fees or taxes; legitimate rewards "
            "never require upfront payment."
        ),
        "act.default_safe": (
            "If still unsure, double-check with a trusted family member or official customer care."
        ),
    },
    "hi": {
        "act.contact_bank_official": (
            "लिंक पर क्लिक न करें। अपने बैंक के आधिकारिक नंबर (कार्ड के पीछे दिए नंबर) पर कॉल करें।"
        ),
        "act.never_enter_pin_to_receive": (
            "यूपीआई अनुरोध तुरंत अस्वीकार करें। पैसे पाने के लिए कभी पिन न डालें।"
        ),
        "act.never_scan_qr_to_receive": ("क्यूआर कोड स्कैन न करें। पैसे पाने के लिए स्कैन कभी नहीं किया जाता।"),
        "act.hang_up_dial_1930": (
            "कॉल तुरंत काटें और पैसे न भेजें। शिकायत के लिए 1930 डायल करें या cybercrime.gov.in पर जाएं।"
        ),
        "act.verify_official_courier": ("कूरियर की आधिकारिक वेबसाइट या ऐप पर ही ट्रैकिंग नंबर जांचें।"),
        "act.never_pay_for_job": ("नौकरी या काम के लिए कभी रजिस्ट्रेशन या ट्रेनिंग फीस न दें।"),
        "act.check_official_utility_app": ("अपने बिजली बोर्ड के आधिकारिक ऐप या वेबसाइट पर बिल चेक करें।"),
        "act.never_install_apk_or_screenshare": (
            "मैसेज से आई कोई भी .apk फाइल या स्क्रीन-शेयर ऐप इंस्टॉल न करें।"
        ),
        "act.pause_and_verify": ("रुकें और आधिकारिक ऐप या नंबर से खुद पुष्टि करें।"),
        "act.never_pay_to_claim_prize": ("इनाम के बदले फीस मांगने वाले संदेशों को अनदेखा करें।"),
        "act.default_safe": ("संदेह होने पर परिवार के किसी सदस्य या आधिकारिक कस्टमर केयर से पूछें।"),
    },
    "hinglish": {
        "act.contact_bank_official": (
            "Link par click na karein. Apne card ke peeche diye official "
            "bank number par call karein."
        ),
        "act.never_enter_pin_to_receive": (
            "UPI request turant decline karein. Paise lene ke liye kabhi UPI PIN na daalein."
        ),
        "act.never_scan_qr_to_receive": (
            "QR code scan mat karein. Paise receive karne ke liye QR scan nahi hota."
        ),
        "act.hang_up_dial_1930": (
            "Call turant kaatein aur paise transfer na karein. "
            "1930 par call karein ya cybercrime.gov.in par report karein."
        ),
        "act.verify_official_courier": (
            "Sirf courier company ki official website ya app par tracking check karein."
        ),
        "act.never_pay_for_job": (
            "Job ya task ke naam par kabhi registration ya security fee na dein."
        ),
        "act.check_official_utility_app": (
            "Apne electricity board ke official app ya website par bill verify karein."
        ),
        "act.never_install_apk_or_screenshare": (
            "Message se aayi .apk file ya AnyDesk/TeamViewer kabhi install na karein."
        ),
        "act.pause_and_verify": ("Rukein aur khud official app ya helpline se verify karein."),
        "act.never_pay_to_claim_prize": (
            "Prize ke naam par fee maangne wale messages ko ignore karein."
        ),
        "act.default_safe": (
            "Agar doubt ho toh family member ya official customer care se confirm karein."
        ),
    },
}


class TemplateExplanationProvider:
    """Deterministic multilingual template renderer (no LLM dependency)."""

    async def render(
        self,
        *,
        verdict: Verdict,
        findings: tuple[Finding, ...],
        checks_performed: tuple[str, ...],
        checks_not_performed: tuple[str, ...],
        language: str,
    ) -> RenderedExplanation:
        lang = language if language in _HEADLINES else "en"
        headline = _HEADLINES[lang][verdict]

        finding_map = _FINDING_TEXT[lang]
        action_map = _ACTIONS[lang]

        finding_explanations: dict[str, str] = {}
        steps: list[str] = []

        for finding in findings:
            finding_explanations[finding.indicator] = finding_map.get(
                finding.explanation_key,
                "Suspicious pattern detected in the submitted message.",
            )
            action_text = action_map.get(finding.recommended_action_key)
            if action_text and action_text not in steps:
                steps.append(action_text)

        if not steps:
            steps.append(action_map["act.default_safe"])

        if verdict == Verdict.NO_OBVIOUS_RED_FLAGS:
            explanation = _DISCLAIMER_BY_LANG[lang]
            disclaimer = _DISCLAIMER_BY_LANG[lang]
        elif verdict == Verdict.UNABLE_TO_DETERMINE:
            unable_by_lang = {
                "en": (
                    "The text is too short or unclear to run reliable checks. "
                    "Please paste the full message."
                ),
                "hi": (
                    "संदेश बहुत छोटा या अस्पष्ट है, इसलिए भरोसेमंद जांच नहीं हो सकी। कृपया पूरा संदेश पेस्ट करें।"
                ),
                "hinglish": (
                    "Text bahut chhota ya unclear hai, isliye reliable check nahi ho paya. "
                    "Kripya poora message paste karein."
                ),
            }
            explanation = unable_by_lang.get(lang, headline)
            disclaimer = _VERDICT_DISCLAIMER_GENERAL[lang]
        else:
            first_reason = next(iter(finding_explanations.values()), headline)
            explanation = first_reason
            disclaimer = _VERDICT_DISCLAIMER_GENERAL[lang]

        return RenderedExplanation(
            headline=headline,
            explanation=explanation,
            finding_explanations=finding_explanations,
            next_steps=tuple(steps[:3]),
            disclaimer=disclaimer,
        )
