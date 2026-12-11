# -*- coding: utf-8 -*-
"""أسماء التحاليل ومرادفاتها (بدون أي مكتبة OCR).

هذا الملف خفيف عمدًا: الواجهة تحتاجه لسرعة البحث في الذاكرة عند تبديل القوالب،
بينما تحميل EasyOCR/PyTorch يبقى مؤجلًا حتى أول عملية استخراج فعلية.
"""

import re

from lab_values import canon


# ============================================================
# المرادفات
# ============================================================
SYNONYMS = {
    # --- صورة الدم ---
    "HGB": ["HGB", "HB", "Hgb", "Hemoglobin", "Haemoglobin"],
    "HB": ["HB", "HGB", "Hgb", "Hemoglobin", "Haemoglobin"],
    "WBC": ["WBC", "TLC", "WBCs", "Leukocytes", "White Blood Cells"],
    "TLC": ["TLC", "WBC", "WBCs", "Leukocytes", "White Blood Cells"],
    "RBC": ["RBC", "RBCs", "Erythrocytes", "Red Blood Cells"],
    "RBCS": ["RBCs", "RBC", "Erythrocytes", "Red Blood Cells"],
    "PLT": ["PLT", "Platelets", "Platelet", "Platelet Count"],
    "HCT": ["HCT", "Hct(c)", "PCV", "Hematocrit", "Haematocrit"],
    "RDW-CV": ["RDW-CV", "RDW", "RDWCV"],
    "RDW-SD": ["RDW-SD", "RDWSD"],
    "NEUTROPHILS%": ["NEUT%", "NEU%", "NE%", "GRAN%", "GRA%", "Neutrophils%", "Neutrophil%"],
    "LYMPHOCYTES%": ["LYMPH%", "LYM%", "LY%", "Lymphocytes%", "Lymphocyte%"],
    "EOSINOPHILS%": ["EO%", "EOS%", "Eosinophils%", "Eosinophil%"],
    "BASOPHILS%": ["BASO%", "BAS%", "BA%", "Basophils%", "Basophil%"],
    "MONOCYTE%": ["MONO%", "MON%", "MO%", "Monocyte%", "Monocytes%"],
    "NEUTROPHILS#": ["NEUT#", "NEU#", "NE#", "GRAN#", "GRA#", "Neutrophils#", "Neutrophil#"],
    "LYMPHOCYTES#": ["LYMPH#", "LYM#", "LY#", "Lymphocytes#", "Lymphocyte#"],
    "EOSINOPHILS#": ["EO#", "EOS#", "Eosinophils#", "Eosinophil#"],
    "BASOPHILS#": ["BASO#", "BAS#", "BA#", "Basophils#", "Basophil#"],
    "MONOCYTE#": ["MONO#", "MON#", "MO#", "Monocyte#", "Monocytes#"],
    # --- كيمياء الدم ---
    "ALT": ["ALT", "SGPT", "GPT", "ALAT"],
    "AST": ["AST", "SGOT", "GOT", "ASAT"],
    "ALBUMIN": ["Albumin", "ALB"],
    "CREATININE": ["Creatinine", "CREA", "CREAT", "Creat", "Cr"],
    "SODIUM": ["Sodium", "Na+", "Na", "Nat", "Nal"],
    "POTASSIUM": ["Potassium", "K+", "K", "Kt", "Kl"],
    "URICACID": ["Uric Acid", "UA", "URIC"],
    "CALCIUM": ["Calcium", "CA"],
    "BILIRUBINTOTAL": ["Bilirubin Total", "Total Bilirubin", "T.Bil", "TBIL", "T-Bil", "Bilirubin T"],
    "BILIRUBINDIRECT": ["Bilirubin Direct", "Direct Bilirubin", "D.Bil", "DBIL", "D-Bil", "Bilirubin D"],
    # --- السيولة ---
    "PROTHROMBINTIME": ["Prothrombin Time", "PT", "P.T"],
    "PROTHROMBINCONCENTRATION": ["Prothrombin Concentration", "PT Conc", "PT Concentration"],
    "PTT": ["PTT", "APTT", "aPTT"],
    # --- غازات الدم ---
    "PH": ["pH", "PH"],
    "PCO2": ["pCO2", "PCO2", "PaCO2", "pCO2(a)"],
    "PO2": ["pO2", "PO2", "PaO2", "pO2(a)"],
    "HCO3": ["HCO3", "HCO3-", "cHCO3-[p]", "cHCO3[p]", "cHCO3", "cHCO3-(P)c", "cHCO3-(P,st)c", "HCO3std"],
    "SO2": ["sO2", "SO2", "SpO2", "sO2(c)", "SaO2", "O2Sat"],
    "NA": ["Na", "Na+", "Nat", "cNa+"],
    "K": ["K", "K+", "Kt", "cK+"],
    "ICA": ["iCa", "iCa++", "iCat+", "cCa2+", "cCa++", "iCa2+", "Ca2+"],
    "GLU": ["Glu", "Glucose", "cGlu", "Gluc"],
    "LAC": ["Lac", "Lactate", "cLac", "Lact"],
    "HEMOGLOBIN": ["Hb", "HGB", "Hgb", "Hemoglobin", "ctHb", "tHb"],
    "CA (IONIZED)": ["iCa++", "iCa", "iCat+", "Ca (Ionized)", "cCa2+", "cCa++", "iCa2+", "Ca2+"],
    "CHCO3- ABG": ["cHCO3-[p]", "cHCO3-", "HCO3", "cHCO3-(P)c", "cHCO3-(P,st)c", "HCO3std"],
    "CTCO2": ["cTCO2[p]", "cTCO2", "TCO2", "ctCO2(P)c", "ctCO2(B)"],
    "BASE DEFICIT": ["BE", "BE-B", "BE(B)", "cBase(B)c", "cBase(B)", "Base Excess"],
    "BE (ECF)": ["BE (ecf)", "BE-ecf", "BE(ecf)", "cBase(Ecf)c", "cBase(Ecf)"],
}

_SKIP_GROUPS = {"edta", "serum", "plasma", "heparin", "total", "abg", "ecf", "ionized"}


def build_candidate_names(test_name: str) -> list[str]:
    """أسماء البحث عن التحليل في الصورة: الاسم الكامل، ما قبل القوس، ومحتوى الأقواس (Hb)، ثم مرادفاتها."""
    clean = test_name.strip()
    if not clean:
        return []
    bases = [clean]
    pre = re.sub(r"\s*\(.*$", "", clean).strip()
    if len(pre) >= 3 and pre != clean:
        bases.append(pre)
    for grp in re.findall(r"\(([^()]+)\)", clean):
        g = grp.strip()
        # نتجاهل المجموعات القصيرة جدًا مثل (Ca++) لأنها تُطابق أسماء تحاليل أخرى بالخطأ
        if g and len(canon(g)) > 2 and canon(g) not in _SKIP_GROUPS:
            bases.append(g)

    syn = {canon(k): v for k, v in SYNONYMS.items()}
    cands, seen = [], set()
    for base in bases:
        for x in [base] + syn.get(canon(base), []):
            k = canon(x)
            if k and k not in seen:
                seen.add(k)
                cands.append(x)
    return cands
