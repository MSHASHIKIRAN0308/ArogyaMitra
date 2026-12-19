"""
Medicine Identity Resolution Engine & Verified Indian/International Reference Catalog.

Provides deterministic identity resolution before calling external US labeling APIs
(openFDA / DailyMed), supporting common Indian brands, combination formulations,
generic names, and spelling normalization.

Safety Guarantees:
- Never invents medicine identities or uses.
- Strength alone (e.g., "200mg") is never sufficient to identify a medicine.
- Uncertain OCR strings (e.g., "Ari ven") are NEVER silently converted to a confirmed brand;
  plausible matches are returned only as `possible_match` candidates requiring confirmation.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import List, Literal, Optional, Tuple

from app.schemas.prescription import ConfidenceLevel, MedicineCandidateMatch


@dataclass(frozen=True)
class ParsedMedicineQuery:
    original_text: str
    cleaned_name: str
    normalized_name: str
    strength: Optional[str]
    dosage_form: Optional[str]


@dataclass(frozen=True)
class ReferenceMedicineEntry:
    generic_name: str
    active_ingredients: Tuple[str, ...]
    brand_names: Tuple[str, ...]
    aliases: Tuple[str, ...]
    category: str
    approved_uses: str
    how_it_works: str
    common_side_effects: str
    precautions: str
    interaction_warnings: str
    storage_information: str
    source_name: str
    source_url: str
    common_strengths: Tuple[str, ...] = field(default_factory=tuple)


# Verified reference entries grounded in NLEM India / MoHFW, CDSCO, WHO EML, and MedlinePlus/DailyMed.
VERIFIED_MEDICINE_CATALOG: Tuple[ReferenceMedicineEntry, ...] = (
    ReferenceMedicineEntry(
        generic_name="Paracetamol (Acetaminophen)",
        active_ingredients=("Paracetamol (Acetaminophen)",),
        brand_names=("Dolo 650", "Dolo", "Crocin", "Calpol", "Pacimol", "Tylenol"),
        aliases=("paracetamol", "acetaminophen", "pcm", "dolo", "crocin", "calpol", "pacimol"),
        category="Analgesic & Antipyretic",
        approved_uses="Used to relieve fever and mild-to-moderate pain such as headache, body aches, toothache, muscle pain, and menstrual cramps.",
        how_it_works="Acts mainly in the central nervous system to reduce pain signals and reset the brain's temperature-regulating center (hypothalamus) to lower fever.",
        common_side_effects="Usually well tolerated at recommended doses. Rare side effects include allergic skin rash or nausea.",
        precautions="Avoid exceeding the maximum daily dose or combining multiple medicines containing paracetamol, as overdose can cause serious liver injury. Use extra caution with liver disease or heavy alcohol use.",
        interaction_warnings="Increased liver risk with chronic alcohol use or other hepatotoxic drugs; high repeated doses can enhance warfarin blood-thinning effect.",
        storage_information="Store below 25°C–30°C in a dry place, out of reach of children.",
        source_name="WHO EML / NLEM India / MedlinePlus",
        source_url="https://medlineplus.gov/druginfo/meds/a681004.html",
        common_strengths=("500 mg", "650 mg", "125 mg/5 ml", "250 mg/5 ml"),
    ),
    ReferenceMedicineEntry(
        generic_name="Amoxicillin + Clavulanic Acid",
        active_ingredients=("Amoxicillin", "Clavulanic Acid"),
        brand_names=("Augmentin", "Augmentin 625 Duo", "Moxikind-CV", "Clavam", "Amoxyclav"),
        aliases=("amoxicillin clavulanate", "co-amoxiclav", "amoxycillin clavulanic acid", "augmentin", "clavam", "moxikind cv", "amoxyclav"),
        category="Beta-lactam Antibiotic + Beta-lactamase Inhibitor",
        approved_uses="Prescription antibiotic used to treat confirmed or strongly suspected bacterial infections (such as certain sinus, ear, respiratory, urinary tract, and skin infections). Does not treat viral infections like the common cold or flu.",
        how_it_works="Amoxicillin kills susceptible bacteria by blocking cell-wall formation, while clavulanic acid blocks bacterial enzymes (beta-lactamases) that would otherwise deactivate amoxicillin.",
        common_side_effects="Diarrhoea, nausea, stomach upset, vomiting, skin rash, or oral/vaginal yeast infections.",
        precautions="Avoid if allergic to penicillins or cephalosporins. Seek prompt medical attention for severe rash, swelling, breathing difficulty, or persistent watery/bloody diarrhoea.",
        interaction_warnings="May interact with anticoagulants (warfarin), methotrexate, and probenecid. Complete the full course prescribed by your doctor.",
        storage_information="Store tablets in a cool, dry place below 25°C; reconstituted liquid suspensions usually require refrigeration.",
        source_name="WHO EML / NLEM India / DailyMed",
        source_url="https://medlineplus.gov/druginfo/meds/a685024.html",
        common_strengths=("375 mg", "625 mg", "1000 mg"),
    ),
    ReferenceMedicineEntry(
        generic_name="Pantoprazole + Domperidone",
        active_ingredients=("Pantoprazole", "Domperidone"),
        brand_names=("Pan-D", "Pantocid D", "Pantocid DSR", "Pantodac DSR", "Rabium DSR"),
        aliases=("pan d", "pantocid d", "pantocid dsr", "pantoprazole domperidone", "pantodac dsr", "pan-d"),
        category="Proton Pump Inhibitor (PPI) + Prokinetic / Antiemetic",
        approved_uses="Commonly prescribed in India for gastroesophageal reflux disease (GERD/acid reflux), acidity, heartburn, nausea, and upper abdominal fullness.",
        how_it_works="Pantoprazole reduces stomach acid secretion by blocking the acid pump in stomach lining cells, while domperidone helps food move faster through the stomach and reduces nausea.",
        common_side_effects="Headache, dry mouth, diarrhoea, stomach cramps, dizziness, or mild constipation.",
        precautions="Long-term PPI use should be reviewed by a doctor (possible vitamin B12 or magnesium deficiency). Domperidone requires caution in people with heart rhythm disorders (QT prolongation) or severe liver impairment.",
        interaction_warnings="Can affect absorption of pH-dependent medicines (e.g., certain antifungals, HIV drugs, iron) and domperidone may interact with QT-prolonging drugs or strong CYP3A4 inhibitors.",
        storage_information="Store below 25°C–30°C protected from moisture.",
        source_name="CDSCO / NLEM India Reference / MedlinePlus",
        source_url="https://medlineplus.gov/druginfo/meds/a601246.html",
        common_strengths=("40 mg + 30 mg SR", "40 mg + 10 mg"),
    ),
    ReferenceMedicineEntry(
        generic_name="Pantoprazole",
        active_ingredients=("Pantoprazole",),
        brand_names=("Pan 40", "Pan 20", "Pantocid", "Pantop", "Protonix"),
        aliases=("pantoprazole", "pan 40", "pan 20", "pantocid", "pantop", "protonix"),
        category="Proton Pump Inhibitor (PPI)",
        approved_uses="Used for acid reflux (GERD), erosive esophagitis, peptic ulcers, and stomach acid reduction.",
        how_it_works="Blocks hydrogen/potassium ATPase (the proton pump) in stomach parietal cells to lower acid production.",
        common_side_effects="Headache, diarrhoea, nausea, abdominal pain, gas, or dizziness.",
        precautions="Do not crush or chew enteric-coated tablets. Long-term use should be periodically reviewed by a clinician.",
        interaction_warnings="May reduce absorption of medicines needing stomach acid (e.g., ketoconazole, atazanavir, iron salts) and interact with methotrexate.",
        storage_information="Store at room temperature away from moisture.",
        source_name="NLEM India / MedlinePlus / DailyMed",
        source_url="https://medlineplus.gov/druginfo/meds/a601246.html",
        common_strengths=("20 mg", "40 mg"),
    ),
    ReferenceMedicineEntry(
        generic_name="Omeprazole",
        active_ingredients=("Omeprazole",),
        brand_names=("Omez", "Omez 20", "Prilosec", "Ocid"),
        aliases=("omeprazole", "omez", "ocid", "prilosec"),
        category="Proton Pump Inhibitor (PPI)",
        approved_uses="Used to treat acidity, heartburn, GERD, and stomach or duodenal ulcers.",
        how_it_works="Reduces the amount of acid made in the stomach by inhibiting the gastric proton pump.",
        common_side_effects="Headache, stomach pain, nausea, diarrhoea, or gas.",
        precautions="Consult a doctor if symptoms persist or if alarm signs occur (trouble swallowing, unexplained weight loss, black stools).",
        interaction_warnings="Can significantly interact with clopidogrel (reducing its effectiveness), warfarin, diazepam, and certain antifungals.",
        storage_information="Store tightly closed below 25°C away from moisture.",
        source_name="WHO EML / NLEM India / MedlinePlus",
        source_url="https://medlineplus.gov/druginfo/meds/a693050.html",
        common_strengths=("20 mg", "40 mg"),
    ),
    ReferenceMedicineEntry(
        generic_name="Metformin",
        active_ingredients=("Metformin",),
        brand_names=("Glycomet", "Glycomet 500", "Glucophage", "Obimet", "Cetapin"),
        aliases=("metformin", "glycomet", "glucophage", "obimet", "cetapin"),
        category="Biguanide Antidiabetic",
        approved_uses="First-line prescription medicine used to help manage blood glucose levels in Type 2 diabetes (alongside diet and physical activity).",
        how_it_works="Decreases glucose produced by the liver and improves the body's sensitivity to insulin so tissues use glucose more effectively.",
        common_side_effects="Nausea, stomach upset, diarrhoea, metallic taste, or loss of appetite (often improved by taking with food). Long-term use may lower vitamin B12.",
        precautions="Requires periodic kidney function (creatinine/eGFR) monitoring. Usually avoided in severe kidney disease or acute dehydration. Seek urgent care for unusual severe fatigue, vomiting, or rapid breathing.",
        interaction_warnings="Iodinated contrast dye (during some CT scans) and excessive alcohol intake require medical guidance.",
        storage_information="Store below 25°C–30°C in a dry place.",
        source_name="WHO EML / NLEM India / MedlinePlus",
        source_url="https://medlineplus.gov/druginfo/meds/a696005.html",
        common_strengths=("500 mg", "850 mg", "1000 mg"),
    ),
    ReferenceMedicineEntry(
        generic_name="Glimepiride + Metformin",
        active_ingredients=("Glimepiride", "Metformin"),
        brand_names=("Glycomet-GP", "Glycomet GP 1", "Glycomet GP 2", "Amaryl M", "Glimisave M"),
        aliases=("glycomet gp", "glycomet-gp", "glimepiride metformin", "amaryl m", "glimisave m"),
        category="Sulfonylurea + Biguanide Combination Antidiabetic",
        approved_uses="Used to control blood sugar in adults with Type 2 diabetes when diet, exercise, or a single medicine is insufficient.",
        how_it_works="Glimepiride stimulates the pancreas to release more insulin, while metformin lowers liver glucose output and improves insulin sensitivity.",
        common_side_effects="Low blood sugar (hypoglycemia: sweating, shakiness, dizziness), nausea, stomach upset, headache, or mild weight gain.",
        precautions="Never skip meals after taking this medicine due to low blood sugar risk. Monitor kidney function and blood sugar regularly.",
        interaction_warnings="Alcohol, beta-blockers (can mask low blood sugar signs), steroids, and certain antibiotics may alter blood glucose control.",
        storage_information="Store below 25°C–30°C away from moisture.",
        source_name="CDSCO / NLEM India Reference / MedlinePlus",
        source_url="https://medlineplus.gov/druginfo/meds/a696016.html",
        common_strengths=("1 mg + 500 mg", "2 mg + 500 mg"),
    ),
    ReferenceMedicineEntry(
        generic_name="Azithromycin",
        active_ingredients=("Azithromycin",),
        brand_names=("Azithral", "Azithral 500", "Azee", "Azee 500", "Zithromax"),
        aliases=("azithromycin", "azithral", "azee", "zithromax"),
        category="Macrolide Antibiotic",
        approved_uses="Prescription antibiotic used for specific bacterial infections of the respiratory tract, throat, ear, skin, and certain other infections. Not effective for viral colds.",
        how_it_works="Stops susceptible bacteria from making proteins they need to grow and multiply.",
        common_side_effects="Nausea, loose stools/diarrhoea, stomach cramping, or mild headache.",
        precautions="Use caution in people with liver disease or heart rhythm problems (QT prolongation). Stop and seek care for severe rash or severe diarrhoea.",
        interaction_warnings="Antacids containing aluminum/magnesium can reduce absorption; may interact with warfarin, digoxin, and QT-prolonging drugs.",
        storage_information="Store below 25°C–30°C in a dry place.",
        source_name="WHO EML / NLEM India / MedlinePlus",
        source_url="https://medlineplus.gov/druginfo/meds/a697037.html",
        common_strengths=("250 mg", "500 mg"),
    ),
    ReferenceMedicineEntry(
        generic_name="Montelukast + Levocetirizine",
        active_ingredients=("Montelukast", "Levocetirizine"),
        brand_names=("Montair LC", "Montek LC", "Monticope", "Telekast L"),
        aliases=("montair lc", "montek lc", "montelukast levocetirizine", "monticope", "telekast l"),
        category="Leukotriene Receptor Antagonist + Antihistamine",
        approved_uses="Used to relieve allergic rhinitis symptoms (sneezing, runny or blocked nose, watery eyes) and sometimes as part of allergy/asthma management.",
        how_it_works="Levocetirizine blocks histamine (which causes itching/sneezing), while montelukast blocks leukotrienes (inflammatory chemicals that narrow airways and worsen congestion).",
        common_side_effects="Drowsiness, dry mouth, fatigue, headache, or stomach upset.",
        precautions="May cause sleepiness — use caution when driving or operating machinery. Contact a doctor promptly if unusual mood, sleep, or behavioral changes occur.",
        interaction_warnings="Alcohol and other sedating drugs can increase drowsiness.",
        storage_information="Store below 25°C–30°C protected from light and moisture.",
        source_name="CDSCO Reference / MedlinePlus",
        source_url="https://medlineplus.gov/druginfo/meds/a600014.html",
        common_strengths=("10 mg + 5 mg",),
    ),
    ReferenceMedicineEntry(
        generic_name="Cetirizine",
        active_ingredients=("Cetirizine",),
        brand_names=("Cetzine", "Zyrtec", "Alerid", "Okacet"),
        aliases=("cetirizine", "cetzine", "alerid", "okacet", "zyrtec"),
        category="Second-Generation Antihistamine",
        approved_uses="Used to relieve allergy symptoms such as sneezing, runny nose, itchy/watery eyes, and hives (urticaria).",
        how_it_works="Selectively blocks peripheral histamine H1 receptors to reduce allergic swelling, itching, and mucus production.",
        common_side_effects="Mild drowsiness, dry mouth, fatigue, or headache.",
        precautions="May require dose adjustment in significant kidney disease. Avoid alcohol or other sedatives if it causes drowsiness.",
        interaction_warnings="Combined use with central nervous system depressants can worsen sleepiness.",
        storage_information="Store at room temperature below 30°C.",
        source_name="NLEM India / MedlinePlus",
        source_url="https://medlineplus.gov/druginfo/meds/a698026.html",
        common_strengths=("5 mg", "10 mg"),
    ),
    ReferenceMedicineEntry(
        generic_name="Fexofenadine",
        active_ingredients=("Fexofenadine",),
        brand_names=("Allegra", "Allegra 120", "Allegra 180", "Fexova"),
        aliases=("fexofenadine", "allegra", "fexova"),
        category="Non-Drowsy Antihistamine",
        approved_uses="Used for seasonal allergic rhinitis (hay fever) and chronic hives (urticaria).",
        how_it_works="Blocks histamine receptors without crossing significantly into the brain, so it causes less drowsiness than older antihistamines.",
        common_side_effects="Headache, mild nausea, or occasional dizziness.",
        precautions="Do not take with fruit juices (orange, apple, grapefruit) as they reduce absorption.",
        interaction_warnings="Aluminum/magnesium antacids taken near the same time can lower absorption.",
        storage_information="Store below 25°C–30°C.",
        source_name="MedlinePlus / DailyMed",
        source_url="https://medlineplus.gov/druginfo/meds/a697035.html",
        common_strengths=("120 mg", "180 mg"),
    ),
    ReferenceMedicineEntry(
        generic_name="Ibuprofen + Paracetamol",
        active_ingredients=("Ibuprofen", "Paracetamol"),
        brand_names=("Combiflam", "Ibugesic Plus", "Flexon"),
        aliases=("combiflam", "ibuprofen paracetamol", "ibugesic plus", "flexon"),
        category="NSAID + Analgesic/Antipyretic Combination",
        approved_uses="Used for short-term relief of fever, headache, toothache, muscle pain, joint pain, and menstrual cramps.",
        how_it_works="Ibuprofen lowers inflammatory chemicals (prostaglandins) to reduce pain and swelling, while paracetamol relieves pain and reduces fever through central nervous system pathways.",
        common_side_effects="Stomach upset, acidity, nausea, or dizziness.",
        precautions="Take with food to protect the stomach. Avoid in stomach ulcers, significant kidney disease, or aspirin/NSAID allergy. Avoid combining with other paracetamol or NSAID medicines. For children, always involve a parent/guardian and pediatrician.",
        interaction_warnings="May interact with blood thinners (warfarin), blood-pressure medicines, corticosteroids, and lithium.",
        storage_information="Store below 25°C–30°C away from moisture.",
        source_name="CDSCO / MedlinePlus",
        source_url="https://medlineplus.gov/druginfo/meds/a682159.html",
        common_strengths=("400 mg + 325 mg",),
    ),
    ReferenceMedicineEntry(
        generic_name="Telmisartan",
        active_ingredients=("Telmisartan",),
        brand_names=("Telma", "Telma 40", "Telmikind", "Tazloc", "Micardis"),
        aliases=("telmisartan", "telma", "telmikind", "tazloc", "micardis"),
        category="Angiotensin II Receptor Blocker (ARB)",
        approved_uses="Used to treat high blood pressure (hypertension) and reduce cardiovascular risk.",
        how_it_works="Relaxes blood vessels by blocking angiotensin II receptors so blood flows more easily and blood pressure lowers.",
        common_side_effects="Dizziness (especially when standing up), fatigue, or sinus discomfort.",
        precautions="Avoid during pregnancy. Monitor blood pressure, kidney function, and blood potassium levels periodically.",
        interaction_warnings="Potassium supplements, potassium-sparing diuretics, NSAIDs, and lithium can interact.",
        storage_information="Store below 25°C–30°C in original blister pack.",
        source_name="WHO EML / NLEM India / MedlinePlus",
        source_url="https://medlineplus.gov/druginfo/meds/a601119.html",
        common_strengths=("20 mg", "40 mg", "80 mg"),
    ),
    ReferenceMedicineEntry(
        generic_name="Atorvastatin",
        active_ingredients=("Atorvastatin",),
        brand_names=("Atorva", "Atorva 10", "Storvas", "Lipitor", "Tonact"),
        aliases=("atorvastatin", "atorva", "storvas", "lipitor", "tonact"),
        category="Statin (HMG-CoA Reductase Inhibitor)",
        approved_uses="Used to lower LDL ('bad') cholesterol and triglycerides and reduce the risk of heart attack and stroke.",
        how_it_works="Blocks an enzyme in the liver (HMG-CoA reductase) required to produce cholesterol, helping clear cholesterol from the bloodstream.",
        common_side_effects="Mild muscle aches, headache, digestive upset, or mild elevations in liver enzymes.",
        precautions="Report unexplained severe muscle pain, weakness, or dark urine to a doctor promptly. Avoid in active liver disease and pregnancy.",
        interaction_warnings="Large amounts of grapefruit juice, certain antifungals, macrolide antibiotics, and cyclosporine can raise statin levels.",
        storage_information="Store below 25°C–30°C away from light and moisture.",
        source_name="WHO EML / NLEM India / MedlinePlus",
        source_url="https://medlineplus.gov/druginfo/meds/a600045.html",
        common_strengths=("10 mg", "20 mg", "40 mg", "80 mg"),
    ),
    ReferenceMedicineEntry(
        generic_name="Levothyroxine",
        active_ingredients=("Levothyroxine Sodium",),
        brand_names=("Thyronorm", "Eltroxin", "Thyrox", "Synthroid"),
        aliases=("levothyroxine", "thyronorm", "eltroxin", "thyrox", "synthroid"),
        category="Thyroid Hormone Replacement",
        approved_uses="Used to replace thyroid hormone in people with underactive thyroid (hypothyroidism).",
        how_it_works="Provides synthetic T4 hormone identical to the hormone naturally produced by the thyroid gland to regulate metabolism and energy.",
        common_side_effects="Few when dosed accurately. Over-replacement can cause palpitations, sweating, tremor, anxiety, or weight loss.",
        precautions="Usually taken consistently on an empty stomach before breakfast; TSH blood tests help doctors adjust the dose.",
        interaction_warnings="Calcium, iron supplements, and antacids reduce absorption — separate by at least 4 hours.",
        storage_information="Store below 25°C away from heat, light, and moisture.",
        source_name="WHO EML / NLEM India / MedlinePlus",
        source_url="https://medlineplus.gov/druginfo/meds/a682461.html",
        common_strengths=("25 mcg", "50 mcg", "75 mcg", "100 mcg"),
    ),
    ReferenceMedicineEntry(
        generic_name="Aspirin (Low-Dose)",
        active_ingredients=("Acetylsalicylic Acid (Aspirin)",),
        brand_names=("Ecosprin", "Ecosprin 75", "Disprin", "Loprin"),
        aliases=("aspirin", "ecosprin", "disprin", "loprin", "acetylsalicylic acid"),
        category="Antiplatelet / NSAID",
        approved_uses="Low-dose aspirin (e.g., 75 mg) is prescribed to reduce blood clot risk in certain cardiovascular conditions. Higher doses are used for pain/fever in adults.",
        how_it_works="Inhibits platelet clumping (COX-1 enzyme) to lower clot formation risk.",
        common_side_effects="Stomach irritation, acidity, easy bruising, or bleeding risk.",
        precautions="Avoid in children/teens with viral illness (Reye's syndrome risk). Do not stop prescribed low-dose aspirin without talking to your doctor.",
        interaction_warnings="Increased bleeding risk with blood thinners (warfarin, clopidogrel), NSAIDs, and steroids.",
        storage_information="Store in a cool, dry place below 25°C.",
        source_name="WHO EML / NLEM India / MedlinePlus",
        source_url="https://medlineplus.gov/druginfo/meds/a682878.html",
        common_strengths=("75 mg", "150 mg", "325 mg"),
    ),
    ReferenceMedicineEntry(
        generic_name="Oral Rehydration Salts (ORS)",
        active_ingredients=("Sodium Chloride", "Potassium Chloride", "Sodium Citrate", "Glucose (Dextrose)"),
        brand_names=("Electral", "ORS", "WHO ORS", "Prolyte ORS"),
        aliases=("ors", "electral", "oral rehydration salts", "who ors", "prolyte ors"),
        category="Electrolyte & Fluid Replacement",
        approved_uses="Used to prevent and treat dehydration caused by diarrhoea, vomiting, or heat exhaustion.",
        how_it_works="Glucose helps the intestine absorb sodium and water efficiently, restoring lost fluids and essential electrolytes.",
        common_side_effects="Safe when mixed properly. Mild nausea can occur if drunk too quickly.",
        precautions="Mix using the exact amount of clean drinking water specified on the packet. Discard prepared solution after 24 hours.",
        interaction_warnings="Consult a doctor if there is severe persistent vomiting, blood in stools, very little urination, or severe kidney/heart failure.",
        storage_information="Store unopened sachets in a cool, dry place.",
        source_name="WHO EML / NLEM India / MedlinePlus",
        source_url="https://medlineplus.gov/druginfo/meds/a615003.html",
        common_strengths=("WHO Formula Sachet",),
    ),
    ReferenceMedicineEntry(
        generic_name="Calcium Carbonate + Vitamin D3",
        active_ingredients=("Calcium Carbonate", "Cholecalciferol (Vitamin D3)"),
        brand_names=("Shelcal 500", "Shelcal", "Cipcal 500", "Gemcal"),
        aliases=("shelcal", "shelcal 500", "cipcal", "calcium vitamin d3", "gemcal"),
        category="Mineral & Vitamin Supplement",
        approved_uses="Used to prevent or treat calcium and vitamin D deficiency and support bone health.",
        how_it_works="Supplies elemental calcium for bone structure while vitamin D3 improves calcium absorption from the gut.",
        common_side_effects="Constipation, bloating, or mild stomach upset.",
        precautions="Excess intake can cause high blood calcium or kidney stones; inform your doctor if you have a history of kidney stones.",
        interaction_warnings="Can interfere with absorption of levothyroxine, iron, and certain antibiotics (tetracyclines, fluoroquinolones) — space apart.",
        storage_information="Store below 25°C–30°C in a dry place.",
        source_name="NLEM India / MedlinePlus",
        source_url="https://medlineplus.gov/druginfo/meds/a601032.html",
        common_strengths=("500 mg + 250 IU", "500 mg + 500 IU"),
    ),
    ReferenceMedicineEntry(
        generic_name="Metronidazole",
        active_ingredients=("Metronidazole",),
        brand_names=("Metrogyl", "Flagyl", "Metrogyl 400"),
        aliases=("metronidazole", "metrogyl", "flagyl"),
        category="Nitroimidazole Antibiotic / Antiprotozoal",
        approved_uses="Prescription medicine for specific anaerobic bacterial and protozoal infections (including certain gut, dental, and pelvic infections).",
        how_it_works="Disrupts DNA inside susceptible anaerobic bacteria and parasites so they cannot survive.",
        common_side_effects="Metallic taste, nausea, headache, dizziness, or stomach upset.",
        precautions="Strictly avoid alcohol during treatment and for at least 48–72 hours after finishing (causes severe flushing, vomiting, and headache).",
        interaction_warnings="Interacts strongly with alcohol, warfarin, and lithium.",
        storage_information="Store below 25°C–30°C away from light.",
        source_name="WHO EML / NLEM India / MedlinePlus",
        source_url="https://medlineplus.gov/druginfo/meds/a689011.html",
        common_strengths=("200 mg", "400 mg", "500 mg"),
    ),
)

_DOSAGE_FORM_RE = re.compile(
    r"\b(tablet|tablets|tab\.?|capsule|capsules|cap\.?|syrup|syr\.?|suspension|susp\.?|injection|inj\.?|cream|ointment|gel|drops|inhaler|sachet|solution|sr|er|xr|dt|dsr|md)\b",
    re.IGNORECASE,
)

_STRENGTH_RE = re.compile(
    r"\b(\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|iu|%)(?:\s*/\s*\d+(?:\.\d+)?\s*(?:mg|ml))?)\b",
    re.IGNORECASE,
)


def parse_medicine_query(raw_text: str, explicit_strength: Optional[str] = None, explicit_form: Optional[str] = None) -> ParsedMedicineQuery:
    """Separate OCR medicine text into normalized name, strength, and dosage form."""
    original = (raw_text or "").strip()
    strength_match = _STRENGTH_RE.search(original)
    strength = explicit_strength or (strength_match.group(1).strip() if strength_match else None)

    form_match = _DOSAGE_FORM_RE.search(original)
    dosage_form = explicit_form or (form_match.group(1).strip() if form_match else None)

    # Remove noise punctuation, strength, and dosage form prefixes/suffixes for matching
    cleaned = _STRENGTH_RE.sub(" ", original)
    cleaned = _DOSAGE_FORM_RE.sub(" ", cleaned)
    cleaned = re.sub(r"[^A-Za-z0-9\s\-+]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()

    normalized = re.sub(r"[\-_]+", " ", cleaned.lower())
    normalized = re.sub(r"\s+", " ", normalized).strip()

    return ParsedMedicineQuery(
        original_text=original,
        cleaned_name=cleaned,
        normalized_name=normalized,
        strength=strength,
        dosage_form=dosage_form,
    )


def _is_strength_only(parsed: ParsedMedicineQuery) -> bool:
    """Reject strength-only or meaningless short fragments (e.g., '200mg' or 'mg')."""
    alpha_chars = re.findall(r"[a-z]", parsed.normalized_name)
    return len(alpha_chars) < 2


def _best_term_similarity(query_norm: str, entry: ReferenceMedicineEntry) -> Tuple[float, str]:
    terms: List[Tuple[str, str]] = [(entry.generic_name.lower(), "generic name")]
    for b in entry.brand_names:
        terms.append((b.lower(), f"brand '{b}'"))
    for a in entry.aliases:
        terms.append((a.lower(), f"alias '{a}'"))

    best_score = 0.0
    best_label = ""
    for term, label in terms:
        term_clean = re.sub(r"\s+", " ", _STRENGTH_RE.sub(" ", term)).strip()
        if not term_clean:
            continue
        score = SequenceMatcher(None, query_norm, term_clean).ratio()
        if score > best_score:
            best_score = score
            best_label = label
    return best_score, best_label


def resolve_medicine_identity(
    raw_text: str,
    explicit_strength: Optional[str] = None,
    explicit_form: Optional[str] = None,
) -> Tuple[
    ParsedMedicineQuery,
    Literal["verified", "possible_match", "unable_to_identify"],
    Optional[ReferenceMedicineEntry],
    List[MedicineCandidateMatch],
    ConfidenceLevel,
]:
    """
    Resolve a medicine name using deterministic multi-step matching:
    1. Parse & preserve original text, strength, and dosage form.
    2. Reject strength-only / too-short inputs.
    3. Exact brand-name, generic-name, active-ingredient, or verified alias match -> 'verified'.
    4. Fuzzy spelling candidates (>= 0.72 similarity) -> 'possible_match' (unverified).
    5. Otherwise -> 'unable_to_identify'.
    """
    parsed = parse_medicine_query(raw_text, explicit_strength=explicit_strength, explicit_form=explicit_form)
    if _is_strength_only(parsed):
        return parsed, "unable_to_identify", None, [], ConfidenceLevel.LOW

    q = parsed.normalized_name

    # Step 1: Exact brand-name match
    for entry in VERIFIED_MEDICINE_CATALOG:
        for b in entry.brand_names:
            b_norm = re.sub(r"[\-_]+", " ", b.lower()).strip()
            b_no_str = re.sub(r"\s+", " ", _STRENGTH_RE.sub(" ", b_norm)).strip()
            if q == b_norm or q == b_no_str:
                return parsed, "verified", entry, [], ConfidenceLevel.HIGH

    # Step 2: Exact generic name / active ingredient / alias match
    for entry in VERIFIED_MEDICINE_CATALOG:
        g_norm = re.sub(r"[\-_]+", " ", entry.generic_name.lower()).strip()
        if q == g_norm or q in entry.aliases:
            return parsed, "verified", entry, [], ConfidenceLevel.HIGH
        # Combination check (e.g. "amoxicillin clavulanic acid")
        if len(entry.active_ingredients) > 1:
            ing_norms = [i.lower().split("(")[0].strip() for i in entry.active_ingredients]
            if all(ing in q for ing in ing_norms):
                return parsed, "verified", entry, [], ConfidenceLevel.HIGH

    # Step 3: Fuzzy candidate matching (NEVER auto-confirm uncertain OCR)
    scored: List[Tuple[float, str, ReferenceMedicineEntry]] = []
    for entry in VERIFIED_MEDICINE_CATALOG:
        score, label = _best_term_similarity(q, entry)
        # Boost slightly if strength matches one of the entry's known strengths
        if parsed.strength and any(
            parsed.strength.replace(" ", "").lower() in cs.replace(" ", "").lower()
            for cs in entry.common_strengths
        ):
            score = min(0.95, score + 0.03)
        if score >= 0.72:
            scored.append((score, label, entry))

    scored.sort(key=lambda x: x[0], reverse=True)
    if scored:
        candidates = [
            MedicineCandidateMatch(
                brand_name=e.brand_names[0] if e.brand_names else None,
                generic_name=e.generic_name,
                active_ingredients=list(e.active_ingredients),
                strength=e.common_strengths[0] if e.common_strengths else None,
                similarity_score=round(s, 2),
                reason=f"Similar spelling to {lbl} (unverified — confirm with original prescription/pharmacist)",
                source_name=e.source_name,
            )
            for s, lbl, e in scored[:3]
        ]
        return parsed, "possible_match", None, candidates, ConfidenceLevel.MEDIUM

    return parsed, "unable_to_identify", None, [], ConfidenceLevel.LOW
