"""Multilingual language detection, constraint normalization, and ambiguity guard.

Supported rollout languages are added incrementally; only verified languages
are exposed in the UI switcher. Maps native scripts AND Romanized mixed text
(e.g. Hinglish) into the exact same structured constraints used by backend guardrails.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

SUPPORTED_LANGUAGES: tuple[str, ...] = ("en", "hi", "kn", "ta", "te", "mr")

# Language-specific keyword tables for native scripts + Romanized mixed text.
_LANG_RULES: dict[str, dict[str, object]] = {
    "hi": {
        "script": re.compile(r"[\u0900-\u097F]"),
        "roman_markers": re.compile(
            r"\b(mujhe|chahiye|dikhao|radd|rupay|rupaye|rupaiye|ke andar|ke neeche|"
            r"se kam|moongfali|moongphali|mungfali|shakahari|shakahaari|teekha|tikha|"
            r"haan|nahi|nahin|karo|kardo|kar do|mera|meri|khana|khaana|bina|wala|wali|"
            r"vrat|upvas|masaledar|halka|doodh|dudh|gehu|anda|jhinga|kaju|badam)\b",
            re.I,
        ),
        "diet": [
            (re.compile(r"जैन|\bjain\b", re.I), "jain"),
            (re.compile(r"मांसाहारी|नॉन[\s-]?वेज|\bnon[\s-]?veg\b|\bmansahari\b", re.I), "nonveg"),
            (re.compile(r"एग्गेटेरियन|अंडाहारी|\beggetarian\b|\bandahari\b", re.I), "eggetarian"),
            (re.compile(r"शाकाहारी|शुद्ध\s*शाकाहारी|वेज|\bshakahari\b|\bshakahaari\b|\bveg\b|\bvegetarian\b", re.I), "veg"),
        ],
        "allergens": [
            (re.compile(r"मूंगफली|मुंगफली|\bmoongfali\b|\bmoongphali\b|\bmungfali\b|\bpeanuts?\b", re.I), "peanut"),
            (re.compile(r"दूध|डेयरी|पनीर\s*एलर्जी|\bdoodh\b|\bdudh\b|\bdairy\b|\bmilk\b", re.I), "dairy"),
            (re.compile(r"गेहूं|गेहूँ|ग्लूटेन|\bgehu\b|\bgehun\b|\bgluten\b|\bwheat\b", re.I), "gluten"),
            (re.compile(r"सोया|\bsoya?\b", re.I), "soy"),
            (re.compile(r"अंडा|अंडे|\banda\b|\bande\b|\beggs?\b", re.I), "egg"),
            (re.compile(r"झींगा|शेलफ़िश|\bjhinga\b|\bshellfish\b|\bprawns?\b", re.I), "shellfish"),
            (re.compile(r"बादाम|काजू|अखरोट|मेवे|\bbadam\b|\bkaju\b|\bakhrot\b|\bnuts?\b|\btree\s*nuts?\b", re.I), "tree_nut"),
        ],
        "negation": re.compile(r"नहीं|ना|बिना|मत|छोड़कर|रहित|एलर्जी|\b(nahi|nahin|na|bina|mat|allergy|allergic|no|without|free|avoid)\b", re.I),
        "budget": re.compile(r"(?:₹|rs\.?|inr|रुपये|रुपए|rupaye?|rupaiye|rupees?)?\s*(\d{2,6})\s*(?:₹|rs\.?|inr|रुपये|रुपए|rupaye?|rupaiye|rupees?)?\s*(?:के\s*अंदर|के\s*नीचे|से\s*कम|तक|में|ke\s+andar|ke\s+neeche|se\s+kam|tak|under|below|max)?", re.I),
        "budget_ctx": re.compile(r"₹|rs\.?|inr|रुपये|रुपए|rupaye?|rupaiye|rupees?|के\s*अंदर|बजट|ke\s+andar|budget|under|below|max", re.I),
        "eta": re.compile(r"(\d{1,3})\s*(?:मिनट|मिनिट|min|mins|minutes?)(?:[\s,!?.।]|$)", re.I),
        "spicy": re.compile(r"तीखा|मसालेदार|चटपटा|तेज़|\bteekha\b|\btikha\b|\bmasaledar\b|\bspicy\b|\bhot\b", re.I),
        "mild": re.compile(r"कम\s*तीखा|हल्का|सादा|बिना\s*मिर्च|\bkam\s+teekha\b|\bhalka\b|\bmild\b|\blight\b", re.I),
        "confirm_yes": re.compile(r"^(हाँ|हां|जी\s*हाँ|ठीक\s*है|पक्का|ऑर्डर\s*करें|ऑर्डर\s*कर\s*दो|haan|ha|han|ji\s+haan|theek\s+hai|pakka|order\s+(?:confirm\s+)?kar(?:o|do))(?:[\s,!?.।]|$)", re.I),
        "confirm_no": re.compile(r"^(नहीं|मत\s*करो|अभी\s*नहीं|रुको|nahi|nahin|mat\s+karo|abhi\s+nahi|ruko)(?:[\s,!?.।]|$)", re.I),
        "cart_view": re.compile(r"कार्ट\s*(दिखाओ|दिखाइए|देखना|चेक)|\bcart\s+(dikhao|dikhaiye|dekho|check)\b", re.I),
        "cart_remove": re.compile(r"(आखिरी|लास्ट)\s*(आइटम|डिश)?\s*(हटाओ|हटा\s*दो|निकालो)|\b(aakhiri|last)\s*(item)?\s*(hatao|hata\s+do|nikalo)\b", re.I),
        "cancel_order": re.compile(r"ऑर्डर\s*रद्द|रद्द\s*कर(ो|ें|दो)|\b(order\s+)?radd\s*(karo|kar\s+do|kardo)?\b|\bcancel\s*(karo|kar\s+do|order)?\b", re.I),
        "track_order": re.compile(r"ऑर्डर\s*(ट्रैक|कहाँ|स्थिति)|\border\s*(track|kahan|kaha|status)\b", re.I),
        "ambiguous_diet": re.compile(r"व्रत|उपवास|सात्विक|फलाहारी|\b(vrat|upvas|upvaas|satvik|sattvik|falahari)\b", re.I),
        "allergy_word": re.compile(r"एलर्जी|allergy|allergic", re.I),
    },
    "kn": {
        "script": re.compile(r"[\u0C80-\u0CFF]"),
        "roman_markers": re.compile(
            r"\b(nanage|beku|bbeda|beda|olage|rupai|roopayi|nimisha|sasyahari|shakahari|"
            r"shenga|kadalekayi|khara|kaara|haudu|howdu|illa|raddu|torisi|kodi|aagali|"
            r"haalu|godhi|motte|seegadi|godambi|badami|upavasa)\b",
            re.I,
        ),
        "diet": [
            (re.compile(r"ಜೈನ್|\bjain\b", re.I), "jain"),
            (re.compile(r"ಮಾಂಸಾಹಾರಿ|ನಾನ್[\s-]?ವೆಜ್|\bnon[\s-]?veg\b|\bmamsahari\b", re.I), "nonveg"),
            (re.compile(r"ಮೊಟ್ಟೆ[\s-]?ಆಹಾರ|ಎಗ್ಗೆಟೇರಿಯನ್|\beggetarian\b", re.I), "eggetarian"),
            (re.compile(r"ಸಸ್ಯಾಹಾರಿ|ಶುದ್ಧ\s*ಸಸ್ಯಾಹಾರಿ|ವೆಜ್|\bsasyahari\b|\bveg\b|\bvegetarian\b", re.I), "veg"),
        ],
        "allergens": [
            (re.compile(r"ಶೇಂಗಾ|ಕಡಲೆಕಾಯಿ|ಕಡಲೆಬೀಜ|\bshenga\b|\bkadalekayi\b|\bpeanuts?\b", re.I), "peanut"),
            (re.compile(r"ಹಾಲು|ಡೈರಿ|\bhaalu\b|\bhalu\b|\bdairy\b|\bmilk\b", re.I), "dairy"),
            (re.compile(r"ಗೋಧಿ|ಗ್ಲುಟೆನ್|\bgodhi\b|\bgluten\b|\bwheat\b", re.I), "gluten"),
            (re.compile(r"ಸೋಯಾ|\bsoya?\b", re.I), "soy"),
            (re.compile(r"ಮೊಟ್ಟೆ|\bmotte\b|\beggs?\b", re.I), "egg"),
            (re.compile(r"ಸೀಗಡಿ|ಶೆಲ್[\s-]?ಫಿಶ್|\bseegadi\b|\bshellfish\b|\bprawns?\b", re.I), "shellfish"),
            (re.compile(r"ಬಾದಾಮಿ|ಗೋಡಂಬಿ|ವಾಲ್ನಟ್|ಬೀಜ|\bgodambi\b|\bbadami\b|\bnuts?\b|\btree\s*nuts?\b", re.I), "tree_nut"),
        ],
        "negation": re.compile(r"ಬೇಡ|ಇಲ್ಲ|ಇಲ್ಲದೆ|ಅಲರ್ಜಿ|ರಹಿತ|ಹೊರತುಪಡಿಸಿ|\b(beda|bbeda|illa|illade|allergy|allergic|no|without|free|avoid)\b", re.I),
        "budget": re.compile(r"(?:₹|rs\.?|inr|ರೂಪಾಯಿ|ರೂ\.?|rupai|roopayi|rupees?)?\s*(\d{2,6})\s*(?:₹|rs\.?|inr|ರೂಪಾಯಿ|ರೂ\.?|rupai|roopayi|rupees?)?\s*(?:ಒಳಗೆ|ಕೆಳಗೆ|ಒಳಗಡೆ|olage|under|below|max)?", re.I),
        "budget_ctx": re.compile(r"₹|rs\.?|inr|ರೂಪಾಯಿ|ರೂ\.?|rupai|roopayi|rupees?|ಒಳಗೆ|ಬಜೆಟ್|olage|budget|under|below|max", re.I),
        "eta": re.compile(r"(\d{1,3})\s*(?:ನಿಮಿಷ\S*|nimisha\w*|min|mins|minutes?)(?:[\s,!?.]|$)", re.I),
        "spicy": re.compile(r"ಖಾರ|ಮಸಾಲೆ|\bkhara\b|\bkaara\b|\bspicy\b|\bhot\b", re.I),
        "mild": re.compile(r"ಸಪ್ಪೆ|ಹಗುರ|ಕಡಿಮೆ\s*ಖಾರ|\bsappe\b|\bmild\b|\blight\b", re.I),
        "confirm_yes": re.compile(r"^(ಹೌದು|ಸರಿ|ಆಗಲಿ|ಖಂಡಿತ|ಆರ್ಡರ್\s*ಮಾಡಿ|haudu|howdu|sari|aagali|order\s+maadi)(?:[\s,!?.]|$)", re.I),
        "confirm_no": re.compile(r"^(ಬೇಡ|ಇಲ್ಲ|ನಿಲ್ಲಿಸಿ|beda|bbeda|illa)(?:[\s,!?.]|$)", re.I),
        "cart_view": re.compile(r"ಕಾರ್ಟ್\s*(ತೋರಿಸಿ|ನೋಡಿ)|\bcart\s+(torisi|nodi)\b", re.I),
        "cart_remove": re.compile(r"ಕೊನೆಯ\s*(ಐಟಂ|ತಿಂಡಿ)?\s*ತೆಗೆಯಿರಿ|\blast\s*(item)?\s*tegeyiri\b", re.I),
        "cancel_order": re.compile(r"ಆರ್ಡರ್\s*ರದ್ದು|ರದ್ದು\s*ಮಾಡಿ|\b(order\s+)?raddu\s*(maadi|madi)?\b|\bcancel\b", re.I),
        "track_order": re.compile(r"ಆರ್ಡರ್\s*(ಎಲ್ಲಿದೆ|ಟ್ರ್ಯಾಕ್|ಸ್ಥಿತಿ)|\border\s*(ellide|track|status)\b", re.I),
        "ambiguous_diet": re.compile(r"ಉಪವಾಸ|ಸಾತ್ವಿಕ|\b(upavasa|satvik|sattvik)\b", re.I),
        "allergy_word": re.compile(r"ಅಲರ್ಜಿ|allergy|allergic", re.I),
    },
    "ta": {
        "script": re.compile(r"[\u0B80-\u0BFF]"),
        "roman_markers": re.compile(
            r"\b(enakku|venum|vendam|vendaam|ulle|roobai|rubai|nimidam|nimisham|"
            r"saivam|saiva|verkadalai|nilakadalai|kaaram|karam|aam|aama|sari|illai|"
            r"rattu|rathu|kaattu|kaatu|paal|kothumai|muttai|iraal|munthiri|viratham)\b",
            re.I,
        ),
        "diet": [
            (re.compile(r"ஜெயின்|ஜைன்|\bjain\b", re.I), "jain"),
            (re.compile(r"அசைவம்|நான்[\s-]?வெஜ்|\bnon[\s-]?veg\b|\basaivam\b", re.I), "nonveg"),
            (re.compile(r"முட்டை[\s-]?உணவு|எக்கெட்டேரியன்|\beggetarian\b", re.I), "eggetarian"),
            (re.compile(r"சைவம்|சைவ|வெஜ்|\bsaivam\b|\bsaiva\b|\bveg\b|\bvegetarian\b", re.I), "veg"),
        ],
        "allergens": [
            (re.compile(r"வேர்க்கடலை|நிலக்கடலை|கடலை|\bverkadalai\b|\bnilakadalai\b|\bpeanuts?\b", re.I), "peanut"),
            (re.compile(r"பால்|டெய்ரி|\bpaal\b|\bdairy\b|\bmilk\b", re.I), "dairy"),
            (re.compile(r"கோதுமை|குளூட்டன்|\bkothumai\b|\bgodhumai\b|\bgluten\b|\bwheat\b", re.I), "gluten"),
            (re.compile(r"சோயா|\bsoya?\b", re.I), "soy"),
            (re.compile(r"முட்டை|\bmuttai\b|\beggs?\b", re.I), "egg"),
            (re.compile(r"இறால்|ஷெல்ஃபிஷ்|\biraal\b|\bshellfish\b|\bprawns?\b", re.I), "shellfish"),
            (re.compile(r"பாதாம்|முந்திரி|கொட்டை|\bmunthiri\b|\bbadham\b|\bnuts?\b|\btree\s*nuts?\b", re.I), "tree_nut"),
        ],
        "negation": re.compile(r"வேண்டாம்|இல்லை|இல்லாமல்|ஒவ்வாமை|தவிர|\b(vendam|vendaam|illai|illamal|allergy|allergic|no|without|free|avoid)\b", re.I),
        "budget": re.compile(r"(?:₹|rs\.?|inr|ரூபாய்|ரூ\.?|roobai|rubai|rupees?)?\s*(\d{2,6})\s*(?:₹|rs\.?|inr|ரூபாய்|ரூ\.?|roobai|rubai|rupees?)?\s*(?:உள்|குள்|கீழ்|ulle|under|below|max)?", re.I),
        "budget_ctx": re.compile(r"₹|rs\.?|inr|ரூபாய்|ரூ\.?|roobai|rubai|rupees?|உள்|குள்|பட்ஜெட்|ulle|budget|under|below|max", re.I),
        "eta": re.compile(r"(\d{1,3})\s*(?:நிமிட\S*|nimid\w*|nimish\w*|min|mins|minutes?)(?:[\s,!?.]|$)", re.I),
        "spicy": re.compile(r"காரம்|காரமான|மசாலா|\bkaaram\b|\bkaram\b|\bspicy\b|\bhot\b", re.I),
        "mild": re.compile(r"காரமில்லாத|லேசான|மென்மையான|\bmild\b|\blight\b", re.I),
        "confirm_yes": re.compile(r"^(ஆம்|ஆமா|சரி|நிச்சயமாக|ஆர்டர்\s*செய்யவும்|ஆர்டர்\s*செய்|aam|aama|sari|order\s+sey)(?:[\s,!?.]|$)", re.I),
        "confirm_no": re.compile(r"^(வேண்டாம்|இல்லை|நிறுத்து|vendam|vendaam|illai)(?:[\s,!?.]|$)", re.I),
        "cart_view": re.compile(r"கார்ட்\s*(காட்டு|பார்க்க)|\bcart\s+(kaattu|kaatu|paaru)\b", re.I),
        "cart_remove": re.compile(r"கடைசி\s*(உணவு|ஐட்டம்)?\s*நீக்கு|\blast\s*(item)?\s*neekku\b", re.I),
        "cancel_order": re.compile(r"ஆர்டர்\s*ரத்து|ரத்து\s*செய்யவும்|ரத்து\s*செய்|\b(order\s+)?rattu\b|\brathu\b|\bcancel\b", re.I),
        "track_order": re.compile(r"ஆர்டர்\s*(எங்கே|நிலை|டிராக்)|\border\s*(enge|status|track)\b", re.I),
        "ambiguous_diet": re.compile(r"விரதம்|உபவாசம்|சாத்வீகம்|\b(viratham|upavasam|satvik)\b", re.I),
        "allergy_word": re.compile(r"ஒவ்வாமை|அலர்ஜி|allergy|allergic", re.I),
    },
    "te": {
        "script": re.compile(r"[\u0C00-\u0C7F]"),
        "roman_markers": re.compile(
            r"\b(naaku|kavali|kaavali|vaddu|oddu|lopu|lopala|roopayalu|rupayalu|nimisham|nimishalu|"
            r"shakaharam|saakaharam|verusenaga|palli|kaaram|avunu|sare|raddu|choopinchu|"
            r"paalu|godhuma|guddu|royyalu|jeedipappu|badam|upavasam)\b",
            re.I,
        ),
        "diet": [
            (re.compile(r"జైన్|\bjain\b", re.I), "jain"),
            (re.compile(r"మాంసాహారం|నాన్[\s-]?వెజ్|\bnon[\s-]?veg\b|\bmamsaharam\b", re.I), "nonveg"),
            (re.compile(r"గుడ్డు[\s-]?ఆహారం|ఎగ్గేటేరియన్|\beggetarian\b", re.I), "eggetarian"),
            (re.compile(r"శాఖాహారం|శాకాహారం|శాకాహార|వెజ్|\bshakaharam\b|\bsaakaharam\b|\bveg\b|\bvegetarian\b", re.I), "veg"),
        ],
        "allergens": [
            (re.compile(r"వేరుశెనగ|వేరుశనగ|పల్లీ|పల్లీలు|\bverusenaga\b|\bpalli\b|\bpeanuts?\b", re.I), "peanut"),
            (re.compile(r"పాలు|డైరీ|\bpaalu\b|\bdairy\b|\bmilk\b", re.I), "dairy"),
            (re.compile(r"గోధుమ|గ్లూటెన్|\bgodhuma\b|\bgluten\b|\bwheat\b", re.I), "gluten"),
            (re.compile(r"సోయా|\bsoya?\b", re.I), "soy"),
            (re.compile(r"గుడ్డు|గుడ్లు|\bguddu\b|\beggs?\b", re.I), "egg"),
            (re.compile(r"రొయ్యలు|షెల్[\s-]?ఫిష్|\broyyalu\b|\bshellfish\b|\bprawns?\b", re.I), "shellfish"),
            (re.compile(r"బాదం|జీడిపప్పు|వాల్నట్|\bjeedipappu\b|\bnuts?\b|\btree\s*nuts?\b", re.I), "tree_nut"),
        ],
        "negation": re.compile(r"వద్దు|కాదు|లేకుండా|అలర్జీ|తప్ప|\b(vaddu|oddu|kadu|lekunda|allergy|allergic|no|without|free|avoid)\b", re.I),
        "budget": re.compile(r"(?:₹|rs\.?|inr|రూపాయలు|రూ\.?|roopayalu|rupayalu|rupees?)?\s*(\d{2,6})\s*(?:₹|rs\.?|inr|రూపాయలు|రూ\.?|roopayalu|rupayalu|rupees?)?\s*(?:లోపు|లోపల|క్రింద|lopu|lopala|under|below|max)?", re.I),
        "budget_ctx": re.compile(r"₹|rs\.?|inr|రూపాయలు|రూ\.?|roopayalu|rupayalu|rupees?|లోపు|బడ్జెట్|lopu|budget|under|below|max", re.I),
        "eta": re.compile(r"(\d{1,3})\s*(?:నిమిష\S*|nimish\w*|min|mins|minutes?)(?:[\s,!?.]|$)", re.I),
        "spicy": re.compile(r"కారం|కారంగా|మసాలా|\bkaaram\b|\bkaram\b|\bspicy\b|\bhot\b", re.I),
        "mild": re.compile(r"తేలిక|తక్కువ\s*కారం|సప్పగా|\bmild\b|\blight\b", re.I),
        "confirm_yes": re.compile(r"^(అవును|సరే|ఖచ్చితంగా|ఆర్డర్\s*చేయండి|ఆర్డర్\s*చేయి|avunu|sare|order\s+chey)(?:[\s,!?.]|$)", re.I),
        "confirm_no": re.compile(r"^(వద్దు|కాదు|ఆపండి|vaddu|oddu|kadu)(?:[\s,!?.]|$)", re.I),
        "cart_view": re.compile(r"కార్ట్\s*(చూపించు|చూడు)|\bcart\s+(choopinchu|choodu)\b", re.I),
        "cart_remove": re.compile(r"చివరి\s*(ఐటెమ్|వంటకం)?\s*తొలగించు|\blast\s*(item)?\s*teesi\b", re.I),
        "cancel_order": re.compile(r"ఆర్డర్\s*రద్దు|రద్దు\s*చేయండి|రద్దు\s*చేయి|\b(order\s+)?raddu\s*(chey|cheyandi)?\b|\bcancel\b", re.I),
        "track_order": re.compile(r"ఆర్డర్\s*(ఎక్కడ|స్థితి|ట్రాక్)|\border\s*(ekkada|status|track)\b", re.I),
        "ambiguous_diet": re.compile(r"ఉపవాసం|సాత్విక|\b(upavasam|satvik)\b", re.I),
        "allergy_word": re.compile(r"అలర్జీ|allergy|allergic", re.I),
    },
    "mr": {
        "script": re.compile(r"[\u0900-\u097F]"),
        "roman_markers": re.compile(
            r"\b(mala|hava|have|havi|nako|aat|aant|minitat|minite|shengdane|shingdane|"
            r"tikhat|hoy|ho|radd kara|dakhva|dakhava|doodh|gahu|andi|kolambi|kaju|badam|upvas)\b",
            re.I,
        ),
        "diet": [
            (re.compile(r"जैन|\bjain\b", re.I), "jain"),
            (re.compile(r"मांसाहारी|नॉन[\s-]?व्हेज|\bnon[\s-]?veg\b|\bmansahari\b", re.I), "nonveg"),
            (re.compile(r"अंडी[\s-]?आहार|एग्गेटेरियन|\beggetarian\b", re.I), "eggetarian"),
            (re.compile(r"शाकाहारी|व्हेज|\bshakahari\b|\bveg\b|\bvegetarian\b", re.I), "veg"),
        ],
        "allergens": [
            (re.compile(r"शेंगदाणे|शेंगदाणा|\bshengdane\b|\bshingdane\b|\bpeanuts?\b", re.I), "peanut"),
            (re.compile(r"दूध|डेअरी|\bdoodh\b|\bdairy\b|\bmilk\b", re.I), "dairy"),
            (re.compile(r"गहू|ग्लूटेन|\bgahu\b|\bgluten\b|\bwheat\b", re.I), "gluten"),
            (re.compile(r"सोया|\bsoya?\b", re.I), "soy"),
            (re.compile(r"अंडी|अंडे|\bandi\b|\beggs?\b", re.I), "egg"),
            (re.compile(r"कोळंबी|शेलफिश|\bkolambi\b|\bshellfish\b|\bprawns?\b", re.I), "shellfish"),
            (re.compile(r"बदाम|काजू|अक्रोड|सुकामेवा|\bkaju\b|\bbadam\b|\bnuts?\b|\btree\s*nuts?\b", re.I), "tree_nut"),
        ],
        "negation": re.compile(r"नको|नाही|शिवाय|वगळून|अॅलर्जी|एलर्जी|\b(nako|nahi|shivay|allergy|allergic|no|without|free|avoid)\b", re.I),
        "budget": re.compile(r"(?:₹|rs\.?|inr|रुपये|रु\.?|rupaye?|rupees?)?\s*(\d{2,6})\s*(?:₹|rs\.?|inr|रुपये|रु\.?|rupaye?|rupees?)?\s*(?:आत|खाली|पर्यंत|aat|under|below|max)?", re.I),
        "budget_ctx": re.compile(r"₹|rs\.?|inr|रुपये|रु\.?|rupaye?|rupees?|आत|बजेट|aat|budget|under|below|max", re.I),
        "eta": re.compile(r"(\d{1,3})\s*(?:मिनिट\S*|minit\w*|min|mins|minutes?)(?:[\s,!?.।]|$)", re.I),
        "spicy": re.compile(r"तिखट|झणझणीत|मसालेदार|\btikhat\b|\bspicy\b|\bhot\b", re.I),
        "mild": re.compile(r"कमी\s*तिखट|हलके|साधे|\bmild\b|\blight\b", re.I),
        "confirm_yes": re.compile(r"^(होय|हो|चालेल|नक्की|ऑर्डर\s*करा|hoy|ho|chalel|order\s+kara)(?:[\s,!?.।]|$)", re.I),
        "confirm_no": re.compile(r"^(नको|नाही|थांबा|nako|nahi)(?:[\s,!?.।]|$)", re.I),
        "cart_view": re.compile(r"कार्ट\s*(दाखवा|बघा)|\bcart\s+(dakhva|dakhava|bagha)\b", re.I),
        "cart_remove": re.compile(r"शेवटचा\s*(पदार्थ|आयटम)?\s*काढा|\blast\s*(item)?\s*kadha\b", re.I),
        "cancel_order": re.compile(r"ऑर्डर\s*रद्द|रद्द\s*करा|\b(order\s+)?radd\s*(kara)?\b|\bcancel\b", re.I),
        "track_order": re.compile(r"ऑर्डर\s*(कुठे|ट्रॅक|स्थिती)|\border\s*(kuthe|status|track)\b", re.I),
        "ambiguous_diet": re.compile(r"उपवास|सात्विक|\b(upvas|upvaas|satvik)\b", re.I),
        "allergy_word": re.compile(r"अॅलर्जी|एलर्जी|allergy|allergic", re.I),
    },
}


@dataclass
class MultilingualSignals:
    language: str = "en"
    diet: str | None = None
    allergens: list[str] = field(default_factory=list)
    max_budget: int | None = None
    max_delivery_minutes: int | None = None
    spice_preference: str | None = None
    intent_override: str | None = None
    ambiguous_safety: bool = False
    ambiguous_reason: str | None = None


def detect_language(text: str, explicit_lang: str | None = None) -> str:
    """Detect user language from native script, Romanized markers, or UI selection."""
    cleaned = (text or "").strip()
    # Native script takes priority over UI default (so typing Hindi in English UI works seamlessly)
    if re.search(r"[\u0C80-\u0CFF]", cleaned):
        return "kn"
    if re.search(r"[\u0B80-\u0BFF]", cleaned):
        return "ta"
    if re.search(r"[\u0C00-\u0C7F]", cleaned):
        return "te"
    if re.search(r"[\u0900-\u097F]", cleaned):
        mr_hits = len(
            re.findall(
                r"मला|आहे|नाही|शेंगदाणे|शेंगदाणा|नको|करा|हवे|हवा|हवी|मिनिटांत|मिनिटे|अॅलर्जी|होय|तिखट|आत|पाहिजे",
                cleaned,
            )
        )
        hi_hits = len(
            re.findall(
                r"मुझे|चाहिए|नहीं|मूंगफली|करें|करो|है|हैं|के\s*अंदर|हाँ|दिखाओ|तीखा|एलर्जी|रुपए|मिनट",
                cleaned,
            )
        )
        if mr_hits > hi_hits:
            return "mr" if "mr" in _LANG_RULES else "hi"
        if hi_hits > mr_hits:
            return "hi"
        if explicit_lang and explicit_lang.lower()[:2] in ("hi", "mr"):
            return explicit_lang.lower()[:2]
        return "hi"

    # Romanized mixed-language markers: pick language with highest marker count
    # (ties broken in favor of explicit UI selection) so shared words like "kaaram"
    # or "shakahari" never misclassify Tenglish as Tanglish or Marathish as Hinglish.
    best_lang: str | None = None
    best_hits = 0
    explicit_norm = explicit_lang.lower()[:2] if explicit_lang else None
    for code, rules in _LANG_RULES.items():
        pat = rules.get("roman_markers")
        if isinstance(pat, re.Pattern):
            hits = len(pat.findall(cleaned))
            if hits > best_hits or (hits > 0 and hits == best_hits and code == explicit_norm):
                best_hits = hits
                best_lang = code
    if best_lang:
        return best_lang

    if explicit_norm in SUPPORTED_LANGUAGES:
        return explicit_norm
    return "en"


def extract_multilingual_signals(text: str, explicit_lang: str | None = None) -> MultilingualSignals:
    """Extract language-invariant hard/soft signals and flag ambiguous diet/allergy requests."""
    cleaned = " ".join((text or "").strip().split())
    lang = detect_language(cleaned, explicit_lang=explicit_lang)
    sig = MultilingualSignals(language=lang)

    # Check global English/common ambiguous allergy or diet wording
    if re.search(r"\b(allergic to something|some allergy|unknown allergy|diet restriction|special diet)\b", cleaned, re.I):
        sig.ambiguous_safety = True
        sig.ambiguous_reason = "unspecified_allergy_or_diet"
        return sig

    rules = _LANG_RULES.get(lang)
    if not rules:
        return sig

    # Confirmation / Cart / Order intents
    if rules["confirm_yes"].search(cleaned) and len(cleaned.split()) <= 8:  # type: ignore[union-attr]
        sig.intent_override = "confirm_yes"
        return sig
    if rules["confirm_no"].search(cleaned) and len(cleaned.split()) <= 6:  # type: ignore[union-attr]
        sig.intent_override = "confirm_no"
        return sig
    if rules["cart_view"].search(cleaned):  # type: ignore[union-attr]
        sig.intent_override = "cart_view"
        return sig
    if rules["cart_remove"].search(cleaned):  # type: ignore[union-attr]
        sig.intent_override = "cart_remove"
        return sig
    if rules["cancel_order"].search(cleaned):  # type: ignore[union-attr]
        sig.intent_override = "cancel_order"
        return sig
    if rules["track_order"].search(cleaned):  # type: ignore[union-attr]
        sig.intent_override = "track_order"
        return sig

    # Diet rules
    for pat, diet_val in rules["diet"]:  # type: ignore[attr-defined]
        if pat.search(cleaned):
            sig.diet = diet_val
            break

    # Ambiguous diet terms (never guess!)
    if sig.diet is None and rules["ambiguous_diet"].search(cleaned):  # type: ignore[union-attr]
        sig.ambiguous_safety = True
        sig.ambiguous_reason = "ambiguous_diet"

    # Allergens (require negation/allergy trigger in the message)
    has_neg = bool(rules["negation"].search(cleaned))  # type: ignore[union-attr]
    found_algs: list[str] = []
    if has_neg:
        for pat, alg_token in rules["allergens"]:  # type: ignore[attr-defined]
            if pat.search(cleaned) and alg_token not in found_algs:
                found_algs.append(alg_token)
    sig.allergens = sorted(found_algs)

    # If user explicitly mentioned allergy word without a recognized allergen -> ASK, never guess!
    if rules["allergy_word"].search(cleaned) and not sig.allergens:  # type: ignore[union-attr]
        sig.ambiguous_safety = True
        sig.ambiguous_reason = "unspecified_allergy"

    # Delivery time (extract BEFORE budget so "30 मिनट" is not misread as ₹30!)
    m_eta = rules["eta"].search(cleaned)  # type: ignore[union-attr]
    if m_eta:
        sig.max_delivery_minutes = int(m_eta.group(1))

    # Budget (remove ETA span first so the minute count is never mistaken for budget)
    cleaned_no_eta = rules["eta"].sub(" ", cleaned)  # type: ignore[union-attr]
    if rules["budget_ctx"].search(cleaned_no_eta):  # type: ignore[union-attr]
        for m in rules["budget"].finditer(cleaned_no_eta):  # type: ignore[union-attr]
            val = int(m.group(1))
            if val >= 20:
                sig.max_budget = val
                break

    # Spice preference
    if rules["mild"].search(cleaned):  # type: ignore[union-attr]
        sig.spice_preference = "mild"
    elif rules["spicy"].search(cleaned):  # type: ignore[union-attr]
        sig.spice_preference = "spicy"

    return sig
