
from __future__ import annotations

from io import BytesIO

import pandas as pd
import streamlit as st

from engine import (
    TypologyCatalog,
    build_summary,
    default_aluminium_offcuts,
    export_project_workbook,
    expand_window_rows,
    load_default_glass_offcuts,
    load_glass_specs,
    optimise_aluminium,
    optimise_glass,
)

st.set_page_config(page_title="Ali Fabrication System", page_icon="🪟", layout="wide")

@st.cache_resource
def get_catalog():
    return TypologyCatalog()

@st.cache_data
def get_glass_specs():
    return load_glass_specs()

@st.cache_data
def get_default_glass_offcuts():
    return load_default_glass_offcuts()

catalog = get_catalog()
variant_options = catalog.list_variant_options()
variant_map = dict(variant_options)
default_variant = variant_options[0][0]
glass_specs = get_glass_specs()

st.title("Ali Fabrication Aluminium & Glass System")
st.caption("Choose a typology, enter dimensions, and the app will generate profile cuts, offcut allocations, glass routing, and export sheets automatically.")

with st.sidebar:
    st.header("Project Controls")
    project_name = st.text_input("Project name", "Ali Fabrication Project")
    client_name = st.text_input("Client name", "")
    finish = st.text_input("Aluminium finish", "Powder Coated")
    stock_length_mm = st.number_input("Aluminium stock length (mm)", min_value=1000.0, value=6400.0, step=100.0)
    glass_sheet_width_mm = st.number_input("Glass sheet width (mm)", min_value=500.0, value=3660.0, step=10.0)
    glass_sheet_height_mm = st.number_input("Glass sheet height (mm)", min_value=500.0, value=2440.0, step=10.0)
    kerf_mm = st.number_input("Saw / cut kerf (mm)", min_value=0.0, value=3.0, step=0.5)
    default_glass_spec = st.selectbox("Default glass specification", glass_specs, index=max(0, glass_specs.index("6.38MM GREY TINTED LAMINATED GLASS")) if "6.38MM GREY TINTED LAMINATED GLASS" in glass_specs else 0)

if "windows" not in st.session_state:
    st.session_state.windows = [
        {
            "label": "W1",
            "variant_key": default_variant,
            "variant_label": variant_map[default_variant],
            "window_qty": 1,
            "glass_spec": default_glass_spec,
            "OVERALL WIDTH": 1200.0,
            "OVERALL HEIGHT": 1500.0,
            "VENT WIDTH": 600.0,
            "BOTTOM FIXED HEIGHT": 400.0,
            "BOTTOM CLEARANCE REQUIRED": 0.0,
            "MAIN VENT WIDTH": 0.0,
        }
    ]

if "al_offcuts" not in st.session_state:
    st.session_state.al_offcuts = default_aluminium_offcuts()

if "glass_offcuts" not in st.session_state:
    st.session_state.glass_offcuts = get_default_glass_offcuts()[:60]

tab1, tab2, tab3 = st.tabs(["Window Calculator", "Stock & Offcuts", "Results"])

with tab1:
    st.subheader("Window Entry")
    st.write("Use one row per window line. Each typology variant reflects the layouts discovered from your Excel calculator sheet.")
    window_df = pd.DataFrame(st.session_state.windows)
    edited = st.data_editor(
        window_df,
        num_rows="dynamic",
        use_container_width=True,
        key="window_editor",
        column_config={
            "variant_key": st.column_config.SelectboxColumn("Typology Variant", options=[k for k, _ in variant_options], format_func=lambda x: variant_map.get(x, x)),
            "glass_spec": st.column_config.SelectboxColumn("Glass Spec", options=glass_specs),
            "window_qty": st.column_config.NumberColumn("Window Qty", min_value=1, step=1),
            "OVERALL WIDTH": st.column_config.NumberColumn("OVERALL WIDTH", min_value=0.0, step=10.0),
            "OVERALL HEIGHT": st.column_config.NumberColumn("OVERALL HEIGHT", min_value=0.0, step=10.0),
            "VENT WIDTH": st.column_config.NumberColumn("VENT WIDTH", min_value=0.0, step=10.0),
            "BOTTOM FIXED HEIGHT": st.column_config.NumberColumn("BOTTOM FIXED HEIGHT", min_value=0.0, step=10.0),
            "BOTTOM CLEARANCE REQUIRED": st.column_config.NumberColumn("BOTTOM CLEARANCE REQUIRED", min_value=0.0, step=5.0),
            "MAIN VENT WIDTH": st.column_config.NumberColumn("MAIN VENT WIDTH", min_value=0.0, step=10.0),
        },
    )
    windows = edited.fillna(0).to_dict("records")
    for row in windows:
        row["variant_label"] = variant_map.get(row.get("variant_key"), row.get("variant_key"))
    st.session_state.windows = windows

    with st.expander("Typology variants detected from your calculator"):
        typology_rows = []
        for key, label in variant_options:
            variant = catalog.variant_lookup()[key]
            typology_rows.append({
                "Typology Variant": label,
                "Required inputs": ", ".join(variant["input_labels"]),
                "Profiles generated": len(variant["profiles"]),
                "Glass lines generated": len(variant["glass"]),
            })
        st.dataframe(pd.DataFrame(typology_rows), use_container_width=True)

with tab2:
    st.subheader("Offcut & Stock Lists")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Aluminium offcuts**")
        al_df = pd.DataFrame(st.session_state.al_offcuts or [{"profile": "", "length_mm": 0.0, "qty": 1}])
        al_edited = st.data_editor(
            al_df,
            num_rows="dynamic",
            use_container_width=True,
            key="al_offcuts_editor",
            column_config={
                "profile": st.column_config.TextColumn("Profile"),
                "length_mm": st.column_config.NumberColumn("Length (mm)", min_value=0.0, step=10.0),
                "qty": st.column_config.NumberColumn("Qty", min_value=1, step=1),
            },
        )
        st.session_state.al_offcuts = [r for r in al_edited.fillna(0).to_dict("records") if str(r.get("profile", "")).strip()]
    with c2:
        st.markdown("**Glass offcuts**")
        glass_df = pd.DataFrame(st.session_state.glass_offcuts)
        glass_edited = st.data_editor(
            glass_df,
            num_rows="dynamic",
            use_container_width=True,
            key="glass_offcuts_editor",
            column_config={
                "spec": st.column_config.SelectboxColumn("Glass Spec", options=glass_specs),
                "width_mm": st.column_config.NumberColumn("Width (mm)", min_value=0.0, step=10.0),
                "height_mm": st.column_config.NumberColumn("Height (mm)", min_value=0.0, step=10.0),
                "qty": st.column_config.NumberColumn("Qty", min_value=1, step=1),
            },
        )
        st.session_state.glass_offcuts = [
            r for r in glass_edited.fillna(0).to_dict("records")
            if str(r.get("spec", "")).strip() and float(r.get("width_mm", 0) or 0) > 0 and float(r.get("height_mm", 0) or 0) > 0
        ]

profile_rows, glass_rows, warnings = expand_window_rows(st.session_state.windows, catalog, default_glass_spec)
aluminium = optimise_aluminium(profile_rows, stock_length_mm, kerf_mm, st.session_state.al_offcuts)
glass = optimise_glass(glass_rows, glass_sheet_width_mm, glass_sheet_height_mm, kerf_mm, st.session_state.glass_offcuts)
summary = build_summary(st.session_state.windows, profile_rows, glass_rows, aluminium, glass, catalog.weights)

with tab3:
    if warnings:
        for msg in warnings:
            st.warning(msg)

    m1, m2, m3, m4, m5, m6 = st.columns(6)
    m1.metric("Window lines", summary["window_lines"])
    m2.metric("Total windows", summary["window_count"])
    m3.metric("Profile cuts", summary["profile_cuts"])
    m4.metric("Glass pieces", summary["glass_pieces"])
    m5.metric("Al new bars", summary["aluminium_new_bars"])
    m6.metric("Glass new sheets", summary["glass_new_sheets"])

    st.subheader("Project Summary")
    sum_df = pd.DataFrame([
        {"Metric": "Total profile length (mm)", "Value": round(summary["total_profile_length_mm"], 1)},
        {"Metric": "Total glass area (m²)", "Value": round(summary["total_glass_area_m2"], 3)},
        {"Metric": "Estimated aluminium weight (kg)", "Value": round(summary["estimated_weight_kg"], 2)},
        {"Metric": "Aluminium offcut hits", "Value": summary["aluminium_offcut_hits"]},
        {"Metric": "Glass offcut hits", "Value": summary["glass_offcut_hits"]},
    ])
    st.dataframe(sum_df, use_container_width=True)

    st.subheader("Aluminium")
    a1, a2, a3 = st.columns([1.5, 2, 1.2])
    with a1:
        st.markdown("**Profile pieces**")
        st.dataframe(pd.DataFrame(profile_rows), use_container_width=True, height=320)
    with a2:
        st.markdown("**New stock cutting plan**")
        st.dataframe(pd.DataFrame(aluminium["new_stock_jobs"]), use_container_width=True, height=320)
    with a3:
        st.markdown("**Bar summary**")
        st.dataframe(pd.DataFrame(aluminium["bars"]), use_container_width=True, height=320)

    st.markdown("**Aluminium offcut job cards**")
    st.dataframe(pd.DataFrame(aluminium["offcut_jobs"]), use_container_width=True, height=220)

    st.subheader("Glass")
    g1, g2, g3 = st.columns([1.4, 2, 1.1])
    with g1:
        st.markdown("**Glass pieces**")
        st.dataframe(pd.DataFrame(glass_rows), use_container_width=True, height=320)
    with g2:
        st.markdown("**Glass optimiser placements**")
        st.dataframe(pd.DataFrame(glass["optimiser_jobs"]), use_container_width=True, height=320)
    with g3:
        st.markdown("**Sheet summary**")
        st.dataframe(pd.DataFrame(glass["sheets"]), use_container_width=True, height=320)

    st.markdown("**Glass offcut job cards**")
    st.dataframe(pd.DataFrame(glass["offcut_jobs"]), use_container_width=True, height=220)

    export_bytes = export_project_workbook(
        {
            "project_name": project_name,
            "client_name": client_name,
            "finish": finish,
            "stock_length_mm": stock_length_mm,
            "glass_sheet_width_mm": glass_sheet_width_mm,
            "glass_sheet_height_mm": glass_sheet_height_mm,
        },
        st.session_state.windows,
        profile_rows,
        glass_rows,
        aluminium,
        glass,
        summary,
    )
    st.download_button(
        "Download project workbook",
        data=export_bytes,
        file_name=f"{project_name.replace(' ', '_').lower()}_fabrication_output.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
    )

st.caption("This app uses the typology structures found in your uploaded Excel calculator and adds automatic aluminium offcut allocation, glass offcut checking, and new-sheet placement in one interface.")
