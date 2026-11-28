"""Reviewed, multilingual excerpts and links used by the retrieval pipeline."""
import hashlib
import os
import re
from functools import lru_cache

import faiss
import numpy as np
from langchain_core.documents import Document

LANGS = ("en", "hi", "te")
REVIEWED = "2026-11-28"


def local(en, hi, te):
    return dict(zip(LANGS, (en, hi, te)))


def entry(key, group, title, agency, url, tags, body, **extra):
    return dict(id=key, group=group, title=title, agency=agency, url=url, tags=tags,
                body=body, reviewed_at=REVIEWED, source_updated_at=extra.pop("source_updated_at", None), **extra)


RECORDS = [
    entry("wages", "rights", "Code on Wages, 2019 · §§ 17, 45 & 59", "Ministry of Labour & Employment",
          "https://www.labour.gov.in/static/uploads/2025/06/c328da14bbb15fc4ad571dc33e7a4ab3.pdf",
          "unpaid wages salary overtime deduction payment contractor employer pay money pending minimum delayed काम मजदूरी वेतन तनख्वाह पैसे नहीं दो महीने పని జీతం వేతనం ఇవ్వలేదు కూలి రెండు నెలలుగా",
          local("The Code sets deadlines for wage payments and provides a claims process. Keep copies of attendance, messages, wage records and any written agreement. If safe, request payment in writing and ask the labour office which authority handles your case.",
                "वेतन संहिता में वेतन देने की समय-सीमा और दावा करने की प्रक्रिया है। हाज़िरी, संदेश, वेतन के रिकॉर्ड और समझौते की प्रतियाँ रखें। सुरक्षित हो तो लिखित रूप में भुगतान माँगें और श्रम कार्यालय से पूछें कि दावा कहाँ दें।",
                "వేతనాల చట్టం జీతం చెల్లించే గడువులను, క్లెయిమ్ చేసే విధానాన్ని చెబుతుంది. హాజరు, సందేశాలు, జీతపు రికార్డులు, ఒప్పందం కాపీలు ఉంచుకోండి. సురక్షితమైతే జీతం చెల్లించాలని రాతపూర్వకంగా అడగండి. ఫిర్యాదు ఎక్కడ ఇవ్వాలో కార్మిక శాఖను అడగండి."),
          source_updated_at="2019-08-08"),
    entry("minimum", "rights", "Minimum wages · Ministry FAQ on the Code on Wages",
          "Ministry of Labour & Employment",
          "https://www.labour.gov.in/static/uploads/2026/01/bc6ce1b10f6e3311e78497072ca58686.pdf",
          "minimum wages minimum wage rate floor salary न्यूनतम वेतन न्यूनतम मजदूरी కనీస వేతనం కనీస జీతం",
          local("Minimum-wage rates are set by the appropriate central or state government. Ask the labour office for the latest notification that applies to your workplace and type of work.",
                "न्यूनतम वेतन दर संबंधित केंद्र या राज्य सरकार तय करती है। काम की जगह और काम की श्रेणी पर लागू नवीनतम अधिसूचना श्रम कार्यालय से माँगें।",
                "కనీస వేతన రేట్లను సంబంధిత కేంద్ర లేదా రాష్ట్ర ప్రభుత్వం నిర్ణయిస్తుంది. మీ పనిస్థలానికి, పని రకానికి వర్తించే తాజా ఉత్తర్వును కార్మిక శాఖను అడగండి.")),
    entry("samadhan", "rights", "SAMADHAN grievance portal", "Ministry of Labour & Employment",
          "https://apps.labour.gov.in/state-samadhan/", "unpaid wages overtime complaint grievance deduction मजदूरी शिकायत జీతం ఫిర్యాదు",
          local("SAMADHAN lists wage delays, deductions and overtime claims. Check with the labour office for the filing route that applies to your workplace.",
                "समाधान पोर्टल पर वेतन में देरी, कटौती और ओवरटाइम के दावे सूचीबद्ध हैं। अपने कार्यस्थल के लिए सही प्रक्रिया श्रम कार्यालय से पूछें।",
                "సమాధాన్ పోర్టల్‌లో జీతం ఆలస్యం, కోతలు, ఓవర్‌టైమ్ క్లెయిమ్‌లు ఉన్నాయి. మీ పనిస్థలానికి వర్తించే విధానాన్ని కార్మిక శాఖతో నిర్ధారించుకోండి.")),
    entry("nalsa", "rights", "Free legal aid · 15100", "National Legal Services Authority",
          "https://nalsa.gov.in/faqs/", "lawyer legal aid help harassment unsafe labour complaint वकील कानूनी मदद న్యాయ సహాయం వేధింపు",
          local("Call NALSA on 15100 or contact your District Legal Services Authority to ask about eligibility for free legal assistance.",
                "मुफ़्त कानूनी सहायता की पात्रता पूछने के लिए नालसा के 15100 पर कॉल करें या जिला विधिक सेवा प्राधिकरण से संपर्क करें।",
                "ఉచిత న్యాయ సహాయం పొందే అర్హత గురించి నల్సా 15100కు కాల్ చేయండి లేదా జిల్లా న్యాయ సేవా సంస్థను సంప్రదించండి.")),
    entry("posh", "rights", "Sexual harassment at work · Act, 2013, §§ 6 & 9", "Ministry of Women & Child Development",
          "https://www.wcd.gov.in/public/documents/uploaded/1710219823.pdf",
          "sexual harassment workplace unwanted sexual touching यौन उत्पीड़न लैंगिक उत्पीड़न లైంగిక వేధింపులు",
          local("For workplace sexual harassment, a woman may approach the Internal Committee or, for cases such as a complaint against the employer or an establishment with fewer than ten workers, the district Local Committee. The committee can help put the complaint in writing.",
                "कार्यस्थल पर यौन उत्पीड़न होने पर महिला आंतरिक समिति से संपर्क कर सकती है। नियोक्ता के विरुद्ध शिकायत या दस से कम कामगारों वाले प्रतिष्ठान के मामले में ज़िला स्थानीय समिति से संपर्क किया जा सकता है। समिति शिकायत लिखने में मदद कर सकती है।",
                "పనిస్థలంలో లైంగిక వేధింపులపై మహిళ అంతర్గత కమిటీని సంప్రదించవచ్చు. యజమానిపై ఫిర్యాదు లేదా పది మంది కంటే తక్కువ కార్మికులున్న సంస్థ విషయంలో జిల్లా స్థానిక కమిటీని సంప్రదించవచ్చు. ఫిర్యాదును రాయడంలో కమిటీ సహాయం చేయగలదు.")),
    entry("erss", "emergency", "Emergency Response Support System · 112", "Ministry of Home Affairs",
          "https://www.mha.gov.in/index.php/hi/nirbhayaerss-section", "emergency danger violence attack trapped accident immediate हमला मार धमकी घायल ప్రమాదం దాడి గాయం",
          local("If you are in immediate danger or someone needs urgent medical help, call 112. Move to a safer place if you can do so safely.",
                "तुरंत ख़तरा हो या किसी को तत्काल चिकित्सा सहायता चाहिए तो 112 पर कॉल करें। सुरक्षित हो तो किसी सुरक्षित जगह पर जाएँ।",
                "తక్షణ ప్రమాదం లేదా అత్యవసర వైద్య సహాయం అవసరమైతే 112కు కాల్ చేయండి. వీలైతే సురక్షిత ప్రాంతానికి వెళ్లండి.")),
    entry("eshram", "scheme", "e-Shram registration", "Ministry of Labour & Employment",
          "https://eshram.gov.in/e-shram-objectives", "scheme registration unorganised migrant domestic construction daily wage farmer e-shram eshram ई श्रम ई-श्रम ईश्रम योजना पंजीकरण ఈ శ్రమ్ ఈ-శ్రమ్ అసంఘటిత పథకం",
          local("A national registry for eligible unorganised workers that helps connect workers with welfare services.",
                "पात्र असंगठित कामगारों को कल्याण सेवाओं से जोड़ने वाली राष्ट्रीय रजिस्ट्री।",
                "అర్హత గల అసంఘటిత కార్మికులను సంక్షేమ సేవలతో కలిపే జాతీయ రిజిస్ట్రేషన్."),
          apply="https://register.eshram.gov.in/",
          eligible=local("Unorganised workers aged 16–59. Check official exclusions for EPFO, ESIC, government-funded NPS and income taxpayers.", "16–59 वर्ष के असंगठित कामगार। ईपीएफओ, ईएसआईसी, सरकारी एनपीएस और आयकर से जुड़ी शर्तें आधिकारिक पोर्टल पर देखें।", "16–59 ఏళ్ల అసంఘటిత కార్మికులు. ఈపీఎఫ్‌ఓ, ఈఎస్‌ఐసీ, ప్రభుత్వ ఎన్‌పీఎస్, ఆదాయపు పన్ను మినహాయింపులను పోర్టల్‌లో చూడండి."),
          documents=local("Aadhaar, Aadhaar-linked mobile and savings account details with IFSC. If your mobile is not linked, ask a CSC for biometric registration.", "आधार, आधार से जुड़ा मोबाइल और आईएफएससी सहित बचत खाते का विवरण। मोबाइल लिंक न हो तो सीएससी पर बायोमेट्रिक पंजीकरण पूछें।", "ఆధార్, ఆధార్‌తో అనుసంధానమైన మొబైల్, ఐఎఫ్‌ఎస్‌సీతో పొదుపు ఖాతా వివరాలు. మొబైల్ లింక్ లేకపోతే బ‌యోమెట్రిక్ నమోదు కోసం సీఎస్‌సీని అడగండి.")),
    entry("pension", "scheme", "PM Shram Yogi Maan-Dhan", "Press Information Bureau · Ministry of Labour",
          "https://www.pib.gov.in/PressReleasePage.aspx?PRID=2293891&lang=2", "pension retirement maandhan unorganised age pension योजना पेंशन పింఛను పెన్షన్",
          local("A voluntary contributory pension for eligible unorganised workers, with ₹3,000 per month from age 60 under the scheme.",
                "पात्र असंगठित कामगारों की स्वैच्छिक अंशदायी पेंशन। योजना के तहत 60 वर्ष से ₹3,000 मासिक।",
                "అర్హత గల అసంఘటిత కార్మికుల స్వచ్ఛంద చందా పింఛను. పథకం ప్రకారం 60 ఏళ్ల నుంచి నెలకు ₹3,000."),
          apply="https://maandhan.in/", source_updated_at="2026-08-03",
          eligible=local("Unorganised workers aged 18–40 earning ₹15,000 a month or less. Check EPFO, ESIC, NPS and income tax exclusions.", "18–40 वर्ष के असंगठित कामगार जिनकी मासिक आय ₹15,000 तक हो। ईपीएफओ, ईएसआईसी, एनपीएस और आयकर की शर्तें देखें।", "నెలకు ₹15,000 వరకు సంపాదించే 18–40 ఏళ్ల అసంఘటిత కార్మికులు. ఈపీఎఫ్‌ఓ, ఈఎస్‌ఐసీ, ఎన్‌పీఎస్, ఆదాయపు పన్ను నిబంధనలు చూడండి."),
          documents=local("Aadhaar, mobile number and savings or Jan Dhan bank account with IFSC.", "आधार, मोबाइल नंबर और आईएफएससी सहित बचत या जनधन खाता।", "ఆధార్, మొబైల్ నంబర్, ఐఎఫ్‌ఎస్‌సీతో పొదుపు లేదా జన్‌ధన్ ఖాతా.")),
    entry("construction", "scheme", "Telangana Construction Workers Welfare Board", "Telangana Labour Department",
          "https://khammam.telangana.gov.in/khammam-district-labour-department/", "telangana hyderabad construction builder site welfare bocw निर्माण तेलंगाना తెలంగాణ నిర్మాణ హైదరాబాద్",
          local("Welfare registration for construction workers in Telangana. Confirm the local process with the labour office.", "तेलंगाना के निर्माण कामगारों का कल्याण पंजीकरण। स्थानीय श्रम कार्यालय से प्रक्रिया पूछें।", "తెలంగాణ నిర్మాణ కార్మికుల సంక్షేమ నమోదు. స్థానిక కార్మిక శాఖలో విధానం తెలుసుకోండి."),
          apply="https://meeseva.telangana.gov.in/meeseva/home.htm",
          eligible=local("The district labour department lists at least 90 days of construction work in the preceding 12 months. Confirm your eligibility locally.", "जिला श्रम विभाग पिछले 12 महीनों में कम से कम 90 दिन निर्माण कार्य बताता है। स्थानीय कार्यालय से पात्रता पूछें।", "గత 12 నెలల్లో కనీసం 90 రోజులు నిర్మాణ పని చేసినట్లు జిల్లా కార్మిక శాఖ పేర్కొంది. అర్హతను స్థానికంగా నిర్ధారించండి."),
          documents=local("Ask the local office which identity, age and construction work proofs it accepts.", "स्थानीय कार्यालय से पहचान, उम्र और निर्माण कार्य के स्वीकार्य प्रमाण पूछें।", "గుర్తింపు, వయస్సు, నిర్మాణ పని కోసం ఏ రుజువులు తీసుకుంటారో స్థానిక కార్యాలయాన్ని అడగండి.")),
    entry("epfo", "rights", "EPF Passbook & Claim Status", "Employees’ Provident Fund Organisation",
          "https://www.passbook.epfindia.gov.in/MemberPassBook/login", "epf pf epfo provident contribution uan पीएफ कटौती పీఎఫ్",
          local("If you are an EPF member, check credited contributions and claim status on the official EPFO portal. Compare your passbook to your payslips.",
                "ईपीएफ सदस्य आधिकारिक पोर्टल पर जमा अंशदान और दावे की स्थिति देखें और पासबुक को वेतन पर्ची से मिलाएँ।",
                "ఈపీఎఫ్ సభ్యులైతే అధికారిక పోర్టల్‌లో జమలు, క్లెయిమ్ స్థితిని చూసి జీతపు స్లిప్పులతో పోల్చండి.")),
    entry("esic", "rights", "Employees’ State Insurance Scheme · Standard Note", "Employees’ State Insurance Corporation",
          "https://nta.esic.gov.in/attachments/publicationfile/Standard_Note_on_Employees_State_Insurance_Scheme_as_on_01_01_2025_English_1757940841.pdf",
          "esic esi injury sickness medical insurance work accident coverage ईएसआई चोट बीमा ఈఎస్ఐ బీమా ప్రమాదం",
          local("Employees insured under ESI can ask ESIC about medical care and cash benefits for qualifying sickness or employment injury. Confirm your insurance status and applicable conditions.",
                "ईएसआई बीमित कामगार बीमारी या कार्यस्थल की चोट पर चिकित्सा और नकद लाभ की शर्तें ईएसआईसी से पूछ सकते हैं।",
                "ఈఎస్‌ఐ బీమా ఉన్నవారు అనారోగ్యం లేదా పనిలో గాయం విషయంలో వైద్య, నగదు ప్రయోజనాల గురించి ఈఎస్‌ఐసీని అడగవచ్చు."),
          source_updated_at="2025-01-01"),
]
BY_ID = {row["id"]: row for row in RECORDS}


def public(row, lang):
    return {key: value[lang] if isinstance(value, dict) else value
            for key, value in row.items() if key != "tags"}


def hashed(inputs):
    vectors = np.zeros((len(inputs), 4096), dtype="float32")
    for i, value in enumerate(inputs):
        for word in re.findall(r"[^\s\W]+|[\u0900-\u0dff]+", value.lower(), re.UNICODE):
            grams = [word] + [word[j:j + 3] for j in range(len(word) - 2)]
            for gram in grams:
                slot = int.from_bytes(hashlib.blake2b(gram.encode(), digest_size=4).digest(), "little")
                vectors[i, slot % 4096] += 2 if gram == word else 0.35
    faiss.normalize_L2(vectors)
    return vectors


@lru_cache(maxsize=1)
def index():
    docs = [Document(page_content=f'{row["tags"]} {row["title"]} {body}', metadata={"id": row["id"]})
            for row in RECORDS for body in row["body"].values()]
    encode_docs = encode_query = hashed
    if name := os.getenv("EMBEDDING_MODEL"):
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer(name)
        def encode(values, prefix):
            inputs = [f"{prefix}: {value}" for value in values] if "e5" in name.lower() else values
            return model.encode(inputs, normalize_embeddings=True, convert_to_numpy=True)
        encode_docs = lambda values: encode(values, "passage")
        encode_query = lambda values: encode(values, "query")
    vectors = encode_docs([doc.page_content for doc in docs])
    db = faiss.IndexFlatIP(vectors.shape[1])
    db.add(vectors)
    return docs, db, encode_query


def retrieve(query, group, limit=3):
    docs, db, encode = index()
    scores, indexes = db.search(encode([query]), len(docs))
    matches = {}
    for score, offset in zip(scores[0], indexes[0]):
        row = BY_ID[docs[offset].metadata["id"]]
        if row["group"] == group and score > 0.09:
            matches.setdefault(row["id"], row)
    return list(matches.values())[:limit]
