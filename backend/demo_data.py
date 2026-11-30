"""Sample patient and sample doctor report used in demo mode (no API keys).

The receptionist flow asks five things: name, age, gender, problem, duration.
ALL non-English strings here are NOT reviewed by native speakers.
See TRANSLATION_REVIEW.md.
"""

SAMPLE_REPORT_EN = {"name": "Raju", "age": "35", "gender": "Male",
                    "problem": "Fever and body pain", "duration": "For 3 days"}

# What the "sample patient" says, per language, in question order:
# [name, age, gender, problem, duration]
SAMPLE_PATIENT = {
    "te": ["రాజు", "ముప్పై ఐదు", "పురుషుడు", "జ్వరం, ఒళ్ళు నొప్పులు", "మూడు రోజుల నుంచి"],
    "ta": ["ராஜு", "முப்பத்து ஐந்து", "ஆண்", "காய்ச்சல், உடம்பு வலி", "மூன்று நாட்களாக"],
    "or": ["ରାଜୁ", "ପଇଁତିରିଶ", "ପୁରୁଷ", "ଜ୍ୱର ଓ ଶରୀର ଯନ୍ତ୍ରଣା", "ତିନି ଦିନ ହେଲା"],
    "mr": ["राजू", "पस्तीस", "पुरुष", "ताप आणि अंगदुखी", "तीन दिवसांपासून"],
    "ml": ["രാജു", "മുപ്പത്തിയഞ്ച്", "പുരുഷൻ", "പനിയും ശരീരവേദനയും", "മൂന്ന് ദിവസമായി"],
    "kn": ["ರಾಜು", "ಮೂವತ್ತೈದು", "ಪುರುಷ", "ಜ್ವರ ಮತ್ತು ಮೈ ಕೈ ನೋವು", "ಮೂರು ದಿನಗಳಿಂದ"],
}
SAMPLE_PATIENT_EN = ["Raju", "35", "Male", "Fever and body pain", "For 3 days"]

# What the sample doctor "says" in demo mode.
SAMPLE_DOCTOR_TRANSCRIPT = (
    "Paracetamol five hundred milligrams three times a day after breakfast, lunch and dinner "
    "for three days. Drink plenty of fluids. Come back if the fever continues."
)

SAMPLE_DRAFT = {
    "summary": "Fever with body pain for 3 days; advised paracetamol, fluids and review if fever persists.",
    "advice": [
        "Paracetamol 500 mg, three times a day, after breakfast, lunch and dinner, for 3 days",
        "Drink plenty of fluids",
        "Return if the fever continues",
    ],
    "medicines": [
        {"name": "Paracetamol", "dose": "500 mg", "times_per_day": "3",
         "when": "After breakfast, lunch and dinner", "days": "3"}
    ],
    "follow_up": "Return to the clinic if the fever continues.",
    "explain": "You have fever and body pain. Take one Paracetamol 500 mg tablet three times a day, "
               "after food, for three days. Drink plenty of water. Come back if the fever does not go away.",
}

# English sentence -> translation, per language. Used only when no Sarvam key is available.
_WHEN = "After breakfast, lunch and dinner"
_FU = "Return to the clinic if the fever continues."
_EX = SAMPLE_DRAFT["explain"]
_A1, _A2, _A3 = SAMPLE_DRAFT["advice"]

DEMO_TRANSLATIONS = {
    "te": {
        _A1: "పారాసిటమాల్ 500 mg — రోజుకు మూడు సార్లు, ఉదయం, మధ్యాహ్నం, రాత్రి భోజనం తర్వాత, మూడు రోజులు",
        _A2: "నీరు, మజ్జిగ బాగా తాగండి",
        _A3: "జ్వరం తగ్గకపోతే మళ్ళీ ఆసుపత్రికి రండి",
        _WHEN: "ఉదయం, మధ్యాహ్నం, రాత్రి భోజనం తర్వాత",
        _FU: "జ్వరం తగ్గకపోతే మళ్ళీ ఆసుపత్రికి రండి.",
        _EX: "మీకు జ్వరం, ఒళ్ళు నొప్పులు ఉన్నాయి. పారాసిటమాల్ 500 mg టాబ్లెట్ రోజుకు మూడు సార్లు, "
             "భోజనం తర్వాత, మూడు రోజులు తీసుకోండి. నీరు బాగా తాగండి. జ్వరం తగ్గకపోతే మళ్ళీ రండి.",
    },
    "ta": {
        _A1: "பாராசிட்டமால் 500 mg — ஒரு நாளைக்கு மூன்று முறை, காலை, மதியம், இரவு உணவுக்குப் பிறகு, மூன்று நாட்கள்",
        _A2: "நிறைய தண்ணீர் மற்றும் திரவங்கள் குடியுங்கள்",
        _A3: "காய்ச்சல் குறையவில்லை என்றால் மீண்டும் மருத்துவமனைக்கு வாருங்கள்",
        _WHEN: "காலை, மதியம், இரவு உணவுக்குப் பிறகு",
        _FU: "காய்ச்சல் குறையவில்லை என்றால் மீண்டும் மருத்துவமனைக்கு வாருங்கள்.",
        _EX: "உங்களுக்கு காய்ச்சலும் உடம்பு வலியும் இருக்கிறது. பாராசிட்டமால் 500 mg மாத்திரையை "
             "ஒரு நாளைக்கு மூன்று முறை, சாப்பாட்டுக்குப் பிறகு, மூன்று நாட்கள் எடுத்துக்கொள்ளுங்கள். "
             "நிறைய தண்ணீர் குடியுங்கள். காய்ச்சல் குறையவில்லை என்றால் மீண்டும் வாருங்கள்.",
    },
    "or": {
        _A1: "ପାରାସିଟାମୋଲ 500 mg — ଦିନକୁ ତିନି ଥର, ସକାଳ, ଦିନ, ରାତି ଖାଇବା ପରେ, ତିନି ଦିନ",
        _A2: "ଅଧିକ ପାଣି ଓ ତରଳ ପଦାର୍ଥ ପିଅନ୍ତୁ",
        _A3: "ଜ୍ୱର କମିଲେ ନାହିଁ ତେବେ ପୁଣି ଡାକ୍ତରଖାନାକୁ ଆସନ୍ତୁ",
        _WHEN: "ସକାଳ, ଦିନ, ରାତି ଖାଇବା ପରେ",
        _FU: "ଜ୍ୱର କମିଲେ ନାହିଁ ତେବେ ପୁଣି ଡାକ୍ତରଖାନାକୁ ଆସନ୍ତୁ।",
        _EX: "ଆପଣଙ୍କୁ ଜ୍ୱର ଓ ଶରୀର ଯନ୍ତ୍ରଣା ଅଛି। ପାରାସିଟାମୋଲ 500 mg ବଟିକା ଦିନକୁ ତିନି ଥର, "
             "ଖାଇବା ପରେ, ତିନି ଦିନ ନିଅନ୍ତୁ। ଅଧିକ ପାଣି ପିଅନ୍ତୁ। ଜ୍ୱର କମିଲେ ନାହିଁ ତେବେ ପୁଣି ଆସନ୍ତୁ।",
    },
    "mr": {
        _A1: "पॅरासिटामॉल 500 mg — दिवसातून तीन वेळा, सकाळी, दुपारी, रात्री जेवणानंतर, तीन दिवस",
        _A2: "भरपूर पाणी आणि द्रवपदार्थ प्या",
        _A3: "ताप कमी झाला नाही तर पुन्हा दवाखान्यात या",
        _WHEN: "सकाळी, दुपारी, रात्री जेवणानंतर",
        _FU: "ताप कमी झाला नाही तर पुन्हा दवाखान्यात या.",
        _EX: "तुम्हाला ताप आणि अंगदुखी आहे. पॅरासिटामॉल 500 mg गोळी दिवसातून तीन वेळा, "
             "जेवणानंतर, तीन दिवस घ्या. भरपूर पाणी प्या. ताप कमी झाला नाही तर पुन्हा या.",
    },
    "ml": {
        _A1: "പാരസെറ്റമോൾ 500 mg — ദിവസം മൂന്ന് തവണ, രാവിലെ, ഉച്ചയ്ക്ക്, രാത്രി ഭക്ഷണത്തിന് ശേഷം, മൂന്ന് ദിവസം",
        _A2: "ധാരാളം വെള്ളവും ദ്രാവകങ്ങളും കുടിക്കുക",
        _A3: "പനി കുറഞ്ഞില്ലെങ്കിൽ വീണ്ടും ആശുപത്രിയിൽ വരൂ",
        _WHEN: "രാവിലെ, ഉച്ചയ്ക്ക്, രാത്രി ഭക്ഷണത്തിന് ശേഷം",
        _FU: "പനി കുറഞ്ഞില്ലെങ്കിൽ വീണ്ടും ആശുപത്രിയിൽ വരൂ.",
        _EX: "നിങ്ങൾക്ക് പനിയും ശരീരവേദനയും ഉണ്ട്. പാരസെറ്റമോൾ 500 mg ഗുളിക ദിവസം മൂന്ന് തവണ, "
             "ഭക്ഷണത്തിന് ശേഷം, മൂന്ന് ദിവസം കഴിക്കുക. ധാരാളം വെള്ളം കുടിക്കുക. "
             "പനി കുറഞ്ഞില്ലെങ്കിൽ വീണ്ടും വരൂ.",
    },
    "kn": {
        _A1: "ಪ್ಯಾರಾಸಿಟಮಾಲ್ 500 mg — ದಿನಕ್ಕೆ ಮೂರು ಬಾರಿ, ಬೆಳಿಗ್ಗೆ, ಮಧ್ಯಾಹ್ನ, ರಾತ್ರಿ ಊಟದ ನಂತರ, ಮೂರು ದಿನ",
        _A2: "ಹೆಚ್ಚು ನೀರು ಮತ್ತು ದ್ರವ ಪದಾರ್ಥಗಳನ್ನು ಕುಡಿಯಿರಿ",
        _A3: "ಜ್ವರ ಕಡಿಮೆಯಾಗದಿದ್ದರೆ ಮತ್ತೆ ಆಸ್ಪತ್ರೆಗೆ ಬನ್ನಿ",
        _WHEN: "ಬೆಳಿಗ್ಗೆ, ಮಧ್ಯಾಹ್ನ, ರಾತ್ರಿ ಊಟದ ನಂತರ",
        _FU: "ಜ್ವರ ಕಡಿಮೆಯಾಗದಿದ್ದರೆ ಮತ್ತೆ ಆಸ್ಪತ್ರೆಗೆ ಬನ್ನಿ.",
        _EX: "ನಿಮಗೆ ಜ್ವರ ಮತ್ತು ಮೈ ಕೈ ನೋವು ಇದೆ. ಪ್ಯಾರಾಸಿಟಮಾಲ್ 500 mg ಮಾತ್ರೆ ದಿನಕ್ಕೆ ಮೂರು ಬಾರಿ, "
             "ಊಟದ ನಂತರ, ಮೂರು ದಿನ ತೆಗೆದುಕೊಳ್ಳಿ. ಹೆಚ್ಚು ನೀರು ಕುಡಿಯಿರಿ. "
             "ಜ್ವರ ಕಡಿಮೆಯಾಗದಿದ್ದರೆ ಮತ್ತೆ ಬನ್ನಿ.",
    },
}
