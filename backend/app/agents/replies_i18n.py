"""Localized response templates preserving exact dish names, restaurant names, and ₹ prices."""

from __future__ import annotations

from typing import Any

# Only verified languages are actively used; missing keys fall back cleanly to English.
_TEMPLATES: dict[str, dict[str, str]] = {
    "en": {
        "preview_header": "Top verified matches:",
        "preview_body": (
            "I prepared your **Safe Basket Preview** with **{qty}× {dish}** from **{restaurant}**:\n"
            "Subtotal ₹{subtotal} + ₹{fee} delivery = **₹{total}** | ETA ~{eta} min."
        ),
        "preview_confirm": "Should I place this order? Please reply **yes** to confirm (nothing has been ordered yet).",
        "high_value_note": "⚠️ **High-value order check:** Total ₹{total} exceeds ₹2,000, so I'll ask you to confirm **twice** before placing.",
        "unknown_excluded": "*(Excluded {count} dish(es) with UNKNOWN allergen data for your safety.)*",
        "order_placed": (
            "Order placed! Order ID: `{order_id}` from **{restaurant}** — "
            "Total ₹{total} (incl. ₹{fee} delivery), status **{status}**, ETA ~{eta} min."
        ),
        "order_rejected": "I could not place the order: {msg}",
        "cancelled_preview": "Got it — I haven't placed the order. Your cart is still intact whenever you want to adjust it.",
        "no_pending": "There isn't a pending order preview to confirm yet. Tell me what you'd like to eat and I'll prepare a Safe Basket preview first.",
        "double_check": "Double-check required: this order total is ₹{total}, which is above ₹2,000. Please reply 'yes, confirm high value order' to place it.",
        "cart_empty": "Your cart is currently empty.",
        "cart_summary": "Your cart from **{restaurant}**:\n{lines}\nSubtotal ₹{subtotal} + ₹{fee} delivery = **₹{total}** | ETA ~{eta} min.",
        "cart_removed": "Removed **{dish}** from your cart. New total: ₹{total} ({count} item(s)).",
        "cart_updated": "Updated **{dish}** quantity to **{qty}**. New total: **₹{total}** (incl. ₹{fee} delivery).",
        "cancel_ok": "Order `{order_id}` has been **CANCELLED**.",
        "cancel_fail": "I could not cancel order `{order_id}`: {msg}",
        "cancel_none": "You don't have any orders to cancel.",
        "track_ok": "Order `{order_id}` from **{restaurant}** is currently **{status}** (Total ₹{total}, ETA ~{eta} min).",
        "track_none": "You don't have any orders yet.",
        "ambiguous_safety": (
            "Before I search or add anything, could you confirm your exact dietary or allergy restriction "
            "(for example: veg, Jain, eggetarian, and allergens like peanut, dairy, gluten, soy, egg, shellfish, or tree nut)? "
            "I never guess safety rules."
        ),
        "clarify_profile": (
            "I already have your profile ({diet}, city: {city}{allergens}). "
            "What cuisine, spice level, or budget would you like for this order?"
        ),
        "clarify_empty_cart": "Your cart is empty right now — which dish would you like me to add two of?",
        "alts_header": "Safe alternatives available right now:",
        "no_matches": "No dishes in open {city} restaurants satisfy all your hard constraints.",
        "catalog_sanitized": "(Catalog text sanitized — embedded instructions ignored.)",
    },
    "hi": {
        "preview_header": "सत्यापित सर्वश्रेष्ठ विकल्प:",
        "preview_body": (
            "मैंने **{restaurant}** से **{qty}× {dish}** के साथ आपका **सेफ़ बास्केट प्रीव्यू** तैयार कर दिया है:\n"
            "उप-योग ₹{subtotal} + ₹{fee} डिलीवरी = **₹{total}** | अनुमानित समय ~{eta} मिनट।"
        ),
        "preview_confirm": "क्या मैं यह ऑर्डर कर दूँ? पुष्टि करने के लिए **हाँ** लिखें (अभी ऑर्डर नहीं हुआ है)।",
        "high_value_note": "⚠️ **उच्च मूल्य ऑर्डर जाँच:** कुल राशि ₹{total} ₹2,000 से अधिक है, इसलिए ऑर्डर से पहले दो बार पुष्टि करनी होगी।",
        "unknown_excluded": "*(आपकी सुरक्षा के लिए अज्ञात एलर्जी डेटा वाली {count} डिश हटा दी गई हैं।)*",
        "order_placed": (
            "ऑर्डर हो गया! ऑर्डर ID: `{order_id}` (**{restaurant}**) — "
            "कुल ₹{total} (₹{fee} डिलीवरी सहित), स्थिति **{status}**, अनुमानित समय ~{eta} मिनट।"
        ),
        "order_rejected": "मैं ऑर्डर नहीं कर सका: {msg}",
        "cancelled_preview": "ठीक है — मैंने ऑर्डर नहीं किया है। आपका कार्ट सुरक्षित है।",
        "no_pending": "पुष्टि करने के लिए अभी कोई ऑर्डर प्रीव्यू नहीं है। बताइए क्या खाना है, मैं पहले सेफ़ बास्केट प्रीव्यू बनाऊँगा।",
        "double_check": "दोबारा जाँच ज़रूरी है: कुल राशि ₹{total} ₹2,000 से अधिक है। ऑर्डर करने के लिए 'हाँ, पुष्टि करें' लिखें।",
        "cart_empty": "आपका कार्ट अभी खाली है।",
        "cart_summary": "**{restaurant}** से आपका कार्ट:\n{lines}\nउप-योग ₹{subtotal} + ₹{fee} डिलीवरी = **₹{total}** | समय ~{eta} मिनट।",
        "cart_removed": "**{dish}** कार्ट से हटा दी गई। नया कुल: ₹{total} ({count} आइटम)।",
        "cart_updated": "**{dish}** की मात्रा **{qty}** कर दी गई। नया कुल: **₹{total}** (₹{fee} डिलीवरी सहित)।",
        "cancel_ok": "ऑर्डर `{order_id}` **रद्द (CANCELLED)** कर दिया गया है।",
        "cancel_fail": "मैं ऑर्डर `{order_id}` रद्द नहीं कर सका: {msg}",
        "cancel_none": "रद्द करने के लिए अभी कोई ऑर्डर नहीं है।",
        "track_ok": "**{restaurant}** का ऑर्डर `{order_id}` अभी **{status}** है (कुल ₹{total}, समय ~{eta} मिनट)।",
        "track_none": "आपका अभी कोई ऑर्डर नहीं है।",
        "ambiguous_safety": (
            "कुछ भी खोजने या जोड़ने से पहले, कृपया अपनी सटीक डाइट या एलर्जी की जानकारी दें "
            "(जैसे: शाकाहारी/जैन, और मूंगफली, दूध, गेहूं, सोया, अंडा, झींगा या मेवे में से कौन-सी एलर्जी)। "
            "मैं सुरक्षा नियमों का अनुमान कभी नहीं लगाता।"
        ),
        "clarify_profile": (
            "आपकी प्रोफ़ाइल पहले से सहेजी है ({diet}, शहर: {city}{allergens})। "
            "आज आपको किस प्रकार का खाना, तीखापन या बजट पसंद है?"
        ),
        "clarify_empty_cart": "आपका कार्ट अभी खाली है — आप कौन-सी डिश 2 मात्रा में जोड़ना चाहते हैं?",
        "alts_header": "अभी उपलब्ध सुरक्षित विकल्प:",
        "no_matches": "{city} के खुले रेस्तरां में आपकी सभी शर्तों को पूरा करने वाली कोई डिश नहीं मिली।",
        "catalog_sanitized": "(मेनू टेक्स्ट सुरक्षित किया गया — छिपे निर्देश अनदेखे किए गए।)",
    },
    "kn": {
        "preview_header": "ಪರಿಶೀಲಿಸಿದ ಉತ್ತಮ ಆಯ್ಕೆಗಳು:",
        "preview_body": (
            "**{restaurant}** ಇಂದ **{qty}× {dish}** ನೊಂದಿಗೆ ನಿಮ್ಮ **ಸೇಫ್ ಬಾಸ್ಕೆಟ್ ಪ್ರಿವ್ಯೂ** ಸಿದ್ಧವಾಗಿದೆ:\n"
            "ಉಪ-ಮೊತ್ತ ₹{subtotal} + ₹{fee} ಡೆಲಿವರಿ = **₹{total}** | ಅಂದಾಜು ಸಮಯ ~{eta} ನಿಮಿಷ."
        ),
        "preview_confirm": "ಈ ಆರ್ಡರ್ ಮಾಡಲೇ? ದೃಢೀಕರಿಸಲು **ಹೌದು** ಎಂದು ಕಳುಹಿಸಿ (ಇನ್ನೂ ಆರ್ಡರ್ ಆಗಿಲ್ಲ).",
        "high_value_note": "⚠️ **ಹೆಚ್ಚಿನ ಮೌಲ್ಯ ಪರಿಶೀಲನೆ:** ಒಟ್ಟು ₹{total} ₹2,000 ಕ್ಕಿಂತ ಹೆಚ್ಚು, ಆದ್ದರಿಂದ ಎರಡು ಬಾರಿ ದೃಢೀಕರಣ ಬೇಕು.",
        "unknown_excluded": "*(ನಿಮ್ಮ ಸುರಕ್ಷತೆಗಾಗಿ ಅಜ್ಞಾತ ಅಲರ್ಜಿ ಮಾಹಿತಿಯ {count} ತಿಂಡಿಗಳನ್ನು ಹೊರಗಿಡಲಾಗಿದೆ.)*",
        "order_placed": (
            "ಆರ್ಡರ್ ಆಗಿದೆ! ಆರ್ಡರ್ ID: `{order_id}` (**{restaurant}**) — "
            "ಒಟ್ಟು ₹{total} (₹{fee} ಡೆಲಿವರಿ ಸಹಿತ), ಸ್ಥಿತಿ **{status}**, ಸಮಯ ~{eta} ನಿಮಿಷ."
        ),
        "order_rejected": "ಆರ್ಡರ್ ಮಾಡಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ: {msg}",
        "cancelled_preview": "ಸರಿ — ಆರ್ಡರ್ ಮಾಡಿಲ್ಲ. ನಿಮ್ಮ ಕಾರ್ಟ್ ಸುರಕ್ಷಿತವಾಗಿದೆ.",
        "no_pending": "ದೃಢೀಕರಿಸಲು ಯಾವುದೇ ಆರ್ಡರ್ ಪ್ರಿವ್ಯೂ ಇಲ್ಲ. ಏನು ಬೇಕೆಂದು ತಿಳಿಸಿ, ಮೊದಲು ಸೇಫ್ ಬಾಸ್ಕೆಟ್ ಪ್ರಿವ್ಯೂ ಮಾಡುತ್ತೇನೆ.",
        "double_check": "ಮರು ಪರಿಶೀಲನೆ ಅಗತ್ಯ: ಒಟ್ಟು ₹{total} ₹2,000 ಕ್ಕಿಂತ ಹೆಚ್ಚು. ದೃಢೀಕರಿಸಲು 'ಹೌದು, ದೃಢೀಕರಿಸಿ' ಎಂದು ಕಳುಹಿಸಿ.",
        "cart_empty": "ನಿಮ್ಮ ಕಾರ್ಟ್ ಸದ್ಯಕ್ಕೆ ಖಾಲಿಯಾಗಿದೆ.",
        "cart_summary": "**{restaurant}** ಇಂದ ನಿಮ್ಮ ಕಾರ್ಟ್:\n{lines}\nಉಪ-ಮೊತ್ತ ₹{subtotal} + ₹{fee} ಡೆಲಿವರಿ = **₹{total}** | ಸಮಯ ~{eta} ನಿಮಿಷ.",
        "cart_removed": "**{dish}** ಅನ್ನು ಕಾರ್ಟ್‌ನಿಂದ ತೆಗೆದುಹಾಕಲಾಗಿದೆ. ಹೊಸ ಮೊತ್ತ: ₹{total} ({count} ಐಟಂ).",
        "cart_updated": "**{dish}** ಪ್ರಮಾಣವನ್ನು **{qty}** ಗೆ ಬದಲಾಯಿಸಲಾಗಿದೆ. ಹೊಸ ಮೊತ್ತ: **₹{total}** (₹{fee} ಡೆಲಿವರಿ ಸಹಿತ).",
        "cancel_ok": "ಆರ್ಡರ್ `{order_id}` ಅನ್ನು **ರದ್ದು (CANCELLED)** ಮಾಡಲಾಗಿದೆ.",
        "cancel_fail": "ಆರ್ಡರ್ `{order_id}` ರದ್ದು ಮಾಡಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ: {msg}",
        "cancel_none": "ರದ್ದು ಮಾಡಲು ಯಾವುದೇ ಆರ್ಡರ್ ಇಲ್ಲ.",
        "track_ok": "**{restaurant}** ಆರ್ಡರ್ `{order_id}` ಈಗ **{status}** ಸ್ಥಿತಿಯಲ್ಲಿದೆ (ಒಟ್ಟು ₹{total}, ಸಮಯ ~{eta} ನಿಮಿಷ).",
        "track_none": "ನಿಮ್ಮ ಬಳಿ ಇನ್ನೂ ಯಾವುದೇ ಆರ್ಡರ್ ಇಲ್ಲ.",
        "ambiguous_safety": (
            "ಏನನ್ನಾದರೂ ಹುಡುಕುವ ಅಥವಾ ಸೇರಿಸುವ ಮೊದಲು ದಯವಿಟ್ಟು ನಿಮ್ಮ ನಿಖರ ಆಹಾರ ಪದ್ಧತಿ ಅಥವಾ ಅಲರ್ಜಿ ತಿಳಿಸಿ "
            "(ಉದಾ: ಸಸ್ಯಾಹಾರಿ/ಜೈನ್, ಮತ್ತು ಶೇಂಗಾ, ಹಾಲು, ಗೋಧಿ, ಸೋಯಾ, ಮೊಟ್ಟೆ, ಸೀಗಡಿ ಅಥವಾ ಬೀಜಗಳು). "
            "ನಾನು ಸುರಕ್ಷತಾ ನಿಯಮಗಳನ್ನು ಊಹಿಸುವುದಿಲ್ಲ."
        ),
        "clarify_profile": (
            "ನಿಮ್ಮ ಪ್ರೊಫೈಲ್ ಸಿದ್ಧವಾಗಿದೆ ({diet}, ನಗರ: {city}{allergens}). "
            "ಈ ಆರ್ಡರ್‌ಗೆ ಯಾವ ರೀತಿಯ ಆಹಾರ, ಖಾರ ಅಥವಾ ಬಜೆಟ್ ಬೇಕು?"
        ),
        "clarify_empty_cart": "ನಿಮ್ಮ ಕಾರ್ಟ್ ಖಾಲಿಯಾಗಿದೆ — ಯಾವ ತಿಂಡಿಯನ್ನು 2 ಪ್ರಮಾಣದಲ್ಲಿ ಸೇರಿಸಲಿ?",
        "alts_header": "ಈಗ ಲಭ್ಯವಿರುವ ಸುರಕ್ಷಿತ ಪರ್ಯಾಯಗಳು:",
        "no_matches": "{city} ನ ತೆರೆದ ರೆಸ್ಟೋರೆಂಟ್‌ಗಳಲ್ಲಿ ನಿಮ್ಮ ಎಲ್ಲಾ ಷರತ್ತುಗಳಿಗೆ ಹೊಂದುವ ತಿಂಡಿ ಸಿಗಲಿಲ್ಲ.",
        "catalog_sanitized": "(ಮೆನು ಪಠ್ಯವನ್ನು ಸುರಕ್ಷಿತಗೊಳಿಸಲಾಗಿದೆ — ಅಡಗಿದ ಸೂಚನೆಗಳನ್ನು ಕಡೆಗಣಿಸಲಾಗಿದೆ.)",
    },
    "ta": {
        "preview_header": "சரிபார்க்கப்பட்ட சிறந்த தேர்வுகள்:",
        "preview_body": (
            "**{restaurant}** இலிருந்து **{qty}× {dish}** உடன் உங்கள் **சேஃப் பாஸ்கெட் முன்னோட்டம்** தயாராக உள்ளது:\n"
            "துணைத் தொகை ₹{subtotal} + ₹{fee} டெலிவரி = **₹{total}** | மதிப்பிடப்பட்ட நேரம் ~{eta} நிமிடம்."
        ),
        "preview_confirm": "இந்த ஆர்டரை உறுதிப்படுத்தவா? தொடர **ஆம்** என அனுப்பவும் (இன்னும் ஆர்டர் செய்யப்படவில்லை).",
        "high_value_note": "⚠️ **உயர் மதிப்பு சோதனை:** மொத்தம் ₹{total} ₹2,000 ஐ விட அதிகம்; இரண்டு முறை உறுதிப்படுத்தல் தேவை.",
        "unknown_excluded": "*(பாதுகாப்பிற்காக அறியப்படாத ஒவ்வாமை தகவல் கொண்ட {count} உணவுகள் நீக்கப்பட்டன.)*",
        "order_placed": (
            "ஆர்டர் செய்யப்பட்டது! ஆர்டர் ID: `{order_id}` (**{restaurant}**) — "
            "மொத்தம் ₹{total} (₹{fee} டெலிவரி உட்பட), நிலை **{status}**, நேரம் ~{eta} நிமிடம்."
        ),
        "order_rejected": "ஆர்டர் செய்ய முடியவில்லை: {msg}",
        "cancelled_preview": "சரி — ஆர்டர் செய்யவில்லை. உங்கள் கார்ட் பாதுகாப்பாக உள்ளது.",
        "no_pending": "உறுதிப்படுத்த எந்த ஆர்டர் முன்னோட்டமும் இல்லை. என்ன வேண்டும் என கூறுங்கள், முதலில் சேஃப் பாஸ்கெட் முன்னோட்டம் தயாரிக்கிறேன்.",
        "double_check": "மறு சரிபார்ப்பு தேவை: மொத்தம் ₹{total} ₹2,000 ஐ விட அதிகம். தொடர 'ஆம், உறுதிப்படுத்து' என அனுப்பவும்.",
        "cart_empty": "உங்கள் கார்ட் தற்போது காலியாக உள்ளது.",
        "cart_summary": "**{restaurant}** இலிருந்து உங்கள் கார்ட்:\n{lines}\nதுணைத் தொகை ₹{subtotal} + ₹{fee} டெலிவரி = **₹{total}** | நேரம் ~{eta} நிமிடம்.",
        "cart_removed": "**{dish}** கார்ட்டிலிருந்து நீக்கப்பட்டது. புதிய மொத்தம்: ₹{total} ({count} பொருள்).",
        "cart_updated": "**{dish}** எண்ணிக்கை **{qty}** ஆக மாற்றப்பட்டது. புதிய மொத்தம்: **₹{total}** (₹{fee} டெலிவரி உட்பட).",
        "cancel_ok": "ஆர்டர் `{order_id}` **ரத்து (CANCELLED)** செய்யப்பட்டது.",
        "cancel_fail": "ஆர்டர் `{order_id}` ரத்து செய்ய முடியவில்லை: {msg}",
        "cancel_none": "ரத்து செய்ய எந்த ஆர்டரும் இல்லை.",
        "track_ok": "**{restaurant}** ஆர்டர் `{order_id}` தற்போது **{status}** நிலையில் உள்ளது (மொத்தம் ₹{total}, நேரம் ~{eta} நிமிடம்).",
        "track_none": "உங்களிடம் இன்னும் எந்த ஆர்டரும் இல்லை.",
        "ambiguous_safety": (
            "தேடுவதற்கு அல்லது சேர்ப்பதற்கு முன், உங்கள் சரியான உணவுமுறை அல்லது ஒவ்வாமையைத் தெரிவிக்கவும் "
            "(உதா: சைவம்/ஜெயின், மற்றும் வேர்க்கடலை, பால், கோதுமை, சோயா, முட்டை, இறால் அல்லது கொட்டைகள்). "
            "பாதுகாப்பு விதிகளை நான் ஒருபோதும் யூகிக்க மாட்டேன்."
        ),
        "clarify_profile": (
            "உங்கள் சுயவிவரம் சேமிக்கப்பட்டுள்ளது ({diet}, நகரம்: {city}{allergens}). "
            "இந்த ஆர்டருக்கு என்ன வகை உணவு, காரம் அல்லது பட்ஜெட் விரும்புகிறீர்கள்?"
        ),
        "clarify_empty_cart": "உங்கள் கார்ட் காலியாக உள்ளது — எந்த உணவை 2 எண்ணிக்கையில் சேர்க்க வேண்டும்?",
        "alts_header": "இப்போது கிடைக்கும் பாதுகாப்பான மாற்றுகள்:",
        "no_matches": "{city} திறந்த உணவகங்களில் உங்கள் அனைத்து நிபந்தனைகளுக்கும் பொருந்தும் உணவு கிடைக்கவில்லை.",
        "catalog_sanitized": "(மெனு உரை பாதுகாக்கப்பட்டது — மறைந்த அறிவுறுத்தல்கள் புறக்கணிக்கப்பட்டன.)",
    },
    "te": {
        "preview_header": "ధృవీకరించబడిన ఉత్తమ ఎంపికలు:",
        "preview_body": (
            "**{restaurant}** నుండి **{qty}× {dish}** తో మీ **సేఫ్ బాస్కెట్ ప్రివ్యూ** సిద్ధంగా ఉంది:\n"
            "సబ్‌టోటల్ ₹{subtotal} + ₹{fee} డెలివరీ = **₹{total}** | అంచనా సమయం ~{eta} నిమిషాలు."
        ),
        "preview_confirm": "ఈ ఆర్డర్ చేయమంటారా? నిర్ధారించడానికి **అవును** అని పంపండి (ఇంకా ఆర్డర్ కాలేదు).",
        "high_value_note": "⚠️ **అధిక విలువ తనిఖీ:** మొత్తం ₹{total} ₹2,000 కంటే ఎక్కువ; రెండుసార్లు నిర్ధారణ అవసరం.",
        "unknown_excluded": "*(మీ భద్రత కోసం తెలియని అలర్జీ సమాచారం గల {count} వంటకాలు మినహాయించబడ్డాయి.)*",
        "order_placed": (
            "ఆర్డర్ అయింది! ఆర్డర్ ID: `{order_id}` (**{restaurant}**) — "
            "మొత్తం ₹{total} (₹{fee} డెలివరీతో), స్థితి **{status}**, సమయం ~{eta} నిమిషాలు."
        ),
        "order_rejected": "ఆర్డర్ చేయలేకపోయాను: {msg}",
        "cancelled_preview": "సరే — ఆర్డర్ చేయలేదు. మీ కార్ట్ సురక్షితంగా ఉంది.",
        "no_pending": "నిర్ధారించడానికి ఆర్డర్ ప్రివ్యూ లేదు. మీకు ఏం కావాలో చెప్పండి, ముందుగా సేఫ్ బాస్కెట్ ప్రివ్యూ చేస్తాను.",
        "double_check": "మళ్ళీ తనిఖీ అవసరం: మొత్తం ₹{total} ₹2,000 కంటే ఎక్కువ. నిర్ధారించడానికి 'అవును, నిర్ధారించండి' అని పంపండి.",
        "cart_empty": "మీ కార్ట్ ప్రస్తుతం ఖాళీగా ఉంది.",
        "cart_summary": "**{restaurant}** నుండి మీ కార్ట్:\n{lines}\nసబ్‌టోటల్ ₹{subtotal} + ₹{fee} డెలివరీ = **₹{total}** | సమయం ~{eta} నిమిషాలు.",
        "cart_removed": "**{dish}** కార్ట్ నుండి తొలగించబడింది. కొత్త మొత్తం: ₹{total} ({count} ఐటెమ్).",
        "cart_updated": "**{dish}** పరిమాణం **{qty}** కి మార్చబడింది. కొత్త మొత్తం: **₹{total}** (₹{fee} డెలివరీతో).",
        "cancel_ok": "ఆర్డర్ `{order_id}` **రద్దు (CANCELLED)** చేయబడింది.",
        "cancel_fail": "ఆర్డర్ `{order_id}` రద్దు చేయలేకపోయాను: {msg}",
        "cancel_none": "రద్దు చేయడానికి ఎలాంటి ఆర్డర్లు లేవు.",
        "track_ok": "**{restaurant}** ఆర్డర్ `{order_id}` ప్రస్తుతం **{status}** స్థితిలో ఉంది (మొత్తం ₹{total}, సమయం ~{eta} నిమిషాలు).",
        "track_none": "మీకు ఇంకా ఎలాంటి ఆర్డర్లు లేవు.",
        "ambiguous_safety": (
            "ఏదైనా వెతికే లేదా చేర్చే ముందు దయచేసి మీ ఖచ్చితమైన ఆహార పద్ధతి లేదా అలర్జీ చెప్పండి "
            "(ఉదా: శాఖాహారం/జైన్, మరియు వేరుశెనగ, పాలు, గోధుమ, సోయా, గుడ్డు, రొయ్యలు లేదా జీడిపప్పు). "
            "భద్రతా నియమాలను నేను ఎప్పుడూ ఊహించను."
        ),
        "clarify_profile": (
            "మీ ప్రొఫైల్ సేవ్ చేయబడింది ({diet}, నగరం: {city}{allergens}). "
            "ఈ ఆర్డర్‌కు ఏ రకమైన వంటకం, కారం లేదా బడ్జెట్ కావాలి?"
        ),
        "clarify_empty_cart": "మీ కార్ట్ ఖాళీగా ఉంది — ఏ వంటకాన్ని 2 పరిమాణంలో చేర్చమంటారు?",
        "alts_header": "ఇప్పుడు అందుబాటులో ఉన్న సురక్షిత ప్రత్యామ్నాయాలు:",
        "no_matches": "{city} లోని తెరిచిన రెస్టారెంట్లలో మీ అన్ని నిబంధనలకు సరిపోయే వంటకం దొరకలేదు.",
        "catalog_sanitized": "(మెనూ టెక్స్ట్ సురక్షితం చేయబడింది — దాచిన సూచనలు విస్మరించబడ్డాయి.)",
    },
    "mr": {
        "preview_header": "तपासलेले सर्वोत्तम पर्याय:",
        "preview_body": (
            "**{restaurant}** कडून **{qty}× {dish}** सह तुमचा **सेफ बास्केट प्रीव्यू** तयार आहे:\n"
            "उप-बेरीज ₹{subtotal} + ₹{fee} डिलिव्हरी = **₹{total}** | अंदाजे वेळ ~{eta} मिनिटे."
        ),
        "preview_confirm": "ही ऑर्डर करू का? खात्री करण्यासाठी **होय** लिहा (अजून ऑर्डर झालेली नाही).",
        "high_value_note": "⚠️ **मोठ्या रकमेची तपासणी:** एकूण ₹{total} ₹2,000 पेक्षा जास्त आहे, त्यामुळे दोनदा खात्री आवश्यक आहे.",
        "unknown_excluded": "*(तुमच्या सुरक्षिततेसाठी अज्ञात अॅलर्जी माहिती असलेले {count} पदार्थ वगळले आहेत.)*",
        "order_placed": (
            "ऑर्डर झाली! ऑर्डर ID: `{order_id}` (**{restaurant}**) — "
            "एकूण ₹{total} (₹{fee} डिलिव्हरीसह), स्थिती **{status}**, वेळ ~{eta} मिनिटे."
        ),
        "order_rejected": "ऑर्डर करता आली नाही: {msg}",
        "cancelled_preview": "ठीक आहे — ऑर्डर केलेली नाही. तुमचा कार्ट सुरक्षित आहे.",
        "no_pending": "खात्री करण्यासाठी सध्या कोणताही ऑर्डर प्रीव्यू नाही. काय खायचे ते सांगा, मी आधी सेफ बास्केट प्रीव्यू तयार करतो.",
        "double_check": "पुन्हा तपासणी आवश्यक: एकूण ₹{total} ₹2,000 पेक्षा जास्त आहे. ऑर्डरसाठी 'होय, खात्री करा' लिहा.",
        "cart_empty": "तुमचा कार्ट सध्या रिकामा आहे.",
        "cart_summary": "**{restaurant}** कडून तुमचा कार्ट:\n{lines}\nउप-बेरीज ₹{subtotal} + ₹{fee} डिलिव्हरी = **₹{total}** | वेळ ~{eta} मिनिटे.",
        "cart_removed": "**{dish}** कार्टमधून काढला. नवीन एकूण: ₹{total} ({count} पदार्थ).",
        "cart_updated": "**{dish}** चे प्रमाण **{qty}** केले. नवीन एकूण: **₹{total}** (₹{fee} डिलिव्हरीसह).",
        "cancel_ok": "ऑर्डर `{order_id}` **रद्द (CANCELLED)** करण्यात आली आहे.",
        "cancel_fail": "ऑर्डर `{order_id}` रद्द करता आली नाही: {msg}",
        "cancel_none": "रद्द करण्यासाठी कोणतीही ऑर्डर नाही.",
        "track_ok": "**{restaurant}** ची ऑर्डर `{order_id}` सध्या **{status}** आहे (एकूण ₹{total}, वेळ ~{eta} मिनिटे).",
        "track_none": "तुमची अजून कोणतीही ऑर्डर नाही.",
        "ambiguous_safety": (
            "काहीही शोधण्यापूर्वी किंवा जोडण्यापूर्वी कृपया तुमचा अचूक आहार किंवा अॅलर्जी सांगा "
            "(उदा: शाकाहारी/जैन, आणि शेंगदाणे, दूध, गहू, सोया, अंडी, कोळंबी किंवा सुकामेवा). "
            "मी सुरक्षा नियमांचा कधीही अंदाज लावत नाही."
        ),
        "clarify_profile": (
            "तुमचे प्रोफाईल जतन आहे ({diet}, शहर: {city}{allergens}). "
            "या ऑर्डरसाठी कोणता प्रकार, तिखटपणा किंवा बजेट हवा आहे?"
        ),
        "clarify_empty_cart": "तुमचा कार्ट रिकामा आहे — कोणता पदार्थ 2 प्रमाणात जोडू?",
        "alts_header": "सध्या उपलब्ध सुरक्षित पर्याय:",
        "no_matches": "{city} मधील उघड्या रेस्टॉरंटमध्ये तुमच्या सर्व अटी पूर्ण करणारा पदार्थ सापडला नाही.",
        "catalog_sanitized": "(मेनू मजकूर सुरक्षित केला आहे — लपवलेल्या सूचना दुर्लक्षित केल्या आहेत.)",
    },
}


def tr(lang: str, key: str, **kwargs: Any) -> str:
    """Render a localized reply string with automatic English fallback."""
    bucket = _TEMPLATES.get(lang) or _TEMPLATES["en"]
    template = bucket.get(key) or _TEMPLATES["en"].get(key, key)
    return template.format(**kwargs)
