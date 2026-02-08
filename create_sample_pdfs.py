#!/usr/bin/env python3
"""
Create sample PDF drug label files for testing.

This script creates simplified FDA-style drug label PDFs
for metformin, atorvastatin, and lisinopril.

Usage:
    python create_sample_pdfs.py
"""

try:
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
except ImportError:
    print("Installing reportlab...")
    import subprocess
    subprocess.check_call(["pip", "install", "reportlab"])
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY


# Drug label content
DRUG_LABELS = {
    "metformin.pdf": {
        "name": "METFORMIN HYDROCHLORIDE",
        "content": """
<b>HIGHLIGHTS OF PRESCRIBING INFORMATION</b>

<b>INDICATIONS AND USAGE</b>
Metformin hydrochloride tablets are indicated as an adjunct to diet and exercise to improve glycemic control in adults with type 2 diabetes mellitus.

<b>DOSAGE AND ADMINISTRATION</b>
• Starting dose: 500 mg orally twice daily or 850 mg once daily with meals
• Maximum dose: 2550 mg/day in divided doses
• Dosage increases should be made in increments of 500 mg weekly
• Take with meals to reduce gastrointestinal side effects

<b>CONTRAINDICATIONS</b>
• Severe renal impairment (eGFR below 30 mL/min/1.73 m²)
• Known hypersensitivity to metformin
• Acute or chronic metabolic acidosis, including diabetic ketoacidosis
• History of lactic acidosis

<b>WARNINGS AND PRECAUTIONS</b>
• Lactic Acidosis: Can occur due to metformin accumulation. Risk increases with conditions such as sepsis, dehydration, excess alcohol intake, hepatic impairment, renal impairment, and acute congestive heart failure.
• Vitamin B12 Deficiency: Long-term metformin treatment may decrease vitamin B12 levels. Monitor and supplement as needed.
• Hypoglycemia: When used with insulin or insulin secretagogues, dose reduction may be needed.

<b>ADVERSE REACTIONS</b>
Most common adverse reactions (≥5%):
• Diarrhea
• Nausea/vomiting
• Flatulence
• Asthenia
• Indigestion
• Abdominal discomfort
• Headache

<b>DRUG INTERACTIONS</b>
• Carbonic anhydrase inhibitors may increase the risk of lactic acidosis
• Cationic drugs eliminated by renal tubular secretion may reduce metformin elimination
• Alcohol potentiates the effect of metformin on lactate metabolism
• Iodinated contrast materials may cause acute kidney injury

<b>USE IN SPECIFIC POPULATIONS</b>
• Pregnancy: May be used during pregnancy for glycemic control
• Renal Impairment: Assess renal function before initiating and periodically thereafter
• Hepatic Impairment: Avoid use in patients with hepatic impairment
• Geriatric Use: Use with caution in elderly patients due to potential decreased renal function

<b>CLINICAL PHARMACOLOGY</b>
Metformin is a biguanide that improves glucose tolerance in patients with type 2 diabetes. It decreases hepatic glucose production, decreases intestinal absorption of glucose, and improves insulin sensitivity.
"""
    },
    "atorvastatin.pdf": {
        "name": "ATORVASTATIN CALCIUM",
        "content": """
<b>HIGHLIGHTS OF PRESCRIBING INFORMATION</b>

<b>INDICATIONS AND USAGE</b>
Atorvastatin calcium tablets are indicated:
• As an adjunct to diet for treatment of elevated total cholesterol, LDL-C, apolipoprotein B, and triglycerides
• For prevention of cardiovascular disease in patients at high risk
• For treatment of heterozygous familial hypercholesterolemia in pediatric patients

<b>DOSAGE AND ADMINISTRATION</b>
• Recommended starting dose: 10 or 20 mg once daily
• Patients requiring large LDL-C reduction (>45%): may start at 40 mg once daily
• Maximum dose: 80 mg/day
• Can be taken any time of day, with or without food

<b>CONTRAINDICATIONS</b>
• Active liver disease or unexplained persistent elevations of serum transaminases
• Known hypersensitivity to any component of this product
• Pregnancy and lactation

<b>WARNINGS AND PRECAUTIONS</b>
• Skeletal Muscle Effects: Cases of myopathy and rhabdomyolysis reported. Risk is dose-related and increases with concurrent use of certain medications.
• Liver Enzyme Abnormalities: Persistent elevations in hepatic transaminases can occur. Monitor liver function before and during treatment.
• Endocrine Function: Increases in HbA1c and fasting serum glucose levels reported.

<b>ADVERSE REACTIONS</b>
Most common adverse reactions (≥2%):
• Nasopharyngitis
• Arthralgia (joint pain)
• Diarrhea
• Pain in extremity
• Urinary tract infection
• Dyspepsia
• Nausea
• Musculoskeletal pain
• Muscle spasms
• Myalgia (muscle pain)
• Insomnia

<b>DRUG INTERACTIONS</b>
• Strong CYP3A4 Inhibitors: Increases atorvastatin exposure, increasing risk of myopathy
• Cyclosporine: Avoid concomitant use
• Gemfibrozil: Avoid concomitant use
• Niacin: Use caution with doses >1 g/day
• Rifampin: Simultaneous use significantly reduces atorvastatin exposure

<b>USE IN SPECIFIC POPULATIONS</b>
• Pregnancy: Contraindicated. May cause fetal harm.
• Lactation: Contraindicated. Not known if excreted in human milk.
• Pediatric Use: Safety and effectiveness established for ages 10-17 years
• Hepatic Impairment: Contraindicated in active liver disease

<b>CLINICAL PHARMACOLOGY</b>
Atorvastatin is a selective, competitive inhibitor of HMG-CoA reductase, the rate-limiting enzyme responsible for conversion of HMG-CoA to mevalonate, a precursor of sterols including cholesterol. It lowers plasma cholesterol and lipoprotein levels by inhibiting HMG-CoA reductase and cholesterol synthesis in the liver.

<b>MUSCLE-RELATED SIDE EFFECTS</b>
Patients should be advised of the risk of myopathy and told to report promptly any unexplained muscle pain, tenderness, or weakness particularly if accompanied by malaise or fever. The risk of myopathy is increased with higher doses of atorvastatin and when used in combination with certain medications.
"""
    },
    "lisinopril.pdf": {
        "name": "LISINOPRIL",
        "content": """
<b>HIGHLIGHTS OF PRESCRIBING INFORMATION</b>

<b>INDICATIONS AND USAGE</b>
Lisinopril tablets are an ACE inhibitor indicated for:
• Treatment of hypertension in adults and pediatric patients 6 years and older
• Adjunctive therapy in heart failure
• Treatment of acute myocardial infarction in hemodynamically stable patients

<b>DOSAGE AND ADMINISTRATION</b>
Hypertension:
• Initial dose: 10 mg once daily
• Usual dosage range: 20-40 mg per day
• Maximum dose: 80 mg/day

Heart Failure:
• Initial dose: 5 mg once daily
• Target dose: 20-40 mg once daily

<b>CONTRAINDICATIONS</b>
• History of angioedema related to previous ACE inhibitor treatment
• Hereditary or idiopathic angioedema
• Concomitant use with aliskiren in patients with diabetes
• Concomitant use with neprilysin inhibitor (e.g., sacubitril) within 36 hours

<b>WARNINGS AND PRECAUTIONS</b>
• Angioedema: Head and neck angioedema can occur at any time during treatment. Discontinue immediately if angioedema occurs.
• Hypotension: Symptomatic hypotension is possible, particularly in volume-depleted patients.
• Renal Impairment: Monitor renal function periodically, especially in patients with renal artery stenosis.
• Hyperkalemia: Monitor serum potassium periodically.
• Cough: Persistent nonproductive cough reported with ACE inhibitors.

<b>ADVERSE REACTIONS</b>
Most common adverse reactions (>1%):
• Headache
• Dizziness
• Cough
• Hypotension
• Chest pain
• Diarrhea
• Fatigue
• Nausea
• Rash
• Upper respiratory infection

<b>DRUG INTERACTIONS</b>
• Diuretics: Hypotension may occur, especially in volume-depleted patients
• Potassium Supplements/Potassium-Sparing Diuretics: May increase serum potassium
• Lithium: Increases lithium levels and risk of toxicity
• NSAIDs: May reduce antihypertensive effect and increase renal impairment risk
• Gold: Nitritoid reactions reported with injectable gold

<b>USE IN SPECIFIC POPULATIONS</b>
• Pregnancy: Discontinue when pregnancy detected. Can cause injury and death to developing fetus.
• Lactation: Not recommended during breastfeeding
• Pediatric Use: Safety and effectiveness established for ages 6-16 years for hypertension
• Geriatric Use: Greater sensitivity possible; start at lower doses
• Renal Impairment: Dosage adjustment required based on creatinine clearance

<b>CLINICAL PHARMACOLOGY</b>
Lisinopril is an oral long-acting ACE inhibitor. It inhibits the angiotensin-converting enzyme (ACE), which catalyzes the conversion of angiotensin I to angiotensin II, a potent vasoconstrictor. The result is decreased vasopressor activity and reduced aldosterone secretion, leading to decreased blood pressure.

<b>DRUG COMBINATIONS</b>
When combining lisinopril with other medications:
• Metformin: No significant interaction. Both can be used safely together in diabetic patients with hypertension.
• Atorvastatin: No significant interaction. Commonly co-prescribed for cardiovascular risk reduction.
"""
    }
}


def create_pdf(filename: str, drug_name: str, content: str) -> None:
    """Create a PDF file with drug label information."""
    doc = SimpleDocTemplate(
        filename,
        pagesize=letter,
        rightMargin=72,
        leftMargin=72,
        topMargin=72,
        bottomMargin=72
    )

    # Styles
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=16,
        alignment=TA_CENTER,
        spaceAfter=20
    )
    body_style = ParagraphStyle(
        'CustomBody',
        parent=styles['Normal'],
        fontSize=10,
        alignment=TA_JUSTIFY,
        spaceAfter=12,
        leading=14
    )

    # Build document
    story = []

    # Title
    story.append(Paragraph(drug_name, title_style))
    story.append(Paragraph("FDA Drug Label (Sample for Testing)", styles['Normal']))
    story.append(Spacer(1, 20))

    # Content
    for para in content.strip().split('\n\n'):
        if para.strip():
            story.append(Paragraph(para.strip(), body_style))
            story.append(Spacer(1, 6))

    doc.build(story)
    print(f"Created: {filename}")


def main():
    """Create all sample PDF files."""
    print("Creating sample drug label PDFs...\n")

    for filename, data in DRUG_LABELS.items():
        create_pdf(filename, data["name"], data["content"])

    print("\nAll PDF files created successfully!")
    print("\nYou can now run: python drug_label_search.py")


if __name__ == "__main__":
    main()
