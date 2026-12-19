import math
import streamlit as st

st.set_page_config(page_title="ECMO Metabolic Calculator", layout="wide")
st.title("Metabolic Energy Expenditure Calculator")
st.subheader("Specialized Indirect Calorimetry in ECMO Tool")

# --- Session state for auto-reset ---
if "reset_id" not in st.session_state:
    st.session_state.reset_id = 0


def reset_fields():
    st.session_state.reset_id += 1


# --- Supporting code for MEEP protocol calculations ---
def physiome_0149_contents(
    po2: float,
    pco2: float,
    ph: float,
    hb_g_dl: float,
    temp_c: float = 37.0,
    hct_frac: float = None,
    dpg_mm: float = 4.65,
):
    """
    Whole-blood O2 and CO2 content (mL/dL) using the coupled Bohr-Haldane
    model of Dash & Bassingthwaighte (Physiome Model 0149 / JSim).
    """
    if hct_frac is None:
        hct_frac = min(max(hb_g_dl * 0.03, 0.10), 0.75)

    T = temp_c

    # 1. P50 shift (Bohr effect, CO2, 2,3-DPG, and Temperature)
    p50_0 = 26.8
    delta_pco2 = 0.0482 * (pco2 - 40.0) - 0.0000364 * ((pco2 - 40.0) ** 2)
    delta_dpg = 0.0155 * (dpg_mm - 4.65)
    delta_t = 0.058 * (T - 37.0)

    p50 = (
        p50_0
        * (10.0 ** (0.48 * (7.4 - ph)))
        * math.exp(delta_pco2 * 0.02 + delta_dpg + delta_t * 0.05)
    )

    # 2. Hemoglobin O2 Saturation (Hill equation, n = 2.7)
    n_hill = 2.7
    po2_eff = max(po2, 1e-6)
    s_hbo2 = (po2_eff ** n_hill) / ((po2_eff ** n_hill) + (p50 ** n_hill))

    # 3. Total Whole-Blood O2 Content (mL O2 / dL blood)
    co2_dissolved_ml_dl = po2 * (0.0031 - 0.00003 * (T - 37.0))
    c_o2_ml_dl = (1.34 * hb_g_dl * s_hbo2) + co2_dissolved_ml_dl

    # 4. Total Whole-Blood CO2 Content (mL CO2 / dL blood)
    pk_prime = 6.086 + 0.042 * (7.4 - ph) + (38.0 - T) * (0.00472 + 0.00139 * (7.4 - ph))
    s_co2_mm = 0.0307 + 0.00057 * (37.0 - T) + 0.00002 * ((37.0 - T) ** 2)
    cp_co2_ml_dl = 2.226 * s_co2_mm * pco2 * (1.0 + (10.0 ** (ph - pk_prime)))

    denom = (3.352 - 0.456 * s_hbo2) * (8.142 - ph)
    c_co2_ml_dl = cp_co2_ml_dl * (1.0 - (0.0289 * hb_g_dl) / denom)

    return c_o2_ml_dl, c_co2_ml_dl, s_hbo2 * 100.0


# --- 1. METHOD SELECTION & RESET ---
sel_col, btn_col = st.columns([4, 1])
with sel_col:
    method = st.selectbox(
        "**Select Calculation Method:**",
        ["Capnography/dual-calorimeter", "EPER", "MEEP (Physiome 0149)"],
        on_change=reset_fields,
    )
with btn_col:
    st.markdown("<br>", unsafe_allow_html=True)
    st.button("↺ Reset Fields", on_click=reset_fields, use_container_width=True)

rid = st.session_state.reset_id

st.divider()

# --- 2. DYNAMIC INPUT FIELDS (ALL BLANK BY DEFAULT) ---
col1, col2 = st.columns(2)

with col1:
    st.markdown("### Standard Calorimetry")
    vo2 = st.number_input("VO2 (mL/min)", value=None, placeholder=0.0, step=0.1, key=f"vo2_{rid}")
    vco2 = st.number_input("VCO2 (mL/min)", value=None, placeholder=0.0, step=0.1, key=f"vco2_{rid}")

with col2:
    st.markdown(f"### {method} Parameters")

    ecmo_vo2 = ecmo_vco2 = sweep_flow = fi_o2 = fe_co2 = None
    blood_flow = hb = temp_c = hct_pct = None
    pre_ph = pre_po2 = pre_pco2 = post_ph = post_po2 = post_pco2 = None

    if method == "Capnography/dual-calorimeter":
        ecmo_vo2 = st.number_input("ECMO-VO2 (mL/min)", value=None, placeholder=0.0, key=f"ecmo_vo2_{rid}")
        ecmo_vco2 = st.number_input("ECMO-VCO2 (mL/min)", value=None, placeholder=0.0, key=f"ecmo_vco2_{rid}")

    elif method == "EPER":
        sweep_flow = st.number_input("ECMO sweep gas flow (L/min)", value=None, placeholder=0.0, key=f"sweep_{rid}")
        fi_o2 = st.number_input("ECMO FiO2 (%)", value=None, placeholder=0.0, key=f"fio2_{rid}")
        fe_co2 = st.number_input("ECMO FeCO2 (%)", value=None, placeholder=0.0, key=f"feco2_{rid}")

    elif method == "MEEP (Physiome 0149)":
        sub_col1, sub_col2 = st.columns(2)
        with sub_col1:
            blood_flow = st.number_input(
                "ECMO Blood Flow (L/min)", min_value=0.0, value=None, placeholder=0.0, step=0.1, key=f"flow_{rid}"
            )
            hb = st.number_input(
                "Hemoglobin (g/dL)", min_value=1.0, value=None, placeholder=0.0, step=0.1, key=f"hb_{rid}"
            )
        with sub_col2:
            temp_c = st.number_input(
                "Blood Temp (°C) [optional]",
                min_value=30.0,
                max_value=42.0,
                value=None,
                placeholder=37.0,
                step=0.1,
                help="Defaults to 37.0 °C if left blank",
                key=f"temp_{rid}",
            )
            hct_pct = st.number_input(
                "Hematocrit (%) [optional]",
                min_value=0.0,
                max_value=75.0,
                value=None,
                placeholder=0.0,
                step=0.5,
                help="Auto-estimated as Hb × 3 if left blank",
                key=f"hct_{rid}",
            )

        pre_col, post_col = st.columns(2)
        with pre_col:
            st.markdown("**Pre-Circuit (Venous)**")
            pre_ph = st.number_input(
                "Pre pH", min_value=6.80, max_value=7.80, value=None, placeholder=0.00, step=0.01, key=f"pre_ph_{rid}"
            )
            pre_po2 = st.number_input(
                "Pre PO2 (mmHg)", min_value=10.0, value=None, placeholder=0.0, step=1.0, key=f"pre_po2_{rid}"
            )
            pre_pco2 = st.number_input(
                "Pre PCO2 (mmHg)", min_value=10.0, value=None, placeholder=0.0, step=1.0, key=f"pre_pco2_{rid}"
            )
        with post_col:
            st.markdown("**Post-Circuit (Oxygenated)**")
            post_ph = st.number_input(
                "Post pH", min_value=6.80, max_value=7.80, value=None, placeholder=0.00, step=0.01, key=f"post_ph_{rid}"
            )
            post_po2 = st.number_input(
                "Post PO2 (mmHg)", min_value=10.0, value=None, placeholder=0.0, step=1.0, key=f"post_po2_{rid}"
            )
            post_pco2 = st.number_input(
                "Post PCO2 (mmHg)", min_value=10.0, value=None, placeholder=0.0, step=1.0, key=f"post_pco2_{rid}"
            )

st.divider()

# --- 3. CALCULATION LOGIC ---
meep_details = None

try:
    if method == "Capnography/dual-calorimeter":
        total_vo2 = vo2 + ecmo_vo2
        total_vco2 = vco2 + ecmo_vco2

    elif method == "EPER":
        calc_vo2 = (sweep_flow * 1000) * ((fi_o2 / 100) - ((fi_o2 / 100) - (fe_co2 / 100)))
        calc_vco2 = (sweep_flow * 1000) * (fe_co2 / 100)
        total_vo2 = vo2 + calc_vo2
        total_vco2 = vco2 + calc_vco2

    elif method == "MEEP":
        temp_val = temp_c if temp_c is not None else 37.0
        hct_frac = (hct_pct / 100.0) if hct_pct and hct_pct > 0 else None

        pre_co2, pre_cco2, pre_so2_est = physiome_0149_contents(pre_po2, pre_pco2, pre_ph, hb, temp_val, hct_frac)
        post_co2, post_cco2, post_so2_est = physiome_0149_contents(post_po2, post_pco2, post_ph, hb, temp_val, hct_frac)

        calc_vo2 = (post_co2 - pre_co2) * blood_flow * 10.0
        calc_vco2 = (pre_cco2 - post_cco2) * blood_flow * 10.0

        total_vo2 = vo2 + calc_vo2
        total_vco2 = vco2 + calc_vco2
        meep_details = (
            f"ECMO VO2: {calc_vo2:.1f} mL/min  |  ECMO VCO2: {calc_vco2:.1f} mL/min  |  "
            f"Est. SO2 (Pre/Post): {pre_so2_est:.1f}% / {post_so2_est:.1f}%"
        )

    # Global Weir and RQ formulas using method-specific totals
    final_ee = ((3.94 * total_vo2) + (1.11 * total_vco2)) * 1.44
    final_rq = total_vco2 / total_vo2 if total_vo2 != 0 else 0

    # --- 4. RESULTS DISPLAY ---
    res_col1, res_col2 = st.columns(2)
    with res_col1:
        st.metric("Energy Expenditure (kcal/day)", f"{final_ee:,.0f}")
    with res_col2:
        st.metric("Respiratory Quotient (RQ)", f"{final_rq:.2f}")

    if meep_details:
        st.caption(meep_details)

    st.divider()
    st.info(
        """
        **Clinical Interpretation of RQ:**
        In patients on ECMO, interpretation of RQ requires careful consideration of ventilator settings, ECMO sweep gas parameters, and overall clinical condition. RQ is unlikely to accurately reflect substrate utilization or feeding adequacy and must be interpreted with caution.
        """
    )
except TypeError:
    st.info("Awaiting complete data entry for calculation.")


# --- 5. DISCLAIMER & REFERENCES ---
st.divider()
st.warning(
    "**Disclaimer:** This calculator is intended for educational purposes and to increase accessibility to indirect calorimetry calculations in ECMO patients, it is not intended to diagnose or treat any condition or replace clinical judgement."
)

# --- 6. REFERENCES ---
st.divider()
st.markdown(
    """
**References:**
- Wollersheim T, Frank S, Müller MC, et al. Measuring Energy Expenditure in extracorporeal lung support Patients (MEEP) - Protocol, feasibility and pilot trial. *Clin Nutr.* 2018;37(1):301-307. doi:10.1016/j.clnu.2017.01.001
- De Waele E, Jonckheer J, Pen JJ, et al. Energy expenditure of patients on ECMO: A prospective pilot study. *Acta Anaesthesiol Scand.* 2019;63(3):360-364.
- Pelekhaty SL, Rector RP, Wu ZJ, et al. ECMO patient energy requirements: A descriptive, retrospective cohort study. *Nutr Clin Pract.* 2026;41(1):110-119. doi:10.1002/ncp.11330
"""
)

# --- 7. ATTRIBUTION & FEEDBACK ---
st.divider()
st.markdown("**Created by S Pelekhaty MS, RDN**")
st.caption("Published February 2026")
st.caption("Updated December 2026")

contact_email = "spelekhaty.lit@gmail.com"
subject = "Feedback on ECMO Metabolic Calculator"
body = "Hi, I have a question/feedback regarding the calculator..."
mail_link = f"mailto:{contact_email}?subject={subject}&body={body}"
st.link_button("📧 Provide Feedback", mail_link)

st.divider()
st.caption("✨ Tool for clinical and educational use.")
