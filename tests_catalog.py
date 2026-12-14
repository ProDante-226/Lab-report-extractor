from __future__ import annotations

from typing import Any

SOURCE_FILES = [
    "Hematology.txt",
    "Chemistry.txt",
    "Virology.txt",
    "Coagulation.txt",
    "Bacteriology.txt",
    "Pathology.txt",
    "Serology.txt",
    "Hormones&Tumers.txt",
    "Imm.Histo.txt",
    "Immunology2.txt",
    "Microbiology.txt",
    "Mol.Biology.txt",
    "Other.txt",
]

LAB_CATALOG: dict[str, dict[str, list[dict[str, Any]]]] = {
    "Hematology": {
        "single": [
            {
                "name": "Erythrocyte sedimentation rate (ESR)",
                "type": "single",
                "requests_count": 79,
                "reference_range": {
                    "male": "0 - 15 mm/hr (<50y) | 0 - 20 mm/hr (>50y)",
                    "female": "0 - 20 mm/hr (<50y) | 0 - 30 mm/hr (>50y)",
                    "unit": "mm/hr"
                }
            },
            {
                "name": "Indirect Coomb’S Test",
                "type": "single",
                "requests_count": 36,
                "reference_range": {
                    "general": "Negative",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Direct Coomb’S Test",
                "type": "single",
                "requests_count": 36,
                "reference_range": {
                    "general": "Negative",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Reticulocytes",
                "type": "single",
                "requests_count": 16,
                "reference_range": {
                    "adult": "0.5 - 2.0 %",
                    "unit": "%"
                }
            },
            {
                "name": "D-Dimer",
                "type": "single",
                "requests_count": 10,
                "reference_range": {
                    "adult": "< 0.50 µg/mL FEU (< 500 ng/mL)",
                    "unit": "µg/mL FEU"
                }
            },
            {
                "name": "Blood Grouping",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "A, B, AB, or O",
                    "unit": "ABO Group"
                }
            },
            {
                "name": "Lipo Protein Electrophoresis",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal Lipoprotein Pattern (Alpha, Pre-Beta, Beta)",
                    "unit": "% / Pattern"
                }
            },
            {
                "name": "Protein Electrophoresis",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal Albumin & Globulin Fractions",
                    "unit": "% / g/dL"
                }
            },
            {
                "name": "Protein Electrophoresis in Serum",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Albumin: 55-68% | Alpha-1: 1-4% | Alpha-2: 6-12% | Beta: 8-14% | Gamma: 11-21%",
                    "unit": "%"
                }
            },
            {
                "name": "Cross Match (CM)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Compatible (No Agglutination/Hemolysis)",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Sickle Cell",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (No Sickling)",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Acidified glycerol lysis test",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "AGLT50 > 30 minutes (Normal)",
                    "unit": "minutes"
                }
            },
            {
                "name": "Cross Matching",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Compatible",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Rhesus factor (RH)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive or Negative (Rh D)",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Hb Electrophoresis",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "HbA: > 95% | HbA2: 1.5 - 3.5% | HbF: < 2.0%",
                    "unit": "%"
                }
            },
            {
                "name": "Platelet Count",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "150 - 400",
                    "unit": "x10^9/L"
                }
            },
            {
                "name": "G6PD (glucose-6-phosphate dehydrogenase)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "4.6 - 13.5 U/g Hb",
                    "unit": "U/g Hb"
                }
            },
            {
                "name": "Blood Grouping & Rh",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "ABO + Rh (Positive / Negative)",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Osmotic Fragility",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Initial Lysis: 0.45 - 0.50% NaCl | Complete Lysis: 0.30 - 0.35% NaCl",
                    "unit": "% NaCl"
                }
            },
            {
                "name": "Hemoglobin (HB)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "male": "13.0 - 17.5 g/dL",
                    "female": "11.5 - 15.5 g/dL",
                    "unit": "g/dL"
                }
            },
            {
                "name": "Protein Electrophoresis in Urine",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Monoclonal Band / Normal Urine Protein Pattern",
                    "unit": "Qualitative / %"
                }
            }
        ],
        "panel": [
            {
                "name": "Complete Blood Picture (CBC)",
                "type": "panel",
                "requests_count": 3788,
                "reference_range": {
                    "summary": "راجع تقسيمة العناصر الـ 31 داخل panel_breakdown",
                    "unit": "Multi-parameter Panel"
                },
                "panel_breakdown": {
                    "declared_count": 31,
                    "subtests": [
                        {
                            "name": "WBC (White Blood Cells)",
                            "range": "4.0 - 11.0",
                            "unit": "x10^9/L"
                        },
                        {
                            "name": "RBC (Red Blood Cells)",
                            "range": "M: 4.5 - 6.1 | F: 4.0 - 5.4",
                            "unit": "x10^12/L"
                        },
                        {
                            "name": "HGB (Hemoglobin)",
                            "range": "M: 13.0 - 17.5 | F: 11.5 - 15.5",
                            "unit": "g/dL"
                        },
                        {
                            "name": "HCT (Hematocrit)",
                            "range": "M: 40 - 54 | F: 36 - 48",
                            "unit": "%"
                        },
                        {
                            "name": "MCV",
                            "range": "80 - 100",
                            "unit": "fL"
                        },
                        {
                            "name": "MCH",
                            "range": "27 - 32",
                            "unit": "pg"
                        },
                        {
                            "name": "MCHC",
                            "range": "32.0 - 36.0",
                            "unit": "g/dL"
                        },
                        {
                            "name": "PLT (Platelets)",
                            "range": "150 - 400",
                            "unit": "x10^9/L"
                        },
                        {
                            "name": "RDW-CV",
                            "range": "11.5 - 15.0",
                            "unit": "%"
                        },
                        {
                            "name": "RDW-SD",
                            "range": "39.0 - 46.0",
                            "unit": "fL"
                        },
                        {
                            "name": "PDW",
                            "range": "9.0 - 17.0",
                            "unit": "fL"
                        },
                        {
                            "name": "MPV",
                            "range": "7.0 - 11.5",
                            "unit": "fL"
                        },
                        {
                            "name": "PCT",
                            "range": "0.15 - 0.40",
                            "unit": "%"
                        },
                        {
                            "name": "P-LCR",
                            "range": "13.0 - 43.0",
                            "unit": "%"
                        },
                        {
                            "name": "Neutrophils %",
                            "range": "40 - 70",
                            "unit": "%"
                        },
                        {
                            "name": "Lymphocytes %",
                            "range": "20 - 45",
                            "unit": "%"
                        },
                        {
                            "name": "Monocytes %",
                            "range": "2 - 10",
                            "unit": "%"
                        },
                        {
                            "name": "Eosinophils %",
                            "range": "1 - 6",
                            "unit": "%"
                        },
                        {
                            "name": "Basophils %",
                            "range": "0 - 2",
                            "unit": "%"
                        },
                        {
                            "name": "Neutrophils #",
                            "range": "2.0 - 7.5",
                            "unit": "x10^9/L"
                        },
                        {
                            "name": "Lymphocytes #",
                            "range": "1.0 - 4.0",
                            "unit": "x10^9/L"
                        },
                        {
                            "name": "Monocytes #",
                            "range": "0.2 - 0.8",
                            "unit": "x10^9/L"
                        },
                        {
                            "name": "Eosinophils #",
                            "range": "0.0 - 0.5",
                            "unit": "x10^9/L"
                        },
                        {
                            "name": "Basophils #",
                            "range": "0.0 - 0.2",
                            "unit": "x10^9/L"
                        },
                        
                        {
                            "name": "NRBC%",
                            "range": "0.0",
                            "unit": "% (per 100 WBC)"
                        },
                        {
                            "name": "NRBC#",
                            "range": "0.00 - 0.01",
                            "unit": "x10^9/L"
                        },
                        {
                            "name": "RET%",
                            "range": "0.5 - 2.0",
                            "unit": "%"
                        },
                        {
                            "name": "RET#",
                            "range": "20 - 100",
                            "unit": "x10^9/L"
                        },
                        {
                            "name": "IRF (Immature Reticulocyte Fraction)",
                            "range": "1.0 - 16.0",
                            "unit": "%"
                        }
                    ]
                }
            },
            {
                "name": "Platelet Function Tests ( ADP Collagen Restocetin)",
                "type": "panel",
                "requests_count": None,
                "reference_range": {
                    "summary": "Normal Aggregation Response to ADP, Collagen, and Ristocetin",
                    "unit": "% Aggregation"
                },
                "panel_breakdown": {
                    "declared_count": 3,
                    "subtests": [
                        {
                            "name": "ADP Aggregation",
                            "range": "60 - 90",
                            "unit": "%"
                        },
                        {
                            "name": "Collagen Aggregation",
                            "range": "60 - 90",
                            "unit": "%"
                        },
                        {
                            "name": "Ristocetin Aggregation",
                            "range": "60 - 90",
                            "unit": "%"
                        }
                    ]
                }
            },
            {
                "name": "TLC/ Differential",
                "type": "panel",
                "requests_count": None,
                "reference_range": {
                    "summary": "TLC: 4.0 - 11.0 x10^9/L مع النسب المئوية الطبيعية للخلايا البيضاء",
                    "unit": "x10^9/L & %"
                },
                "panel_breakdown": {
                    "declared_count": 6,
                    "subtests": [
                        {
                            "name": "TLC (Total Leukocytic Count)",
                            "range": "4.0 - 11.0",
                            "unit": "x10^9/L"
                        },
                        {
                            "name": "Neutrophils",
                            "range": "40 - 70",
                            "unit": "%"
                        },
                        {
                            "name": "Lymphocytes",
                            "range": "20 - 45",
                            "unit": "%"
                        },
                        {
                            "name": "Monocytes",
                            "range": "2 - 10",
                            "unit": "%"
                        },
                        {
                            "name": "Eosinophils",
                            "range": "1 - 6",
                            "unit": "%"
                        },
                        {
                            "name": "Basophils",
                            "range": "0 - 2",
                            "unit": "%"
                        }
                    ]
                }
            }
        ]
    },
    "Chemistry": {
        "single": [
            {
                "name": "Serum Creatinine",
                "type": "single",
                "requests_count": 3655,
                "reference_range": {
                    "male": "0.7 - 1.3 mg/dL",
                    "female": "0.6 - 1.1 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "ALT (Alanine transaminase) (SGPT)",
                "type": "single",
                "requests_count": 2431,
                "reference_range": {
                    "male": "Up to 41 U/L",
                    "female": "Up to 31 U/L",
                    "unit": "U/L"
                }
            },
            {
                "name": "AST (Aspartate transaminase) (SGOT)",
                "type": "single",
                "requests_count": 2369,
                "reference_range": {
                    "male": "Up to 40 U/L",
                    "female": "Up to 32 U/L",
                    "unit": "U/L"
                }
            },
            {
                "name": "Serum Urea",
                "type": "single",
                "requests_count": 2332,
                "reference_range": {
                    "adult": "15 - 45 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "Total Bilirubin",
                "type": "single",
                "requests_count": 1777,
                "reference_range": {
                    "adult": "Up to 1.2 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "Direct Bilirubin",
                "type": "single",
                "requests_count": 1723,
                "reference_range": {
                    "adult": "Up to 0.25 - 0.30 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "Ca++ ( Total Serum Calcium)",
                "type": "single",
                "requests_count": 1116,
                "reference_range": {
                    "adult": "8.5 - 10.5 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "Serum Uric Acid",
                "type": "single",
                "requests_count": 1017,
                "reference_range": {
                    "male": "3.5 - 7.2 mg/dL",
                    "female": "2.6 - 6.0 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "Calcium Ionized",
                "type": "single",
                "requests_count": 845,
                "reference_range": {
                    "adult": "1.15 - 1.35 mmol/L (4.5 - 5.6 mg/dL)",
                    "unit": "mmol/L"
                }
            },
            {
                "name": "Potassium (K+)",
                "type": "single",
                "requests_count": 778,
                "reference_range": {
                    "adult": "3.5 - 5.1 mmol/L",
                    "unit": "mmol/L"
                }
            },
            {
                "name": "Sodium (Na+)",
                "type": "single",
                "requests_count": 774,
                "reference_range": {
                    "adult": "136 - 145 mmol/L",
                    "unit": "mmol/L"
                }
            },
            {
                "name": "Serum Albumin",
                "type": "single",
                "requests_count": 551,
                "reference_range": {
                    "adult": "3.5 - 5.0 g/dL",
                    "unit": "g/dL"
                }
            },
            {
                "name": "Magnesium-(MG)",
                "type": "single",
                "requests_count": 150,
                "reference_range": {
                    "adult": "1.7 - 2.4 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "Glycosylated Hb HbA1C",
                "type": "single",
                "requests_count": 136,
                "reference_range": {
                    "general": "Normal: < 5.7% | Prediabetes: 5.7 - 6.4% | Diabetes: >= 6.5%",
                    "unit": "%"
                }
            },
            {
                "name": "Random Blood Sugar",
                "type": "single",
                "requests_count": 135,
                "reference_range": {
                    "general": "70 - 140 mg/dL (< 200 mg/dL)",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "LDH",
                "type": "single",
                "requests_count": 96,
                "reference_range": {
                    "adult": "135 - 225 U/L",
                    "unit": "U/L"
                }
            },
            {
                "name": "C-reactive protein (CRP)",
                "type": "single",
                "requests_count": 87,
                "reference_range": {
                    "general": "< 6.0 mg/L",
                    "unit": "mg/L"
                }
            },
            {
                "name": "Triglycerides",
                "type": "single",
                "requests_count": 61,
                "reference_range": {
                    "general": "Normal: < 150 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "Total Cholesterol",
                "type": "single",
                "requests_count": 60,
                "reference_range": {
                    "general": "Desirable: < 200 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "LDL Cholesterol",
                "type": "single",
                "requests_count": 58,
                "reference_range": {
                    "general": "Optimal: < 100 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "HDL Cholesterol",
                "type": "single",
                "requests_count": 56,
                "reference_range": {
                    "male": "> 40 mg/dL",
                    "female": "> 50 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "GGT (Gamma-glutamyl transpeptidase)",
                "type": "single",
                "requests_count": 52,
                "reference_range": {
                    "male": "Up to 55 U/L",
                    "female": "Up to 38 U/L",
                    "unit": "U/L"
                }
            },
            {
                "name": "Phosphorus (P--)",
                "type": "single",
                "requests_count": 47,
                "reference_range": {
                    "adult": "2.5 - 4.5 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "Alkaline Phosphatase (ALP)",
                "type": "single",
                "requests_count": 34,
                "reference_range": {
                    "adult": "40 - 129 U/L",
                    "unit": "U/L"
                }
            },
            {
                "name": "Creatinine Clearance",
                "type": "single",
                "requests_count": 21,
                "reference_range": {
                    "male": "97 - 137 mL/min",
                    "female": "88 - 128 mL/min",
                    "unit": "mL/min"
                }
            },
            {
                "name": "Serum Iron Test Fe++",
                "type": "single",
                "requests_count": 21,
                "reference_range": {
                    "male": "65 - 175 µg/dL",
                    "female": "50 - 170 µg/dL",
                    "unit": "µg/dL"
                }
            },
            {
                "name": "Serum Iron Binding Capacity",
                "type": "single",
                "requests_count": 14,
                "reference_range": {
                    "adult": "250 - 450 µg/dL (TIBC)",
                    "unit": "µg/dL"
                }
            },
            {
                "name": "B2 Microglobulin In Urine",
                "type": "single",
                "requests_count": 11,
                "reference_range": {
                    "general": "< 300 µg/L",
                    "unit": "µg/L"
                }
            },
            {
                "name": "Creatinine in Urine",
                "type": "single",
                "requests_count": 7,
                "reference_range": {
                    "male": "800 - 2000 mg/24h",
                    "female": "600 - 1800 mg/24h",
                    "unit": "mg/24h"
                }
            },
            {
                "name": "Albumin/ Creatinine Ratio in urine",
                "type": "single",
                "requests_count": 5,
                "reference_range": {
                    "general": "< 30 mg/g creatinine",
                    "unit": "mg/g"
                }
            },
            {
                "name": "Antistreptolysin O titer (ASOT)",
                "type": "single",
                "requests_count": 4,
                "reference_range": {
                    "adult": "< 200 IU/mL",
                    "unit": "IU/mL"
                }
            },
            {
                "name": "Lipase",
                "type": "single",
                "requests_count": 3,
                "reference_range": {
                    "adult": "Up to 60 - 160 U/L",
                    "unit": "U/L"
                }
            },
            {
                "name": "Amylase",
                "type": "single",
                "requests_count": 3,
                "reference_range": {
                    "adult": "28 - 100 U/L",
                    "unit": "U/L"
                }
            },
            {
                "name": "CPK-Creatine kinase",
                "type": "single",
                "requests_count": 2,
                "reference_range": {
                    "male": "Up to 171 - 190 U/L",
                    "female": "Up to 145 - 170 U/L",
                    "unit": "U/L"
                }
            },
            {
                "name": "Serum Protein",
                "type": "single",
                "requests_count": 2,
                "reference_range": {
                    "adult": "6.0 - 8.3 g/dL",
                    "unit": "g/dL"
                }
            },
            {
                "name": "Calcium In 24 Hrs Urine",
                "type": "single",
                "requests_count": 1,
                "reference_range": {
                    "general": "100 - 300 mg/24h",
                    "unit": "mg/24h"
                }
            },
            {
                "name": "Transferrin",
                "type": "single",
                "requests_count": 1,
                "reference_range": {
                    "adult": "200 - 360 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "Copper In Blood",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "male": "70 - 140 µg/dL",
                    "female": "80 - 155 µg/dL",
                    "unit": "µg/dL"
                }
            },
            {
                "name": "Galactose-1-Phosphate Uridyltransferase (GALT Enzyme)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal Enzyme Activity",
                    "unit": "U/g Hb"
                }
            },
            {
                "name": "Metabolic Screening by Tandem Mass (TMS) (Quantitative)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal Amino Acid & Acylcarnitine Profile",
                    "unit": "µmol/L"
                }
            },
            {
                "name": "Everolimus - Certican Level",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Therapeutic Trough: 3.0 - 8.0 ng/mL",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Amino Acid Analysis In Serum",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Within Age-Specific Reference Profile",
                    "unit": "µmol/L"
                }
            },
            {
                "name": "Prostatic Fluid Albumin",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Qualitative / Reference Lab Interpretation",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "Organic acid Profile",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Abnormal Organic Aciduria Detected",
                    "unit": "Qualitative / mmol/mol Cr"
                }
            },
            {
                "name": "Metabolic Screening (qualitative)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Normal Screening",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "HOMOCYSTEINE URINE",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Within Reference Limit",
                    "unit": "Qualitative / µmol/24h"
                }
            },
            {
                "name": "MYOGLOBIN IN URINE",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative",
                    "unit": "Qualitative / ng/mL"
                }
            },
            {
                "name": "Amino Acid Analysis In Urine",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Within Age-Specific Urine Amino Acid Range",
                    "unit": "µmol/24h"
                }
            },
            {
                "name": "Red Cell Folate",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "150 - 600 ng/mL",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Fecal Elastase",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal: > 200 µg/g stool",
                    "unit": "µg/g"
                }
            },
            {
                "name": "Acid Phosphatase",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Total ACP: Up to 5.5 - 6.5 U/L",
                    "unit": "U/L"
                }
            },
            {
                "name": "Beta-Hydroxybutyric Acid",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "< 0.5 mmol/L",
                    "unit": "mmol/L"
                }
            },
            {
                "name": "Magnesium in 24 Hrs Urine",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "73 - 122 mg/24h",
                    "unit": "mg/24h"
                }
            },
            {
                "name": "Osmolality Serum",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "275 - 295 mOsm/kg",
                    "unit": "mOsm/kg"
                }
            },
            {
                "name": "Osmolality Urine",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "50 - 1200 mOsm/kg",
                    "unit": "mOsm/kg"
                }
            },
            {
                "name": "Microalbuminurea",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "< 30 mg/24h (< 20 mg/L)",
                    "unit": "mg/24h"
                }
            },
            {
                "name": "Urea Clearance",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "60 - 100 mL/min",
                    "unit": "mL/min"
                }
            },
            {
                "name": "Pretonial Fluid Albumin",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Interpret with Serum Albumin (SAAG)",
                    "unit": "g/dL"
                }
            },
            {
                "name": "ZINC IN BLOOD",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "70 - 120 µg/dL",
                    "unit": "µg/dL"
                }
            },
            {
                "name": "Pretonial Fluid Sugar",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Comparable to Serum Glucose",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "Lithium",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Therapeutic: 0.6 - 1.2 mmol/L",
                    "unit": "mmol/L"
                }
            },
            {
                "name": "Aldolase Level",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "1.0 - 7.5 U/L",
                    "unit": "U/L"
                }
            },
            {
                "name": "Urine Acetone",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "24Hr Urine Protein",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "< 150 mg/24h",
                    "unit": "mg/24h"
                }
            },
            {
                "name": "Benz Jones Protein In Urine",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (No Monoclonal Light Chains)",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Acid Phosphatase (Prostatic) :",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "male": "Up to 2.5 - 3.5 U/L",
                    "unit": "U/L"
                }
            },
            {
                "name": "Chloride In 24 Hrs Urine",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "110 - 250 mEq/24h",
                    "unit": "mEq/24h"
                }
            },
            {
                "name": "Stone Analysis",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Chemical / FTIR Composition Report",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Urine Sugar",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Amylase In 24 Hrs Urine",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Up to 400 - 500 U/24h",
                    "unit": "U/24h"
                }
            },
            {
                "name": "Copper In 24 Hrs Urine",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "15 - 60 µg/24h",
                    "unit": "µg/24h"
                }
            },
            {
                "name": "Pretonial Fluid Protein",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "< 2.5 - 3.0 g/dL (Transudate vs Exudate)",
                    "unit": "g/dL"
                }
            },
            {
                "name": "CPK MB",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Up to 25 U/L (< 5% of Total CK)",
                    "unit": "U/L"
                }
            },
            {
                "name": "Alpha-1-Antitrypsin",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "90 - 200 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "Amyloid A",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "< 6.4 - 10.0 mg/L",
                    "unit": "mg/L"
                }
            },
            {
                "name": "Epanutin(Phenytoin)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Therapeutic: 10 - 20 µg/mL",
                    "unit": "µg/mL"
                }
            },
            {
                "name": "B2 Microglobulin In Serum",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "0.7 - 1.8 mg/L",
                    "unit": "mg/L"
                }
            },
            {
                "name": "(F.K.)Tacrolimus (Prograf)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Therapeutic Trough: 5.0 - 15.0 ng/mL",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Fructosamine (Serum)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "205 - 285 µmol/L",
                    "unit": "µmol/L"
                }
            },
            {
                "name": "Serum Folate",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "3.0 - 17.0 ng/mL",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "S.Ceruloplasmin",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "20 - 60 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "Ammonia",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "15 - 45 µmol/L (25 - 75 µg/dL)",
                    "unit": "µmol/L"
                }
            },
            {
                "name": "HOMOCYSTEINE \"SERUM\"",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "5.0 - 15.0 µmol/L",
                    "unit": "µmol/L"
                }
            },
            {
                "name": "Tegretol (Carbamazepine)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Therapeutic: 4.0 - 12.0 µg/mL",
                    "unit": "µg/mL"
                }
            },
            {
                "name": "Lactate In Blood",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "0.5 - 2.2 mmol/L",
                    "unit": "mmol/L"
                }
            },
            {
                "name": "Depakine (Valproic Acid)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Therapeutic: 50 - 100 µg/mL",
                    "unit": "µg/mL"
                }
            },
            {
                "name": "Digoxin",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Therapeutic: 0.8 - 2.0 ng/mL",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Cyclosporine(CoC2)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Therapeutic Window (Kit/Protocol Dependent)",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "MYOGLOBIN IN SERUM",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "male": "28 - 72 ng/mL",
                    "female": "25 - 58 ng/mL",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Serum Pyruvate level",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "0.03 - 0.10 mmol/L",
                    "unit": "mmol/L"
                }
            },
            {
                "name": "ZINC IN 24HRS URINE",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "300 - 600 µg/24h",
                    "unit": "µg/24h"
                }
            },
            {
                "name": "Sodium in 24 Hrs Urine",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "40 - 220 mEq/24h",
                    "unit": "mEq/24h"
                }
            },
            {
                "name": "Potassium In 24 Hrs Urine",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "25 - 125 mEq/24h",
                    "unit": "mEq/24h"
                }
            },
            {
                "name": "VANILLYL MANDELIC ACID (VMA IN 24 HRS URINE)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "< 6.8 - 7.0 mg/24h",
                    "unit": "mg/24h"
                }
            },
            {
                "name": "Glucose Tolerance Test",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Fasting: < 100 mg/dL | 2h Post-Load: < 140 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "Urine Albumin",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "< 20 - 30 mg/L",
                    "unit": "mg/L"
                }
            },
            {
                "name": "Iron Stain",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Bone Marrow / Smear Iron Stores Assessment",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Tyrosine level",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "30 - 95 µmol/L",
                    "unit": "µmol/L"
                }
            },
            {
                "name": "Protein/Creatinine Ratio in Urine",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "< 0.2 mg/mg creatinine",
                    "unit": "mg/mg"
                }
            },
            {
                "name": "Potassium/ Creatinine Ratio in urine",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Reference Lab / Diet Dependent",
                    "unit": "mEq/g Cr"
                }
            },
            {
                "name": "Calcium/Creatinine Ratio In urine",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "< 0.14 - 0.20 (mg/mg)",
                    "unit": "mg/mg"
                }
            },
            {
                "name": "Serum Renin level",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Upright/Supine Posture & Assay Dependent",
                    "unit": "pg/mL"
                }
            }
        ],
        "panel": [
            {
                "name": "Arterial Blood Gas (ABG)",
                "type": "panel",
                "requests_count": 291,
                "reference_range": {
                    "summary": "غازات الدم الشرياني — تقسيمة 17 عنصر",
                    "unit": "Arterial Blood Gas Panel"
                },
                "panel_breakdown": {
                    "declared_count": 17,
                    "subtests": [
                        {
                            "name": "pH",
                            "range": "7.35 - 7.45",
                            "unit": "pH units"
                        },
                        {
                            "name": "pCO2",
                            "range": "Arterial: 35 - 45 | Venous: 41 - 51",
                            "unit": "mmHg"
                        },
                        {
                            "name": "pO2",
                            "range": "Arterial: 75 - 100 | Venous: 30 - 40",
                            "unit": "mmHg"
                        },
                        {
                            "name": "HCO3",
                            "range": "22 - 28",
                            "unit": "mmol/L"
                        },
                        {
                            "name": "BE",
                            "range": "-2.0 to +2.0",
                            "unit": "mmol/L"
                        },
                        {
                            "name": "cTCO2",
                            "range": "23 - 29.36",
                            "unit": "mmol/L"
                        },
                        {
                            "name": "ABG (Actual Base Excess)",
                            "range": "-3.0 to +3.0",
                            "unit": "mmol/L"
                        },
                        {
                            "name": "SO2",
                            "range": "Arterial: 95 - 100 | Venous: 60 - 75",
                            "unit": "%"
                        },
                        {
                            "name": "FO2Hb (Fraction of Oxyhemoglobin)",
                            "range": "94 - 98",
                            "unit": "%"
                        },
                        {
                            "name": "FHHb (Fraction of Deoxyhemoglobin)",
                            "range": "0.0 - 5.0",
                            "unit": "%"
                        },
                        {
                            "name": "FCOHb (Carboxyhemoglobin)",
                            "range": "0.5 - 1.5",
                            "unit": "%"
                        },
                        {
                            "name": "FMetHb (Methemoglobin)",
                            "range": "0.0 - 1.5",
                            "unit": "%"
                        },
                        {
                            "name": "Hb",
                            "range": "M: 13.5 - 17.5 | F: 12.0 - 16.0",
                            "unit": "g/dL"
                        },
                        {
                            "name": "Anion Gap (AG)",
                            "range": "8 - 16",
                            "unit": "mmol/L"
                        },
                        {
                            "name": "Na",
                            "range": "136 - 145",
                            "unit": "mmol/L"
                        },
                        {
                            "name": "K",
                            "range": "3.5 - 5.1",
                            "unit": "mmol/L"
                        },
                        {
                            "name": "iCa",
                            "range": "1.1 - 1.35",
                            "unit": "mmol/L"
                        },
                        {
                            "name": "Ca++ / Glucose / Lactate",
                            "range": "حسب نوع العينة والجهاز",
                            "unit": "mmol/L"
                        }
                    ]
                }
            },
            {
                "name": "Venous Blood Gas (ABG)",
                "type": "panel",
                "requests_count": 291,
                "reference_range": {
                    "summary": "غازات الدم الوريدي — تقسيمة 15 عنصر",
                    "unit": "Venous Blood Gas Panel"
                },
                "panel_breakdown": {
                    "declared_count": 15,
                    "subtests": [
                        {
                            "name": "pH",
                            "range": "7.35 - 7.45",
                            "unit": "pH units"
                        },
                        {
                            "name": "pCO2",
                            "range": "Arterial: 35 - 45 | Venous: 41 - 51",
                            "unit": "mmHg"
                        },
                        {
                            "name": "pO2",
                            "range": "Arterial: 75 - 100 | Venous: 30 - 40",
                            "unit": "mmHg"
                        },
                        {
                            "name": "HCO3",
                            "range": "22 - 28",
                            "unit": "mmol/L"
                        },
                        {
                            "name": "BE",
                            "range": "-2.0 to +2.0",
                            "unit": "mmol/L"
                        },
                        {           
                            "name": "cTCO2",
                            "range": "23 - 29.36",
                            "unit": "mmol/L"
                        },
                        {
                            "name": "ABG (Actual Base Excess)",
                            "range": "-3.0 to +3.0",
                            "unit": "mmol/L"
                        },
                        {
                            "name": "SO2",
                            "range": "Arterial: 95 - 100 | Venous: 60 - 75",
                            "unit": "%"
                        },
                        {
                            "name": "FO2Hb (Fraction of Oxyhemoglobin)",
                            "range": "94 - 98",
                            "unit": "%"
                        },
                        {
                            "name": "FHHb (Fraction of Deoxyhemoglobin)",
                            "range": "0.0 - 5.0",
                            "unit": "%"
                        },
                        {
                            "name": "FCOHb (Carboxyhemoglobin)",
                            "range": "0.5 - 1.5",
                            "unit": "%"
                        },
                        {
                            "name": "FMetHb (Methemoglobin)",
                            "range": "0.0 - 1.5",
                            "unit": "%"
                        },
                        {
                            "name": "Hb",
                            "range": "M: 13.5 - 17.5 | F: 12.0 - 16.0",
                            "unit": "g/dL"
                        },
                        {
                            "name": "Anion Gap (AG)",
                            "range": "8 - 16",
                            "unit": "mmol/L"
                        },
                        {
                            "name": "k",
                            "range": "3.5 - 5.5",
                            "unit": "mmol/L"
                        },
                        {
                            "name": "Na",
                            "range": "136 - 145",
                            "unit": "mmol/L"
                        }
                    ]
                }
            },
            {
                "name": "ABG Blood Gases",
                "type": "panel",
                "requests_count": 291,
                "reference_range": {
                    "summary": "تحليل غازات الدم — تقسيمة 17 عنصر",
                    "unit": "Blood Gases Panel"
                },
                "panel_breakdown": {
                    "declared_count": 17,
                    "subtests": [
                        {
                            "name": "pH",
                            "range": "7.35 - 7.45",
                            "unit": "pH units"
                        },
                        {
                            "name": "pCO2",
                            "range": "Arterial: 35 - 45 | Venous: 41 - 51",
                            "unit": "mmHg"
                        },
                        {
                            "name": "pO2",
                            "range": "Arterial: 75 - 100 | Venous: 30 - 40",
                            "unit": "mmHg"
                        },
                        {
                            "name": "HCO3- (Actual Bicarbonate)",
                            "range": "22 - 26",
                            "unit": "mmol/L"
                        },
                        {
                            "name": "ABE / SBE (Base Excess)",
                            "range": "-2.0 to +2.0",
                            "unit": "mmol/L"
                        },
                        {
                            "name": "SBC (Standard Bicarbonate)",
                            "range": "21 - 25",
                            "unit": "mmol/L"
                        },
                        {
                            "name": "ABG (Actual Base Excess)",
                            "range": "-3.0 to +3.0",
                            "unit": "mmol/L"
                        },
                        {
                            "name": "sO2% (Oxygen Saturation)",
                            "range": "Arterial: 95 - 100 | Venous: 60 - 75",
                            "unit": "%"
                        },
                        {
                            "name": "FO2Hb (Fraction of Oxyhemoglobin)",
                            "range": "94 - 98",
                            "unit": "%"
                        },
                        {
                            "name": "FHHb (Fraction of Deoxyhemoglobin)",
                            "range": "0.0 - 5.0",
                            "unit": "%"
                        },
                        {
                            "name": "FCOHb (Carboxyhemoglobin)",
                            "range": "0.5 - 1.5",
                            "unit": "%"
                        },
                        {
                            "name": "FMetHb (Methemoglobin)",
                            "range": "0.0 - 1.5",
                            "unit": "%"
                        },
                        {
                            "name": "ctHb (Total Hemoglobin)",
                            "range": "M: 13.5 - 17.5 | F: 12.0 - 16.0",
                            "unit": "g/dL"
                        },
                        {
                            "name": "Anion Gap (AG)",
                            "range": "8 - 16",
                            "unit": "mmol/L"
                        },
                        {
                            "name": "Na+",
                            "range": "136 - 145",
                            "unit": "mmol/L"
                        },
                        {
                            "name": "K+",
                            "range": "3.5 - 5.1",
                            "unit": "mmol/L"
                        },
                        {
                            "name": "Ca++ / Glucose / Lactate",
                            "range": "حسب نوع العينة والجهاز",
                            "unit": "mmol/L"
                        }
                    ]
                }
            },
            {
                "name": "Fasting Or PP Bl. Sugar + Urine Sugar",
                "type": "panel",
                "requests_count": 34,
                "reference_range": {
                    "summary": "Fasting: 70 - 99 mg/dL | 2h PP: < 140 mg/dL | Urine Sugar: Negative",
                    "unit": "mg/dL & Qualitative"
                },
                "panel_breakdown": {
                    "declared_count": 2,
                    "subtests": [
                        {
                            "name": "Fasting or 2h PP Blood Sugar",
                            "range": "Fasting <100 | 2h PP <140",
                            "unit": "mg/dL"
                        },
                        {
                            "name": "Urine Sugar",
                            "range": "Negative",
                            "unit": "Qualitative"
                        }
                    ]
                }
            }
        ]
    },
    "Virology": {
        "single": [
            {
                "name": "HIV by ELISA",
                "type": "single",
                "requests_count": 346,
                "reference_range": {
                    "general": "Negative / Non-Reactive (COI < 1.0)",
                    "unit": "Qualitative / COI"
                }
            },
            {
                "name": "HBSAg by ELISA",
                "type": "single",
                "requests_count": 344,
                "reference_range": {
                    "general": "Negative / Non-Reactive (COI < 1.0)",
                    "unit": "Qualitative / COI"
                }
            },
            {
                "name": "HCV-Ab by ELISA",
                "type": "single",
                "requests_count": 340,
                "reference_range": {
                    "general": "Negative / Non-Reactive (COI < 1.0)",
                    "unit": "Qualitative / COI"
                }
            },
            {
                "name": "HCV-Ab Rapid test",
                "type": "single",
                "requests_count": 10,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "HBSAg Rapid test",
                "type": "single",
                "requests_count": 9,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "HIV Rapid test",
                "type": "single",
                "requests_count": 5,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Cytomegalo Virus (CMV) IgG",
                "type": "single",
                "requests_count": 1,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative / IU/mL"
                }
            },
            {
                "name": "Cytomegalo Virus (CMV) IgM",
                "type": "single",
                "requests_count": 1,
                "reference_range": {
                    "general": "Negative / Non-Reactive (COI < 1.0)",
                    "unit": "Qualitative / COI"
                }
            },
            {
                "name": "Hepatitis B virus surface Ab - (HBs Ab)",
                "type": "single",
                "requests_count": 1,
                "reference_range": {
                    "general": "Non-Immune: < 10 mIU/mL | Immune: >= 10 mIU/mL",
                    "unit": "mIU/mL"
                }
            },
            {
                "name": "H. Pylori Ab IgG Qualitative",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Rubella IgG",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative: < 10 IU/mL | Immune: >= 15 IU/mL",
                    "unit": "IU/mL"
                }
            },
            {
                "name": "Rubella IgM",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative / Index"
                }
            },
            {
                "name": "Toxoplasma IgG",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative / IU/mL"
                }
            },
            {
                "name": "Toxoplasma IgM",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative / Index"
                }
            },
            {
                "name": "Hbe Ab",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative / COI"
                }
            },
            {
                "name": "Hbe Ag",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative / COI"
                }
            },
            {
                "name": "HBC total",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative / COI"
                }
            },
            {
                "name": "Hav Rapid Test",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "HBC Ag (Hepatitis B virus core Ag)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "HCV - AB ( Elisa IMX Axsym)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative / Index"
                }
            },
            {
                "name": "Hepatitis A virus Ab.IgM - (HAV Ab IgM)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative / COI"
                }
            },
            {
                "name": "Hepatitis B virus core IgM - (HBc Ab IgM)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative / COI"
                }
            }
        ],
        "panel": [
            {
                "name": "HIV - Ab & HCV & HBsAg",
                "type": "panel",
                "requests_count": None,
                "reference_range": {
                    "summary": "لوحة الفيروسات الثلاثية: Negative / Non-Reactive",
                    "unit": "Viral Screening Panel"
                },
                "panel_breakdown": {
                    "declared_count": 3,
                    "subtests": [
                        {
                            "name": "HIV - Ab",
                            "range": "Negative / Non-Reactive",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "HCV - Ab",
                            "range": "Negative / Non-Reactive",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "HBsAg",
                            "range": "Negative / Non-Reactive",
                            "unit": "Qualitative"
                        }
                    ]
                }
            }
        ]
    },
    "Coagulation": {
        "single": [
            {
                "name": "Clot Retraction Test.",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Complete Retraction within 1 - 24 hrs (40 - 60% Serum)",
                    "unit": "% / Qualitative"
                }
            },
            {
                "name": "Lupus Anticoagulant Detection",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Not Detected",
                    "unit": "Qualitative / Ratio"
                }
            },
            {
                "name": "Protein C",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "70 - 140 %",
                    "unit": "%"
                }
            },
            {
                "name": "Protein S",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "male": "65 - 140 %",
                    "female": "55 - 130 %",
                    "unit": "%"
                }
            },
            {
                "name": "Von Willebrand factor - antigen",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "50 - 160 %",
                    "unit": "%"
                }
            },
            {
                "name": "Factor VIII Inhibitor",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 0.6 Bethesda Units/mL)",
                    "unit": "BU/mL"
                }
            },
            {
                "name": "Factor V Activity",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "50 - 150 %",
                    "unit": "%"
                }
            },
            {
                "name": "Factor IX Activity",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "50 - 150 %",
                    "unit": "%"
                }
            },
            {
                "name": "Bleeding Time",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "2 - 7 minutes (Ivy Method)",
                    "unit": "minutes"
                }
            },
            {
                "name": "Clotting Time",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "5 - 11 minutes (Lee-White Method)",
                    "unit": "minutes"
                }
            },
            {
                "name": "Fibrinogen Level",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "200 - 400 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "Anti-thrombin III (AT-III)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "80 - 120 %",
                    "unit": "%"
                }
            },
            {
                "name": "Von willebrand factor - activity",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "50 - 150 %",
                    "unit": "%"
                }
            },
            {
                "name": "FACTOR X",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "50 - 150 %",
                    "unit": "%"
                }
            },
            {
                "name": "FACTOR XI",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "50 - 150 %",
                    "unit": "%"
                }
            },
            {
                "name": "FACTOR XII",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "50 - 150 %",
                    "unit": "%"
                }
            },
            {
                "name": "FACTOR VII",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "50 - 150 %",
                    "unit": "%"
                }
            },
            {
                "name": "Factor VIII Assay",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "50 - 150 %",
                    "unit": "%"
                }
            },
            {
                "name": "Factor IX Inhibitor Assay",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 0.6 Bethesda Units/mL)",
                    "unit": "BU/mL"
                }
            },
            {
                "name": "Anti Factor X activity",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Prophylactic: 0.2 - 0.5 IU/mL | Therapeutic: 0.5 - 1.0 IU/mL",
                    "unit": "IU/mL"
                }
            },
            {
                "name": "Factor VIII Activity",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "50 - 150 %",
                    "unit": "%"
                }
            },
            {
                "name": "Activated Partial Thromboplastin Time (PTT)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "25 - 35 seconds",
                    "unit": "seconds"
                }
            },
            {
                "name": "Thrombin Time",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "14 - 19 seconds",
                    "unit": "seconds"
                }
            }
        ],
        "panel": [
            {
                "name": "PT – PTT – INR",
                "type": "panel",
                "requests_count": 772,
                "reference_range": {
                    "summary": "PT: 11.0-13.5s | INR: 0.8-1.2 | PTT: 25-35s",
                    "unit": "Coagulation Panel"
                },
                "panel_breakdown": {
                    "declared_count": 5,
                    "subtests": [
                        {
                            "name": "Prothrombin Time (PT)",
                            "range": "11.0 - 13.5",
                            "unit": "seconds"
                        },
                        {
                            "name": "PT Control",
                            "range": "11.5 - 13.0",
                            "unit": "seconds"
                        },
                        {
                            "name": "PT Activity / Concentration %",
                            "range": "70 - 130",
                            "unit": "%"
                        },
                        {
                            "name": "INR (International Normalized Ratio)",
                            "range": "0.8 - 1.2 (Therapeutic: 2.0 - 3.0)",
                            "unit": "Ratio"
                        },
                        {
                            "name": "Activated Partial Thromboplastin Time (PTT)",
                            "range": "25 - 35",
                            "unit": "seconds"
                        }
                    ]
                }
            }
        ]
    },
    "Bacteriology": {
        "single": [
            {
                "name": "Gram Stain",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Organisms Seen / Normal Flora",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Aspergillus Culture",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Fungal Growth",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Prostatic Fluid Culture & Sensitivity",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Pathogenic Growth",
                    "unit": "Qualitative / AST"
                }
            },
            {
                "name": "Bronchial Fluid Culture And Sensitivity",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Pathogenic Growth",
                    "unit": "Qualitative / AST"
                }
            },
            {
                "name": "Vaginal Culture For Fungi",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Candida / Fungal Growth",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Brain Abscess Culture And Sensitivity",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Growth (Sterile)",
                    "unit": "Qualitative / AST"
                }
            },
            {
                "name": "Cervical Discharge Culture And Sensitivity",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Pathogenic Growth",
                    "unit": "Qualitative / AST"
                }
            },
            {
                "name": "Amniotic Fluid Culture",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Growth (Sterile)",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Culture for Fungi",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Fungal Growth",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Anaerobic Culture",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Anaerobic Growth",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Pretonial Fluid Culture & Sensitivity",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Growth (Sterile)",
                    "unit": "Qualitative / AST"
                }
            },
            {
                "name": "Bronchial Lavage Culture And Sensitivity",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Pathogenic Growth",
                    "unit": "Qualitative / AST"
                }
            },
            {
                "name": "Synovial fluid culture& sensitivity",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Growth (Sterile)",
                    "unit": "Qualitative / AST"
                }
            },
            {
                "name": "CSF culture& sensitivity",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Growth (Sterile)",
                    "unit": "Qualitative / AST"
                }
            },
            {
                "name": "Bone marrow culture& sensitivity",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Growth (Sterile)",
                    "unit": "Qualitative / AST"
                }
            },
            {
                "name": "Bone biopsy culture& sensitivity",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Growth (Sterile)",
                    "unit": "Qualitative / AST"
                }
            },
            {
                "name": "Soft tissue biopsy culture& sensitivity",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Pathogenic Growth",
                    "unit": "Qualitative / AST"
                }
            },
            {
                "name": "Semen culture& sensitivity",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Pathogenic Growth",
                    "unit": "Qualitative / AST"
                }
            },
            {
                "name": "Saliva culture& sensitivity",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal Oral Flora",
                    "unit": "Qualitative / AST"
                }
            },
            {
                "name": "Culture-Sensitivity For Stool",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Enteric Pathogens Isolated",
                    "unit": "Qualitative / AST"
                }
            }
        ],
        "panel": [
            {
                "name": "Urine culture& sensitivity",
                "type": "panel",
                "requests_count": 47,
                "reference_range": {
                    "summary": "No Significant Bacteriuria (< 10^3 CFU/mL)",
                    "unit": "Culture & AST Panel"
                },
                "panel_breakdown": {
                    "declared_count": 10,
                    "subtests": [
                        {
                            "name": "Specimen Type",
                            "range": "Midstream Urine / Catheter",
                            "unit": "Info"
                        },
                        {
                            "name": "Gram Stain / Direct Microscopy",
                            "range": "No Organisms Seen",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Colony Count",
                            "range": "< 10^3 CFU/mL (No Significant Growth)",
                            "unit": "CFU/mL"
                        },
                        {
                            "name": "Culture Growth Result",
                            "range": "No Growth after 24-48 hrs",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Isolated Organism 1",
                            "range": "None",
                            "unit": "Identification"
                        },
                        {
                            "name": "Isolated Organism 2",
                            "range": "None",
                            "unit": "Identification"
                        },
                        {
                            "name": "Antibiotic Sensitivity (Sensitive - S)",
                            "range": "Per CLSI / EUCAST",
                            "unit": "AST"
                        },
                        {
                            "name": "Antibiotic Sensitivity (Intermediate - I)",
                            "range": "Per CLSI / EUCAST",
                            "unit": "AST"
                        },
                        {
                            "name": "Antibiotic Sensitivity (Resistant - R)",
                            "range": "Per CLSI / EUCAST",
                            "unit": "AST"
                        },
                        {
                            "name": "Microbiologist Comment",
                            "range": "Clinical Correlation",
                            "unit": "Note"
                        }
                    ]
                }
            },
            {
                "name": "Blood Culture",
                "type": "panel",
                "requests_count": 38,
                "reference_range": {
                    "summary": "No Bacterial or Fungal Growth after 5-7 Days",
                    "unit": "Culture & AST Panel"
                },
                "panel_breakdown": {
                    "declared_count": 6,
                    "subtests": [
                        {
                            "name": "Specimen / Bottle Type",
                            "range": "Aerobic / Anaerobic",
                            "unit": "Info"
                        },
                        {
                            "name": "Incubation Period",
                            "range": "Up to 5-7 Days (Negative)",
                            "unit": "Days"
                        },
                        {
                            "name": "Gram Stain",
                            "range": "No Organisms Seen",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Culture Result",
                            "range": "No Bacterial or Fungal Growth",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Isolated Organism",
                            "range": "None",
                            "unit": "Identification"
                        },
                        {
                            "name": "Antimicrobial Susceptibility (AST)",
                            "range": "Per CLSI / EUCAST",
                            "unit": "AST"
                        }
                    ]
                }
            },
            {
                "name": "Culture & Sensitivity",
                "type": "panel",
                "requests_count": 35,
                "reference_range": {
                    "summary": "No Pathogenic Growth",
                    "unit": "Culture & AST Panel"
                },
                "panel_breakdown": {
                    "declared_count": 6,
                    "subtests": [
                        {
                            "name": "Specimen / Bottle Type",
                            "range": "Aerobic / Anaerobic",
                            "unit": "Info"
                        },
                        {
                            "name": "Incubation Period",
                            "range": "Up to 5-7 Days (Negative)",
                            "unit": "Days"
                        },
                        {
                            "name": "Gram Stain",
                            "range": "No Organisms Seen",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Culture Result",
                            "range": "No Bacterial or Fungal Growth",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Isolated Organism",
                            "range": "None",
                            "unit": "Identification"
                        },
                        {
                            "name": "Antimicrobial Susceptibility (AST)",
                            "range": "Per CLSI / EUCAST",
                            "unit": "AST"
                        }
                    ]
                }
            },
            {
                "name": "Pus swab culture& sensitivity",
                "type": "panel",
                "requests_count": 3,
                "reference_range": {
                    "summary": "No Pathogenic Growth",
                    "unit": "Culture & AST Panel"
                },
                "panel_breakdown": {
                    "declared_count": 7,
                    "subtests": [
                        {
                            "name": "Specimen Source",
                            "range": "Swab / Fluid",
                            "unit": "Info"
                        },
                        {
                            "name": "Gram Stain",
                            "range": "No Organisms Seen",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Culture Growth",
                            "range": "No Growth after 48 hrs",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Isolated Organism",
                            "range": "None",
                            "unit": "Identification"
                        },
                        {
                            "name": "Sensitive Antibiotics (S)",
                            "range": "Per CLSI / EUCAST",
                            "unit": "AST"
                        },
                        {
                            "name": "Intermediate Antibiotics (I)",
                            "range": "Per CLSI / EUCAST",
                            "unit": "AST"
                        },
                        {
                            "name": "Resistant Antibiotics (R)",
                            "range": "Per CLSI / EUCAST",
                            "unit": "AST"
                        }
                    ]
                }
            },
            {
                "name": "Pleural Fluid Culture and Sensitivity",
                "type": "panel",
                "requests_count": 2,
                "reference_range": {
                    "summary": "No Growth (Sterile)",
                    "unit": "Culture & AST Panel"
                },
                "panel_breakdown": {
                    "declared_count": 7,
                    "subtests": [
                        {
                            "name": "Specimen Source",
                            "range": "Swab / Fluid",
                            "unit": "Info"
                        },
                        {
                            "name": "Gram Stain",
                            "range": "No Organisms Seen",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Culture Growth",
                            "range": "No Growth after 48 hrs",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Isolated Organism",
                            "range": "None",
                            "unit": "Identification"
                        },
                        {
                            "name": "Sensitive Antibiotics (S)",
                            "range": "Per CLSI / EUCAST",
                            "unit": "AST"
                        },
                        {
                            "name": "Intermediate Antibiotics (I)",
                            "range": "Per CLSI / EUCAST",
                            "unit": "AST"
                        },
                        {
                            "name": "Resistant Antibiotics (R)",
                            "range": "Per CLSI / EUCAST",
                            "unit": "AST"
                        }
                    ]
                }
            },
            {
                "name": "Pericardial Fluid Culture",
                "type": "panel",
                "requests_count": None,
                "reference_range": {
                    "summary": "No Growth (Sterile)",
                    "unit": "Culture Panel"
                },
                "panel_breakdown": {
                    "declared_count": 3,
                    "subtests": [
                        {
                            "name": "Direct Smear / Gram Stain",
                            "range": "No Organisms Seen",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Culture Growth Result",
                            "range": "No Growth",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Isolated Organism",
                            "range": "None",
                            "unit": "Identification"
                        }
                    ]
                }
            },
            {
                "name": "Ascitic Fluid Culture",
                "type": "panel",
                "requests_count": None,
                "reference_range": {
                    "summary": "No Growth (Sterile)",
                    "unit": "Culture Panel"
                },
                "panel_breakdown": {
                    "declared_count": 3,
                    "subtests": [
                        {
                            "name": "Direct Smear / Gram Stain",
                            "range": "No Organisms Seen",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Culture Growth Result",
                            "range": "No Growth",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Isolated Organism",
                            "range": "None",
                            "unit": "Identification"
                        }
                    ]
                }
            },
            {
                "name": "Pleural fluid culture& sensitivity",
                "type": "panel",
                "requests_count": None,
                "reference_range": {
                    "summary": "No Growth (Sterile)",
                    "unit": "Culture & AST Panel"
                },
                "panel_breakdown": {
                    "declared_count": 7,
                    "subtests": [
                        {
                            "name": "Specimen Source",
                            "range": "Swab / Fluid",
                            "unit": "Info"
                        },
                        {
                            "name": "Gram Stain",
                            "range": "No Organisms Seen",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Culture Growth",
                            "range": "No Growth after 48 hrs",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Isolated Organism",
                            "range": "None",
                            "unit": "Identification"
                        },
                        {
                            "name": "Sensitive Antibiotics (S)",
                            "range": "Per CLSI / EUCAST",
                            "unit": "AST"
                        },
                        {
                            "name": "Intermediate Antibiotics (I)",
                            "range": "Per CLSI / EUCAST",
                            "unit": "AST"
                        },
                        {
                            "name": "Resistant Antibiotics (R)",
                            "range": "Per CLSI / EUCAST",
                            "unit": "AST"
                        }
                    ]
                }
            },
            {
                "name": "Stool culture& sensitivity",
                "type": "panel",
                "requests_count": None,
                "reference_range": {
                    "summary": "No Salmonella / Shigella / Enteric Pathogens",
                    "unit": "Culture & AST Panel"
                },
                "panel_breakdown": {
                    "declared_count": 8,
                    "subtests": [
                        {
                            "name": "Specimen Type",
                            "range": "Midstream Urine / Catheter",
                            "unit": "Info"
                        },
                        {
                            "name": "Gram Stain / Direct Microscopy",
                            "range": "No Organisms Seen",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Culture Growth Result",
                            "range": "No Growth after 24-48 hrs",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Isolated Organism 1",
                            "range": "None",
                            "unit": "Identification"
                        },
                        {
                            "name": "Isolated Organism 2",
                            "range": "None",
                            "unit": "Identification"
                        },
                        {
                            "name": "Antibiotic Sensitivity (Sensitive - S)",
                            "range": "Per CLSI / EUCAST",
                            "unit": "AST"
                        },
                        {
                            "name": "Antibiotic Sensitivity (Intermediate - I)",
                            "range": "Per CLSI / EUCAST",
                            "unit": "AST"
                        },
                        {
                            "name": "Antibiotic Sensitivity (Resistant - R)",
                            "range": "Per CLSI / EUCAST",
                            "unit": "AST"
                        }
                    ]
                }
            },
            {
                "name": "Sputum culture& sensitivity",
                "type": "panel",
                "requests_count": None,
                "reference_range": {
                    "summary": "Normal Respiratory Flora / No Pathogens",
                    "unit": "Culture & AST Panel"
                },
                "panel_breakdown": {
                    "declared_count": 9,
                    "subtests": [
                        {
                            "name": "Specimen Type",
                            "range": "Midstream Urine / Catheter",
                            "unit": "Info"
                        },
                        {
                            "name": "Gram Stain / Direct Microscopy",
                            "range": "No Organisms Seen",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Culture Growth Result",
                            "range": "No Growth after 24-48 hrs",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Isolated Organism 1",
                            "range": "None",
                            "unit": "Identification"
                        },
                        {
                            "name": "Isolated Organism 2",
                            "range": "None",
                            "unit": "Identification"
                        },
                        {
                            "name": "Antibiotic Sensitivity (Sensitive - S)",
                            "range": "Per CLSI / EUCAST",
                            "unit": "AST"
                        },
                        {
                            "name": "Antibiotic Sensitivity (Intermediate - I)",
                            "range": "Per CLSI / EUCAST",
                            "unit": "AST"
                        },
                        {
                            "name": "Antibiotic Sensitivity (Resistant - R)",
                            "range": "Per CLSI / EUCAST",
                            "unit": "AST"
                        },
                        {
                            "name": "Microbiologist Comment",
                            "range": "Clinical Correlation",
                            "unit": "Note"
                        }
                    ]
                }
            },
            {
                "name": "C/S Pericardial Fluid",
                "type": "panel",
                "requests_count": None,
                "reference_range": {
                    "summary": "No Growth (Sterile)",
                    "unit": "Culture Panel"
                },
                "panel_breakdown": {
                    "declared_count": 3,
                    "subtests": [
                        {
                            "name": "Direct Smear / Gram Stain",
                            "range": "No Organisms Seen",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Culture Growth Result",
                            "range": "No Growth",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Isolated Organism",
                            "range": "None",
                            "unit": "Identification"
                        }
                    ]
                }
            }
        ]
    },
    "Pathology": {
        "single": [
            {
                "name": "Phenylalanineunspecified Specimen",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal / Negative Screening (< 2.0 mg/dL)",
                    "unit": "mg/dL / Qualitative"
                }
            },
            {
                "name": "Trephine Biopsy Puncture & Examination",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Histopathological Evaluation Report",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Urine Cytology",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative for High-Grade Urothelial Carcinoma",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Prostatic Fluid Cytology",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative for Malignant Cells",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Pretonial Fluid Cytology",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative for Malignant Cells",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "CSF Cytology",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative for Malignant Cells",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Large Specimen",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Histopathological Gross & Microscopic Report",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Small Specimen",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Histopathological Gross & Microscopic Report",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Body Fluid Microscopic Examination (pathology)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Cytological & Microscopic Interpretation",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Bone Marrow Aspiration",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normocellular Marrow / Hematopathological Report",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Bone Marrow Biopsy",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normocellular Trilineage Hematopoiesis",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Tissue Typing For Bm Transplantation",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "HLA Allele Match Report",
                    "unit": "HLA Typing"
                }
            },
            {
                "name": "Cytology",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative for Intraepithelial Lesion or Malignancy",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Examination Of Bone Marrow Biopsy",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Histopathological & IHC Evaluation",
                    "unit": "Qualitative"
                }
            }
        ],
        "panel": []
    },
    "Serology": {
        "single": [
            {
                "name": "Rheumatoid Factor",
                "type": "single",
                "requests_count": 6,
                "reference_range": {
                    "adult": "< 14 - 20 IU/mL (Negative)",
                    "unit": "IU/mL"
                }
            },
            {
                "name": "IgG",
                "type": "single",
                "requests_count": 4,
                "reference_range": {
                    "adult": "700 - 1600 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "IgA",
                "type": "single",
                "requests_count": 3,
                "reference_range": {
                    "adult": "70 - 400 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "IgM",
                "type": "single",
                "requests_count": 2,
                "reference_range": {
                    "adult": "40 - 230 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "RPR-VDRL",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Non-Reactive",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Malaria Test",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (No Malaria Antigen Detected)",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Anti Bilharzial Ab",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Titer < 1:80",
                    "unit": "Qualitative / Titer"
                }
            },
            {
                "name": "Treponema Pallidum Hemagglutinin -(TPHA)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Non-Reactive (< 1:80)",
                    "unit": "Qualitative / Titer"
                }
            },
            {
                "name": "Falaria Film",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (No Microfilaria Seen)",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Malaria Film",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (No Plasmodium Parasites Seen)",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Rose Waaler",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 1:16 / < 8 IU/mL)",
                    "unit": "Qualitative / Titer"
                }
            },
            {
                "name": "Quantiferon T.B. -gold (IGRA)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 0.35 IU/mL TB1/TB2 - Nil)",
                    "unit": "Qualitative / IU/mL"
                }
            },
            {
                "name": "Brucella",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (Titer < 1:80)",
                    "unit": "Titer"
                }
            },
            {
                "name": "Widal",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (O & H Titers < 1:80)",
                    "unit": "Titer"
                }
            },
            {
                "name": "Ziehl Nielsen Stain",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (No Acid-Fast Bacilli Seen)",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "T.B Sputum Test",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative for Mycobacterium tuberculosis",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Monospot Test",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (No Heterophile Antibodies)",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Bilharzial antigen in serum",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative",
                    "unit": "Qualitative"
                }
            }
        ],
        "panel": []
    },
    "Hormones&Tumers": {
        "single": [
            {
                "name": "Thyroid Stimulating Hormone (TSH)",
                "type": "single",
                "requests_count": 1485,
                "reference_range": {
                    "adult": "0.27 - 4.20 µIU/mL",
                    "unit": "µIU/mL"
                }
            },
            {
                "name": "T4 (Free)",
                "type": "single",
                "requests_count": 1423,
                "reference_range": {
                    "adult": "0.93 - 1.70 ng/dL (12 - 22 pmol/L)",
                    "unit": "ng/dL"
                }
            },
            {
                "name": "T3 (Free)",
                "type": "single",
                "requests_count": 1335,
                "reference_range": {
                    "adult": "2.0 - 4.4 pg/mL (3.1 - 6.8 pmol/L)",
                    "unit": "pg/mL"
                }
            },
            {
                "name": "Vit D 25 Hydroxy Cholecalciferol",
                "type": "single",
                "requests_count": 354,
                "reference_range": {
                    "general": "Deficient: < 20 | Insufficient: 20 - 29 | Sufficient: 30 - 100 ng/mL",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Carcino-Embryonic Antigen",
                "type": "single",
                "requests_count": 216,
                "reference_range": {
                    "general": "Non-Smoker: < 3.0 ng/mL | Smoker: < 5.0 ng/mL",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Cancer Antigen (CA 199)",
                "type": "single",
                "requests_count": 121,
                "reference_range": {
                    "general": "< 37.0 U/mL",
                    "unit": "U/mL"
                }
            },
            {
                "name": "Cancer Antigen (CA 15.3)",
                "type": "single",
                "requests_count": 118,
                "reference_range": {
                    "general": "< 25.0 - 30.0 U/mL",
                    "unit": "U/mL"
                }
            },
            {
                "name": "PSA-Total",
                "type": "single",
                "requests_count": 108,
                "reference_range": {
                    "male": "< 4.0 ng/mL (Age Dependent)",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Free PSA",
                "type": "single",
                "requests_count": 97,
                "reference_range": {
                    "male": "Free/Total PSA Ratio > 25% (Low Risk)",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Alpha Feto-Protein",
                "type": "single",
                "requests_count": 91,
                "reference_range": {
                    "adult": "< 10.0 ng/mL (Non-Pregnant Adult)",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Cancer Antigen (CA 125)",
                "type": "single",
                "requests_count": 88,
                "reference_range": {
                    "general": "< 35.0 U/mL",
                    "unit": "U/mL"
                }
            },
            {
                "name": "Ferritin",
                "type": "single",
                "requests_count": 73,
                "reference_range": {
                    "male": "30 - 400 ng/mL",
                    "female": "13 - 150 ng/mL",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Parathyroid Hormone (PTH)",
                "type": "single",
                "requests_count": 31,
                "reference_range": {
                    "adult": "15 - 65 pg/mL",
                    "unit": "pg/mL"
                }
            },
            {
                "name": "Thyroglobulin In Serum",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "1.4 - 78.0 ng/mL (Athyreotic: < 0.1 ng/mL)",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Anti Thyroglobulin Ab",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "< 115 IU/mL (Negative)",
                    "unit": "IU/mL"
                }
            },
            {
                "name": "FSH(Follicle Stimulating Hormone) in serum",
                "type": "single",
                "requests_count": 27,
                "reference_range": {
                    "male": "1.5 - 12.4 mIU/mL",
                    "female": "Follicular: 3.5-12.5 | Ovulatory: 4.7-21.5 | Luteal: 1.7-7.7 | Postmenopause: 25.8-134.8",
                    "unit": "mIU/mL"
                }
            },
            {
                "name": "LH (Luteinizing Hormone) In Serum",
                "type": "single",
                "requests_count": 24,
                "reference_range": {
                    "male": "1.7 - 8.6 mIU/mL",
                    "female": "Follicular: 2.4-12.6 | Ovulatory: 14.0-95.6 | Luteal: 1.0-11.4 | Postmenopause: 7.7-58.5",
                    "unit": "mIU/mL"
                }
            },
            {
                "name": "Estradiol E2 In Serum",
                "type": "single",
                "requests_count": 23,
                "reference_range": {
                    "male": "11 - 44 pg/mL",
                    "female": "Follicular: 12-166 | Ovulatory: 85-498 | Luteal: 43-211 | Postmenopause: < 55",
                    "unit": "pg/mL"
                }
            },
            {
                "name": "Testosterone In Serum",
                "type": "single",
                "requests_count": 15,
                "reference_range": {
                    "male": "249 - 836 ng/dL",
                    "female": "8 - 48 ng/dL",
                    "unit": "ng/dL"
                }
            },
            {
                "name": "Procalcitonin",
                "type": "single",
                "requests_count": 12,
                "reference_range": {
                    "general": "Normal: < 0.05 ng/mL (Low Sepsis Risk: < 0.5 ng/mL)",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Quantitative B-Hcg",
                "type": "single",
                "requests_count": 9,
                "reference_range": {
                    "general": "Non-Pregnant: < 5.0 mIU/mL",
                    "unit": "mIU/mL"
                }
            },
            {
                "name": "Prolactin In Serum",
                "type": "single",
                "requests_count": 6,
                "reference_range": {
                    "male": "4.0 - 15.2 ng/mL",
                    "female": "4.8 - 23.3 ng/mL (Non-Pregnant)",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Cortisol-Pm In Serum",
                "type": "single",
                "requests_count": 4,
                "reference_range": {
                    "general": "Evening (4-8 PM): 2.3 - 11.9 µg/dL",
                    "unit": "µg/dL"
                }
            },
            {
                "name": "Troponin Quantitative",
                "type": "single",
                "requests_count": 3,
                "reference_range": {
                    "general": "< 0.014 ng/mL (< 14 ng/L hs-TnT)",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Cortisol-Am In Serum",
                "type": "single",
                "requests_count": 3,
                "reference_range": {
                    "general": "Morning (7-10 AM): 6.2 - 19.4 µg/dL",
                    "unit": "µg/dL"
                }
            },
            {
                "name": "Vitamin B12 level",
                "type": "single",
                "requests_count": 3,
                "reference_range": {
                    "adult": "197 - 771 pg/mL",
                    "unit": "pg/mL"
                }
            },
            {
                "name": "Free Testosterone In Serum",
                "type": "single",
                "requests_count": 2,
                "reference_range": {
                    "male": "5.0 - 21.0 pg/mL",
                    "female": "0.1 - 6.4 pg/mL",
                    "unit": "pg/mL"
                }
            },
            {
                "name": "Progesterone In Serum",
                "type": "single",
                "requests_count": 1,
                "reference_range": {
                    "male": "< 0.2 ng/mL",
                    "female": "Follicular: 0.1-0.9 | Luteal: 1.8-24.0 | Postmenopause: < 0.2",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Troponin Rapid Test",
                "type": "single",
                "requests_count": 1,
                "reference_range": {
                    "general": "Negative",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "ADH (Antidiuretic Hormone)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "1.0 - 5.0 pg/mL (Osmolality Dependent)",
                    "unit": "pg/mL"
                }
            },
            {
                "name": "Serum DHEA (Dehydroepiandrosterone Hormone)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "male": "1.8 - 12.5 ng/mL",
                    "female": "1.3 - 9.8 ng/mL",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Progesterone ( PR Receptors )",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 1% Nuclear Staining) / Positive (>= 1%)",
                    "unit": "Qualitative / %"
                }
            },
            {
                "name": "Growth Hormone Stimulation by Insulin",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Peak GH > 5.0 - 10.0 ng/mL",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Urine Pregnancy Test",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Qualitative B-Hcg",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "17 Alpha Oh Progesterone (Neo Scr)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Adult M: 0.5 - 2.1 ng/mL | F Follicular: 0.1 - 0.8 | Luteal: 0.6 - 2.3 ng/mL",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Chromogranin A",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "< 100 ng/mL",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Anti Insulin Antibody In Serum",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 0.4 U/mL)",
                    "unit": "U/mL"
                }
            },
            {
                "name": "Anti Thyroid Peroxidse Ab",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "< 34 IU/mL (Negative)",
                    "unit": "IU/mL"
                }
            },
            {
                "name": "Cortisol 24 Hrs In Urine",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "3.5 - 45.0 µg/24h",
                    "unit": "µg/24h"
                }
            },
            {
                "name": "ERYTHROPOIETIN (EPO) IN SERUM",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "4.3 - 29.0 mIU/mL",
                    "unit": "mIU/mL"
                }
            },
            {
                "name": "Insulin (Fasting) In Serum",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "2.6 - 24.9 µIU/mL",
                    "unit": "µIU/mL"
                }
            },
            {
                "name": "Insulin After 2 Hours In Serum",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "< 60 - 80 µIU/mL (Post-Glucose Load)",
                    "unit": "µIU/mL"
                }
            },
            {
                "name": "DHEAS",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "male": "80 - 560 µg/dL",
                    "female": "35 - 430 µg/dL (Age Dependent)",
                    "unit": "µg/dL"
                }
            },
            {
                "name": "Insulin-like Growth Factor-1 (IGF-1)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Age & Sex Dependent (Adult: ~80 - 280 ng/mL)",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "C-Peptide PP ( After 2Hr ) In Serum",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "3.0 - 9.0 ng/mL",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "C-Peptide Fasting",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "1.1 - 4.4 ng/mL",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Calcitonin (Thyro-Calcitonin) In Serum",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "male": "< 9.5 pg/mL",
                    "female": "< 6.4 pg/mL",
                    "unit": "pg/mL"
                }
            },
            {
                "name": "Acth Am In Plasma",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "7.2 - 63.3 pg/mL (Morning)",
                    "unit": "pg/mL"
                }
            },
            {
                "name": "Acth Pm In Plasma",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "< 30 pg/mL (Afternoon/Evening)",
                    "unit": "pg/mL"
                }
            },
            {
                "name": "GH Growth Hormone In Serum",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "male": "< 3.0 ng/mL",
                    "female": "< 8.0 ng/mL",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Triiodothyronine (T3)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "0.8 - 2.0 ng/mL",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Thyroxine (T4)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "5.1 - 14.1 µg/dL",
                    "unit": "µg/dL"
                }
            },
            {
                "name": "Cancer Antigen (CA 72.4)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "< 6.9 U/mL",
                    "unit": "U/mL"
                }
            },
            {
                "name": "Cortisol In Urine",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "3.5 - 45.0 µg/24h",
                    "unit": "µg/24h"
                }
            },
            {
                "name": "Growth Hormone (GH ) Stimulation Test",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Peak GH > 5.0 - 10.0 ng/mL",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Growth Hormone Stimulation by Clonidine",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Peak GH > 5.0 - 10.0 ng/mL",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Growth Hormone Stimulation By Exercise",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Peak GH > 5.0 - 10.0 ng/mL",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Growth Hormone Stimulation by L-DOPA",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Peak GH > 5.0 - 10.0 ng/mL",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Cortisol/ Creatinine Ratio in urine",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "< 25 - 30 µg/g creatinine",
                    "unit": "µg/g Cr"
                }
            },
            {
                "name": "Plasma aldosterone",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Supine: 3 - 16 ng/dL | Upright: 7 - 30 ng/dL",
                    "unit": "ng/dL"
                }
            }
        ],
        "panel": []
    },
    "Imm.Histo": {
        "single": [
            {
                "name": "Monoclonal Antibody : CD20",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "MONOCLONAL ANTIBODY (CD21)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "MONOCLONAL ANTIBODY: CD4",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "CD 15",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "CD 3",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "CD 5",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "HER-2/NEU IHC",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody: S100 Protein",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "MONOCLONAL ANTIBODY (CK19)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody: P53",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody (p63)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody: (TDT)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "MONOCLONAL ANTIBODY: (TTF-1)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody: EMA",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "MONOCLONAL ANTIBODY: HEPATOCYTE (HEP PAR1)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody (MUM-1)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody: (Inhibin)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody: Bcl-2",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody: Bcl-6",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody: Thyroglobulin",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody: Desmin",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody: Cytokeratin20 (CK20)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody: Cytokeratin 5/6 (CK5/6)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody: Cytokeratin7 (CK7)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody: Cyclin D 1",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "MONOCLONAL ANTIBODY: SYNAPTOPHYSIN",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody: Vimentin",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "MONOCLONAL ANTIBODY: (CD 117) C-KIT",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody :CD30",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody: (CD45) LCA",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody: CD99",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody: CDX2",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody: (HMB45)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody: Ki 67 (MIB-1)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody: CD8",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody: Calretinin",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Her-2-neu by SISH",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "IMMUNOHISTOCHEMISTRY DOG 1",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Immunophenotyping : CD61",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "CD 10",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "CD 14",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "CD 19",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "CD 2",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "CD 7",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "CD 138",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Immunophenotyping :CD103",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Immunophenotyping :CD13",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Immunophenotyping :CD16",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Immunophenotyping :CD20",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Immunophenotyping :CD23",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Immunophenotyping :CD25",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Immunophenotyping :CD3",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Immunophenotyping :CD33",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Immunophenotyping :CD34",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Immunophenotyping :CD38",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Immunophenotyping :CD41",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Immunophenotyping :CD 45",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Immunophenotyping :CD56",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Immunophenotyping :CD8",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "CD113",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody : CDs (for each)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "PAX8 by Immunohistochemistry",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody: CD15",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Monoclonal Antibody: CD5",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "MONOCLONAL ANTIBODY: MYOGENIN",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "MONOCLONAL ANTIBODY: WT-1",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "MONOCLONAL ANTIBODY: NSE",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Immunophenotyping :CD10",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Immunophenotyping :CD19",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Immunophenotyping :CD55",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            },
            {
                "name": "Immunophenotyping :CD59",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity (Pathologist Interpretation)",
                    "unit": "IHC / Flow"
                }
            }
        ],
        "panel": []
    },
    "Immunology2": {
        "single": [
            {
                "name": "Anti C.C.P. Antibodies",
                "type": "single",
                "requests_count": 2,
                "reference_range": {
                    "general": "Negative: < 20 U/mL",
                    "unit": "U/mL"
                }
            },
            {
                "name": "HELICOBACTER PYLORI ANTIGEN (IN STOOL)",
                "type": "single",
                "requests_count": 1,
                "reference_range": {
                    "general": "Negative",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "EBV IgG",
                "type": "single",
                "requests_count": 1,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative / U/mL"
                }
            },
            {
                "name": "EBV IgM",
                "type": "single",
                "requests_count": 1,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative / U/mL"
                }
            },
            {
                "name": "Acetyl Choline Receptor Abs.",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative: < 0.4 nmol/L",
                    "unit": "nmol/L"
                }
            },
            {
                "name": "Single PRA Ag (Class I)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / 0% PRA",
                    "unit": "% / MFI"
                }
            },
            {
                "name": "Single PRA Ag (Class II)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / 0% PRA",
                    "unit": "% / MFI"
                }
            },
            {
                "name": "HLA (Human Leucocyte Antigen) Class Ii (Dq)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Allele Typing Report",
                    "unit": "HLA Typing"
                }
            },
            {
                "name": "HLA Class I",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Allele Typing Report",
                    "unit": "HLA Typing"
                }
            },
            {
                "name": "HLA B27",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Platelet Antibodies",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Scleroderma (Scl-70) (Ena) Antibody IgG",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 20 U/mL)",
                    "unit": "U/mL"
                }
            },
            {
                "name": "Food Allergy",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Specific IgE < 0.35 kU/L (Class 0 - Negative)",
                    "unit": "kU/L"
                }
            },
            {
                "name": "Anti Smith (SM) & RNP",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 20 U/mL)",
                    "unit": "U/mL"
                }
            },
            {
                "name": "Anti Parietal Antibody",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 1:20)",
                    "unit": "Titer / U/mL"
                }
            },
            {
                "name": "U1RNP-Anti UIRNP antibody",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 20 U/mL)",
                    "unit": "U/mL"
                }
            },
            {
                "name": "ASMA",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 1:20)",
                    "unit": "Titer"
                }
            },
            {
                "name": "LKM-Anti-Liver-Kidney Microsomal Antibody",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 1:20)",
                    "unit": "Titer"
                }
            },
            {
                "name": "Cryoglobulin",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (No Cryoprecipitate)",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "IMMUNOFIXATION Urine",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Monoclonal Protein Band Detected",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "IMMUNOFIXATION SERUM",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Monoclonal Protein Band Detected",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Ribosome Abs",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 20 U/mL)",
                    "unit": "U/mL"
                }
            },
            {
                "name": "Anti Centromere Ab .",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 20 U/mL)",
                    "unit": "U/mL"
                }
            },
            {
                "name": "Aquaporin 4 Abs.(Nmo)(CSF)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative",
                    "unit": "Qualitative / Titer"
                }
            },
            {
                "name": "Aquaporin-4 Autoantibody",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 3.0 U/mL)",
                    "unit": "U/mL"
                }
            },
            {
                "name": "Anti Islet Cell Antibody",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 1:4)",
                    "unit": "Titer / JDF"
                }
            },
            {
                "name": "Immunophenotyping :Anti-Lambda",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal Kappa/Lambda Light Chain Ratio",
                    "unit": "Flow Cytometry"
                }
            },
            {
                "name": "Saccharomyces Cerevisiae Abs.(ASCA)(IgAIgG)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 20 U/mL)",
                    "unit": "U/mL"
                }
            },
            {
                "name": "Anti Nuclear Antibody (ANA)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 1:40 / < 1.0 Index)",
                    "unit": "Titer / Index"
                }
            },
            {
                "name": "Herpes IgM",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative / Index"
                }
            },
            {
                "name": "Anti-Cardiolipin IgG",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative: < 15 GPL U/mL",
                    "unit": "GPL U/mL"
                }
            },
            {
                "name": "Anti-Cardiolipin IgM",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative: < 12.5 MPL U/mL",
                    "unit": "MPL U/mL"
                }
            },
            {
                "name": "Anti-Gliadin Ab IgA",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 20 U/mL)",
                    "unit": "U/mL"
                }
            },
            {
                "name": "Anti Beta- 2-Glycoprotein Ab",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 20 U/mL)",
                    "unit": "U/mL"
                }
            },
            {
                "name": "Anti -Beta 2-Glycoprotein 1 (IgA)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 20 SAU)",
                    "unit": "SAU"
                }
            },
            {
                "name": "Anti -Beta 2-Glycoprotein 1 (IgM)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 20 SMU)",
                    "unit": "SMU"
                }
            },
            {
                "name": "Anti -Beta 2-Glycoprotein 1 (IgG)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 20 SGU)",
                    "unit": "SGU"
                }
            },
            {
                "name": "Myeloperoxidase Abs.(MPO)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 20 U/mL)",
                    "unit": "U/mL"
                }
            },
            {
                "name": "Beta 2 Glycoprotein 1 Abs (IgG/IgM)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 20 U/mL)",
                    "unit": "U/mL"
                }
            },
            {
                "name": "Tissue Transglutaminase (tTG) Ab IgA",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 10 - 20 U/mL)",
                    "unit": "U/mL"
                }
            },
            {
                "name": "Antihuman Tissue Transglutaminase (Hu Ttg) Screen IgG",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 10 - 20 U/mL)",
                    "unit": "U/mL"
                }
            },
            {
                "name": "Anti Neutrophil Cytoplasmic Antibody (ANCA)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 1:20)",
                    "unit": "Titer"
                }
            },
            {
                "name": "IgG Index CSF",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "0.3 - 0.7",
                    "unit": "Ratio"
                }
            },
            {
                "name": "Complement component 4 (C4)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "10 - 40 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "Anti Microsomal Antibody (TPO)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "< 34 IU/mL (Negative)",
                    "unit": "IU/mL"
                }
            },
            {
                "name": "Complement C3",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "90 - 180 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "IgE Total\"\"",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "Adult: < 100 IU/mL",
                    "unit": "IU/mL"
                }
            },
            {
                "name": "HSV1 IgG (Herpes simplex virus)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative / Index"
                }
            },
            {
                "name": "HSV2 IgG (Herpes simplex virus)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative / Index"
                }
            },
            {
                "name": "Anti-endomysial IgA",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 1:10)",
                    "unit": "Titer"
                }
            },
            {
                "name": "Adenovirus serology IgM",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative / Index"
                }
            },
            {
                "name": "EBNA IgG",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative / U/mL"
                }
            },
            {
                "name": "Herpes IgG",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative / Index"
                }
            },
            {
                "name": "VARICELLA ZOSTER VIRUS (VZV) IGG & IGM",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative / Index"
                }
            },
            {
                "name": "Torch IgG",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative / IU/mL"
                }
            },
            {
                "name": "Torch IgM",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Non-Reactive",
                    "unit": "Qualitative / Index"
                }
            },
            {
                "name": "Amoeba Ab",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 1:32)",
                    "unit": "Titer"
                }
            },
            {
                "name": "HYDATID ANTIBODY",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 1:32)",
                    "unit": "Titer"
                }
            },
            {
                "name": "Anti Smith Ab",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 20 U/mL)",
                    "unit": "U/mL"
                }
            },
            {
                "name": "Anti-Phospholipid Antibodies",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 15 U/mL)",
                    "unit": "U/mL"
                }
            },
            {
                "name": "Fibrin Degradation Products In Plasma (FDPS)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "< 5.0 µg/mL",
                    "unit": "µg/mL"
                }
            },
            {
                "name": "IMMUNOPHENOTYPING: HLA-DR",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Flow Cytometry Percentage / MFI",
                    "unit": "%"
                }
            },
            {
                "name": "IgG Type 4",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "8 - 140 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "Anti Nuclear Abs Immunology",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 1:40)",
                    "unit": "Titer"
                }
            },
            {
                "name": "Anti - RNP",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 20 U/mL)",
                    "unit": "U/mL"
                }
            },
            {
                "name": "METANEPHRINE FREE (PLASMA)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "< 0.50 nmol/L (< 90 pg/mL)",
                    "unit": "nmol/L"
                }
            },
            {
                "name": "PLASMA RENIN ACTIVITY -PRA",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Supine: 0.2 - 1.6 | Upright: 0.5 - 4.0 ng/mL/hr",
                    "unit": "ng/mL/hr"
                }
            }
        ],
        "panel": [
            {
                "name": "Extractable Nuclear Antigen Antibodies (ENA) Panel",
                "type": "panel",
                "requests_count": None,
                "reference_range": {
                    "summary": "Negative (< 20 U/mL for all ENA antigens)",
                    "unit": "Autoimmune Panel"
                },
                "panel_breakdown": {
                    "declared_count": 6,
                    "subtests": [
                        {
                            "name": "Anti-SSA (Ro)",
                            "range": "Negative (< 20)",
                            "unit": "U/mL"
                        },
                        {
                            "name": "Anti-SSB (La)",
                            "range": "Negative (< 20)",
                            "unit": "U/mL"
                        },
                        {
                            "name": "Anti-Sm (Smith)",
                            "range": "Negative (< 20)",
                            "unit": "U/mL"
                        },
                        {
                            "name": "Anti-RNP",
                            "range": "Negative (< 20)",
                            "unit": "U/mL"
                        },
                        {
                            "name": "Anti-Scl-70",
                            "range": "Negative (< 20)",
                            "unit": "U/mL"
                        },
                        {
                            "name": "Anti-Jo-1",
                            "range": "Negative (< 20)",
                            "unit": "U/mL"
                        }
                    ]
                }
            }
        ]
    },
    "Microbiology": {
        "single": [
            {
                "name": "H.Pylori Ab IgG Quantitative",
                "type": "single",
                "requests_count": 2,
                "reference_range": {
                    "general": "Negative: < 20 U/mL",
                    "unit": "U/mL"
                }
            },
            {
                "name": "Pleural Fluid Examination",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Transudate: Protein < 3.0 g/dL, WBC < 1000/µL",
                    "unit": "Physical/Chem/Micro"
                }
            },
            {
                "name": "Urine Specific Gravity",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "1.005 - 1.030",
                    "unit": "SG"
                }
            },
            {
                "name": "Occult Blood In Stool",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "CSF Albumin",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "10 - 30 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "CSF Sugar",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "40 - 70 mg/dL (60% of Blood Glucose)",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "CSF Protein",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "15 - 45 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "Oligoclonal Band In CSF",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (No CSF-Specific Bands)",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Calprotectin In Stool",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal: < 50 µg/g",
                    "unit": "µg/g"
                }
            },
            {
                "name": "CSF Microscopic Examination",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "WBC: 0 - 5 cells/µL | RBC: 0 cells/µL",
                    "unit": "cells/µL"
                }
            },
            {
                "name": "Stool Examination For Parasites (3 Samples)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Ova, Cysts, or Trophozoites Seen",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "CSF Examination ( Chemical )",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Protein: 15 - 45 mg/dL | Glucose: 40 - 70 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "CSF Examination ( Microscopic & Phys )",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Clear, Colorless, WBC: 0 - 5/µL",
                    "unit": "Physical/Micro"
                }
            }
        ],
        "panel": [
            {
                "name": "Complete Urine Analysis",
                "type": "panel",
                "requests_count": 54,
                "reference_range": {
                    "summary": "تحليل البول الكامل — تقسيمة 21 عنصر",
                    "unit": "Urinalysis Panel"
                },
                "panel_breakdown": {
                    "declared_count": 21,
                    "subtests": [
                        {
                            "name": "Color",
                            "range": "Pale Yellow to Amber",
                            "unit": "Physical"
                        },
                        {
                            "name": "Aspect / Clarity",
                            "range": "Clear",
                            "unit": "Physical"
                        },
                        {
                            "name": "Specific Gravity",
                            "range": "1.005 - 1.030",
                            "unit": "SG"
                        },
                        {
                            "name": "pH (Reaction)",
                            "range": "4.5 - 8.0",
                            "unit": "pH"
                        },
                        {
                            "name": "Protein / Albumin",
                            "range": "Negative / Nil",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Glucose / Sugar",
                            "range": "Negative / Nil",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Ketones / Acetone",
                            "range": "Negative / Nil",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Bilirubin",
                            "range": "Negative / Nil",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Urobilinogen",
                            "range": "Normal (0.2 - 1.0 mg/dL)",
                            "unit": "mg/dL"
                        },
                        {
                            "name": "Nitrite",
                            "range": "Negative",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Leukocyte Esterase",
                            "range": "Negative",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Blood / Hemoglobin",
                            "range": "Negative",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Pus Cells (WBCs)",
                            "range": "0 - 5",
                            "unit": "/HPF"
                        },
                        {
                            "name": "Red Blood Cells (RBCs)",
                            "range": "0 - 2",
                            "unit": "/HPF"
                        },
                        {
                            "name": "Epithelial Cells",
                            "range": "Few / Occasional",
                            "unit": "/HPF"
                        },
                        {
                            "name": "Casts",
                            "range": "Nil (Occasional Hyaline)",
                            "unit": "/LPF"
                        },
                        {
                            "name": "Crystals",
                            "range": "Nil",
                            "unit": "/HPF"
                        },
                        {
                            "name": "Amorphous Urates / Phosphates",
                            "range": "Nil / Few",
                            "unit": "/HPF"
                        },
                        {
                            "name": "Mucus Threads",
                            "range": "Nil / Few",
                            "unit": "/LPF"
                        },
                        {
                            "name": "Bacteria / Yeast",
                            "range": "Nil",
                            "unit": "/HPF"
                        },
                        {
                            "name": "Parasites (e.g., Trichomonas / Schistosoma)",
                            "range": "Nil / Not Seen",
                            "unit": "/HPF"
                        }
                    ]
                }
            },
            {
                "name": "Complete Stool Analysis",
                "type": "panel",
                "requests_count": 1,
                "reference_range": {
                    "summary": "تحليل البراز الكامل — تقسيمة 11 عنصر",
                    "unit": "Stool Analysis Panel"
                },
                "panel_breakdown": {
                    "declared_count": 11,
                    "subtests": [
                        {
                            "name": "Color",
                            "range": "Brown",
                            "unit": "Physical"
                        },
                        {
                            "name": "Consistency",
                            "range": "Formed / Soft",
                            "unit": "Physical"
                        },
                        {
                            "name": "Mucus",
                            "range": "Absent / Nil",
                            "unit": "Physical"
                        },
                        {
                            "name": "Gross Blood",
                            "range": "Absent / Nil",
                            "unit": "Physical"
                        },
                        {
                            "name": "pH / Reaction",
                            "range": "6.5 - 7.5",
                            "unit": "pH"
                        },
                        {
                            "name": "Pus Cells (WBCs)",
                            "range": "0 - 3",
                            "unit": "/HPF"
                        },
                        {
                            "name": "Red Blood Cells (RBCs)",
                            "range": "Nil (0 - 1)",
                            "unit": "/HPF"
                        },
                        {
                            "name": "Undigested Food / Starch / Fat",
                            "range": "Nil / Few",
                            "unit": "/HPF"
                        },
                        {
                            "name": "Protozoa (Cysts / Trophozoites)",
                            "range": "Not Seen",
                            "unit": "/HPF"
                        },
                        {
                            "name": "Helminth Ova / Larvae",
                            "range": "Not Seen",
                            "unit": "/HPF"
                        },
                        {
                            "name": "Yeast / Fungal Elements",
                            "range": "Nil / Few",
                            "unit": "/HPF"
                        }
                    ]
                }
            }
        ]
    },
    "Mol.Biology": {
        "single": [
            {
                "name": "HCV/PCR Quantitaive",
                "type": "single",
                "requests_count": 1,
                "reference_range": {
                    "general": "Undetectable (< LLOQ)",
                    "unit": "IU/mL"
                }
            },
            {
                "name": "HCV - RNA by PCR Qualitative",
                "type": "single",
                "requests_count": 1,
                "reference_range": {
                    "general": "Not Detected / Negative",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Fragile X syndrome by PCR",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal CGG Repeats (< 45 Repeats)",
                    "unit": "Repeats"
                }
            },
            {
                "name": "The KRAS oncogene",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Wild-Type (No Mutation Detected)",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Methyletetrahydeofolate Reductas(MTHFR)Mutation",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal / Wild-Type (C677C / A1298A)",
                    "unit": "Genotype"
                }
            },
            {
                "name": "PCR Leukemia",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative for Fusion Transcripts",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "B- Thalassemia Dna(40 Mutations)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Beta-Globin Gene Mutation Detected",
                    "unit": "Genotype"
                }
            },
            {
                "name": "JAK 2 (Janus Kinase 2 Gene) By Real Time PCR",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (Wild-Type V617F)",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Alpha Thalassemia Gene Screening",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal Alpha-Globin Genotype (aa/aa)",
                    "unit": "Genotype"
                }
            },
            {
                "name": "FMF (Mefv Gene Mutation) By PCR",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No MEFV Gene Mutation Detected",
                    "unit": "Genotype"
                }
            },
            {
                "name": "Cystic Fibrosis (Cftr Gene Study 36 Mutation)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No CFTR Mutation Detected",
                    "unit": "Genotype"
                }
            },
            {
                "name": "Factor V Leiden Mutation By PCR",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal / Wild-Type (G1691G)",
                    "unit": "Genotype"
                }
            },
            {
                "name": "Philadelphia Chromosome by PCR",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative for BCR-ABL1 t(9;22)",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Anti DNA",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 20 - 30 IU/mL)",
                    "unit": "IU/mL"
                }
            },
            {
                "name": "DNA Double Strand Ab ( Anti DS DNA)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 20 - 30 IU/mL)",
                    "unit": "IU/mL"
                }
            },
            {
                "name": "Anti DNA & Titre",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 1:10)",
                    "unit": "Titer"
                }
            },
            {
                "name": "BCR/Abl Gene Rearrangement By FISH",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative for t(9;22) Rearrangement",
                    "unit": "Qualitative / %"
                }
            },
            {
                "name": "Karyotyping breakage using DEB",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal Chromosomal Breakage Rate (Negative for Fanconi)",
                    "unit": "Breaks/Cell"
                }
            },
            {
                "name": "FISH (Lsi 11Q23)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative for KMT2A (MLL) Rearrangement",
                    "unit": "Qualitative / %"
                }
            },
            {
                "name": "FISH for C-MYC (Bone Marrow)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative for MYC Rearrangement",
                    "unit": "Qualitative / %"
                }
            },
            {
                "name": "FISH For T(12;21)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative for ETV6-RUNX1 Fusion",
                    "unit": "Qualitative / %"
                }
            },
            {
                "name": "Fragile X DNA (Cytogenetics)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal FMR1 Allele",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Her-2-neu by FISH",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Non-Amplified (HER2/CEP17 Ratio < 2.0)",
                    "unit": "Ratio"
                }
            },
            {
                "name": "FISH (LSI 13q14/RB-1)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal Disomy 13q14",
                    "unit": "Qualitative / %"
                }
            },
            {
                "name": "FISH 17 P 53 Deletion",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative for TP53 (17p13.1) Deletion",
                    "unit": "Qualitative / %"
                }
            },
            {
                "name": "Chromosomal Study (Karyotyping)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal Male (46,XY) or Female (46,XX) Karyotype",
                    "unit": "ISCN"
                }
            },
            {
                "name": "Blood Chromosomes",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal Karyotype (46,XY or 46,XX)",
                    "unit": "ISCN"
                }
            },
            {
                "name": "Amniotic Fluid Chromosomes",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal Fetal Karyotype (46,XY or 46,XX)",
                    "unit": "ISCN"
                }
            },
            {
                "name": "BCR/ABL gene rearrangement by PCR",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative / Undetectable",
                    "unit": "Qualitative / %IS"
                }
            },
            {
                "name": "BCR-ABL gene Mutation by PCR",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Kinase Domain Mutation Detected",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "LCA gene targeted mutation analysis",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "No Pathogenic Variant Detected",
                    "unit": "Genotype"
                }
            },
            {
                "name": "Methylation PCR",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal Methylation Pattern",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "NRAS Mutation Detection by Pyrosequencing",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Wild-Type (No Mutation Detected)",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "T.B - DNA by PCR",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Not Detected / Negative",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "T.B. DNA by PCR (Ascitic Fluid)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Not Detected / Negative",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "T.B. DNA by PCR (Biological fluid)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Not Detected / Negative",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "T.B. DNA by PCR (Blood)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Not Detected / Negative",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "T.B. DNA by PCR (Sputum)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Not Detected / Negative",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "T.B. DNA by PCR (Urine)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Not Detected / Negative",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "HBV - DNA by PCR Qualitative",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Not Detected / Negative",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Chromosomal Study - Blood",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal Karyotype (46,XY or 46,XX)",
                    "unit": "ISCN"
                }
            },
            {
                "name": "A Locus PCR",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "HLA-A Allele Typing Report",
                    "unit": "HLA Typing"
                }
            },
            {
                "name": "B Locus PCR",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "HLA-B Allele Typing Report",
                    "unit": "HLA Typing"
                }
            },
            {
                "name": "PROTHROMBIN (PTH) GENE MUTATION BY PCR",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal / Wild-Type (G20210G)",
                    "unit": "Genotype"
                }
            },
            {
                "name": "CMV BY PCR (QUANTITATIVE) BLOOD",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Undetectable (< LLOQ)",
                    "unit": "IU/mL"
                }
            },
            {
                "name": "CMV(QUALITATIVE) BY PCR (URINE)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Not Detected / Negative",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "CMV(QUALITATIVE) BY PCR (BLOOD)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Not Detected / Negative",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "HIV by PCR (Quantitative) (Human Immunodeficiency Virus)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Undetectable (< 20 Copies/mL)",
                    "unit": "Copies/mL"
                }
            },
            {
                "name": "PARVOVIRUS B19 BY PCR",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Not Detected / Negative",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "HLA (Human Leucocyte Antigen) Class II-Drb Typing By Pcr",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "HLA-DRB1 Allele Typing Report",
                    "unit": "HLA Typing"
                }
            }
        ],
        "panel": [
            {
                "name": "HBV/PCR Quantitative",
                "type": "panel",
                "requests_count": 4,
                "reference_range": {
                    "summary": "Undetectable HBV DNA (< LLOQ)",
                    "unit": "Viral Load Panel"
                },
                "panel_breakdown": {
                    "declared_count": 5,
                    "subtests": [
                        {
                            "name": "Qualitative Detection",
                            "range": "Not Detected / Target Negative",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Quantitative Viral Load (IU/mL)",
                            "range": "Undetectable (< LLOQ)",
                            "unit": "IU/mL"
                        },
                        {
                            "name": "Viral Load (Copies/mL)",
                            "range": "Undetectable",
                            "unit": "Copies/mL"
                        },
                        {
                            "name": "Log10 Value",
                            "range": "Undetectable",
                            "unit": "Log10 IU/mL"
                        },
                        {
                            "name": "Assay Linearity / LLOQ",
                            "range": "Kit Dependent (e.g. 10 - 15 IU/mL)",
                            "unit": "IU/mL"
                        }
                    ]
                }
            },
            {
                "name": "HCV- RNA Real time PCR",
                "type": "panel",
                "requests_count": 1,
                "reference_range": {
                    "summary": "Undetectable HCV RNA (< LLOQ)",
                    "unit": "Viral Load Panel"
                },
                "panel_breakdown": {
                    "declared_count": 5,
                    "subtests": [
                        {
                            "name": "Qualitative Detection",
                            "range": "Not Detected / Target Negative",
                            "unit": "Qualitative"
                        },
                        {
                            "name": "Quantitative Viral Load (IU/mL)",
                            "range": "Undetectable (< LLOQ)",
                            "unit": "IU/mL"
                        },
                        {
                            "name": "Viral Load (Copies/mL)",
                            "range": "Undetectable",
                            "unit": "Copies/mL"
                        },
                        {
                            "name": "Log10 Value",
                            "range": "Undetectable",
                            "unit": "Log10 IU/mL"
                        },
                        {
                            "name": "Assay Linearity / LLOQ",
                            "range": "Kit Dependent (e.g. 10 - 15 IU/mL)",
                            "unit": "IU/mL"
                        }
                    ]
                }
            }
        ]
    },
    "Other": {
        "single": [
            {
                "name": "Vit D 1.25 Hydroxy Cholecalciferol",
                "type": "single",
                "requests_count": 2,
                "reference_range": {
                    "adult": "19.9 - 79.3 pg/mL",
                    "unit": "pg/mL"
                }
            },
            {
                "name": "A/G Ratio",
                "type": "single",
                "requests_count": 2,
                "reference_range": {
                    "adult": "1.1 - 2.2",
                    "unit": "Ratio"
                }
            },
            {
                "name": "Chloride (CL-)",
                "type": "single",
                "requests_count": 1,
                "reference_range": {
                    "adult": "98 - 107 mmol/L",
                    "unit": "mmol/L"
                }
            },
            {
                "name": "KRAS in BLOOD (ex-2) screening.Blood",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Wild-Type (No Exon-2 Mutation)",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Duchenne/Becker Muscular Dystrophy (DMD) Mlpa Total Blood",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal DMD Gene Copy Number",
                    "unit": "MLPA"
                }
            },
            {
                "name": "DR Class II",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "HLA-DR Allele Typing Report",
                    "unit": "HLA Typing"
                }
            },
            {
                "name": "Anti SS-b (LA)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 20 U/mL)",
                    "unit": "U/mL"
                }
            },
            {
                "name": "Anti SSA (Ro)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 20 U/mL)",
                    "unit": "U/mL"
                }
            },
            {
                "name": "AMA (M2)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 20 U/mL)",
                    "unit": "U/mL"
                }
            },
            {
                "name": "Estrogen ( Er Receptors )",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 1% Nuclear Staining) / Positive (>= 1%)",
                    "unit": "Qualitative / %"
                }
            },
            {
                "name": "CD11C",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Flow Cytometry Immunophenotyping",
                    "unit": "%"
                }
            },
            {
                "name": "Immunophenotyping :CD FMC-7",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Flow Cytometry Immunophenotyping",
                    "unit": "%"
                }
            },
            {
                "name": "Immunophenotyping :Anti-Kappa",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal Kappa/Lambda Light Chain Ratio",
                    "unit": "Flow Cytometry"
                }
            },
            {
                "name": "Immunophenotyping :CD79A",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Flow Cytometry Immunophenotyping",
                    "unit": "%"
                }
            },
            {
                "name": "Immunophenotyping :CD79B",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Flow Cytometry Immunophenotyping",
                    "unit": "%"
                }
            },
            {
                "name": "Pretonial Fluid Microscopic Examination",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "WBC < 300/µL (PMNs < 250/µL)",
                    "unit": "cells/µL"
                }
            },
            {
                "name": "HOMA-IR-INDEX in serum",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal Insulin Sensitivity: < 2.0 - 2.5",
                    "unit": "Index"
                }
            },
            {
                "name": "Glomerular filtration rate (GFR)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal: >= 90 mL/min/1.73m²",
                    "unit": "mL/min/1.73m²"
                }
            },
            {
                "name": "Tuberculin",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Induration < 5 mm (Negative in Low-Risk)",
                    "unit": "mm"
                }
            },
            {
                "name": "Anion Gap ( Na K CL HCO3)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "8 - 16 mmol/L",
                    "unit": "mmol/L"
                }
            },
            {
                "name": "B-Lymphoblastic Leukemia (B-ALL) Minimum Residual Disease(MRD)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 0.01%)",
                    "unit": "%"
                }
            },
            {
                "name": "Cell count for body fluid",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Fluid-Specific Normal Reference",
                    "unit": "cells/µL"
                }
            },
            {
                "name": "Cytokeratin Pan (Ae1/Ae3 & Pck 26)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity",
                    "unit": "IHC"
                }
            },
            {
                "name": "Anti MOG",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 1:10)",
                    "unit": "Titer"
                }
            },
            {
                "name": "Neutrophil A.L.P (Stain)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Score: 20 - 100",
                    "unit": "Score"
                }
            },
            {
                "name": "PAX5",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity",
                    "unit": "IHC"
                }
            },
            {
                "name": "M2 - PK Quick ( Schebo Test)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 4.0 U/mL)",
                    "unit": "U/mL"
                }
            },
            {
                "name": "D- Dimer Test for FDPs",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "< 0.50 µg/mL FEU (< 5 µg/mL FDPs)",
                    "unit": "µg/mL"
                }
            },
            {
                "name": "FACTOR XIII",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "70 - 140 %",
                    "unit": "%"
                }
            },
            {
                "name": "Factor II",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "50 - 150 %",
                    "unit": "%"
                }
            },
            {
                "name": "Cytokeratin 19 (A53-BA226)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity",
                    "unit": "IHC"
                }
            },
            {
                "name": "Pyruvate Kinase",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "5.5 - 12.5 U/g Hb",
                    "unit": "U/g Hb"
                }
            },
            {
                "name": "Relapsing Fever",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (No Borrelia Spirochetes Seen)",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Multiple Myeloma Minimum Residual Disease(MRD) by Flow Cytometry",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative (< 0.001% - 0.01%)",
                    "unit": "%"
                }
            },
            {
                "name": "ARYLSULFATASE A",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal Enzyme Activity",
                    "unit": "nmol/hr/mg"
                }
            },
            {
                "name": "ARYLSULFATASE B",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal Enzyme Activity",
                    "unit": "nmol/hr/mg"
                }
            },
            {
                "name": "Everolimus (Certican)(FPIA)",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Therapeutic Trough: 3.0 - 8.0 ng/mL",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Myco-Phenolic acid",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Therapeutic Trough: 1.0 - 3.5 µg/mL",
                    "unit": "µg/mL"
                }
            },
            {
                "name": "Vanillylmandelic Acid (VMA) in urine",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "< 6.8 - 7.0 mg/24h",
                    "unit": "mg/24h"
                }
            },
            {
                "name": "Lupus Erythematosus (L.E) Cells",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Negative",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Sirolimus",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Therapeutic Trough: 4.0 - 12.0 ng/mL (or 12 - 20 ng/mL)",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Frozen Section",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Intraoperative Histopathological Diagnosis",
                    "unit": "Qualitative"
                }
            },
            {
                "name": "Prostatic Fluid Microscopic Examination",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "WBC < 10 /HPF, Lecithin Bodies Present",
                    "unit": "/HPF"
                }
            },
            {
                "name": "Mammaglobin Ag",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Positive / Negative Immunoreactivity",
                    "unit": "IHC"
                }
            },
            {
                "name": "Methotrexate",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Toxic Threshold (48h): < 0.1 - 0.5 µmol/L",
                    "unit": "µmol/L"
                }
            },
            {
                "name": "Biotinidase activity",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Normal: > 30% Mean Normal Serum Activity",
                    "unit": "nmol/min/mL"
                }
            },
            {
                "name": "NORADRENALINE (NOREPINEPHRINE) BLOOD",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Supine: 70 - 750 pg/mL | Standing: 200 - 1700 pg/mL",
                    "unit": "pg/mL"
                }
            },
            {
                "name": "Haptoglobin",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "adult": "30 - 200 mg/dL",
                    "unit": "mg/dL"
                }
            },
            {
                "name": "Androstenedione in Serum",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "male": "0.6 - 3.1 ng/mL",
                    "female": "0.3 - 3.3 ng/mL",
                    "unit": "ng/mL"
                }
            },
            {
                "name": "Catecholamines",
                "type": "single",
                "requests_count": None,
                "reference_range": {
                    "general": "Within Posture-Specific Plasma/Urine Reference Range",
                    "unit": "pg/mL or µg/24h"
                }
            }
        ],
        "panel": []
    }
}

def get_units() -> list[str]:
    """إرجاع أسماء الوحدات المخبرية المتاحة."""
    return list(LAB_CATALOG.keys())


def get_unit_tests(unit_name: str, category: str | None = None) -> list[dict[str, Any]]:
    """
    إرجاع تحاليل وحدة معينة.
    category يمكن أن تكون: 'single' أو 'panel' أو None لإرجاع النوعين معاً.
    """
    unit_data = LAB_CATALOG.get(unit_name)
    if not unit_data:
        return []

    if category in ("single", "panel"):
        return list(unit_data.get(category, []))

    return list(unit_data.get("single", [])) + list(unit_data.get("panel", []))


def get_test_reference_range(
    unit_name: str, test_name: str, gender: str | None = None
) -> str:
    """
    إرجاع نص المدى المرجعي المناسب لتحليل معين بالاسم، مع مراعاة الجنس إن وُجد.
    """
    target = test_name.strip().lower()
    for item in get_unit_tests(unit_name):
        if item["name"].strip().lower() == target:
            ref = item.get("reference_range", {})
            if isinstance(ref, dict):
                if gender and gender.lower() in ("male", "m", "ذكر") and "male" in ref:
                    return ref["male"]
                if gender and gender.lower() in ("female", "f", "أنثى") and "female" in ref:
                    return ref["female"]
                for key in ("adult", "general", "summary"):
                    if key in ref:
                        return ref[key]
            return str(ref)
    return ""


def get_panel_subtests(unit_name: str, panel_name: str) -> list[dict[str, str]]:
    """إرجاع قائمة التحاليل الفرعية (مع المدى المرجعي) الخاصة بتحليل مجمع معين."""
    target = panel_name.strip().lower()
    for panel_item in get_unit_tests(unit_name, category="panel"):
        if panel_item["name"].strip().lower() == target:
            breakdown = panel_item.get("panel_breakdown", {})
            return list(breakdown.get("subtests", []))
    return []


def search_tests(query: str, unit_name: str | None = None) -> list[dict[str, Any]]:
    """البحث عن تحليل بالاسم داخل وحدة محددة أو في كل الوحدات."""
    q = query.strip().lower()
    units = [unit_name] if unit_name else get_units()
    results: list[dict[str, Any]] = []

    for u in units:
        for item in get_unit_tests(u):
            if q in item["name"].lower():
                enriched = dict(item)
                enriched["unit"] = u
                results.append(enriched)

    return results
