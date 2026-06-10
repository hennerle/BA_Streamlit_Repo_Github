import streamlit as st
import json
import pandas as pd
import numpy as np
import plotly.express as px
from datetime import datetime
import data_service
import energy_forecast_service
import plotly.graph_objects as go
import plotly.colors as pc
from streamlit_plotly_events import plotly_events

st.set_page_config(layout="wide", initial_sidebar_state="collapsed")

hide_sidebar = """
    <style>
        [data-testid="stSidebar"] { display: none; }
        [data-testid="stSidebarCollapsedControl"] { display: none; }
    </style>
"""
st.markdown(hide_sidebar, unsafe_allow_html=True)

with st.expander("Hinweise zu den Elementen und zur Verwendung des Dashboards", expanded=False):
    st.write("1. Baseline-Fahrplan auswählen") 
    st.write("Wählen Sie zunächst einen Baseline-Fahrplan aus. Dieser stellt die ursprünglich geplanten Ladeleistungen eines E-Truck Depots dar und bildet die Grundlage für die folgenden Anpassungen durch die Flexibilitäten.") 
    st.write("2. Strompreisprognose auswählen")
    st.write("Wählen Sie anschließend die Strompreisprognose aus. Die dargestellten Preise Orientieren sich an historischen Day-Ahead-Strompreisen und haben Einfluss auf die Zellen der Heatmap Flex-Matrix bezüglich der wirtschaftlichen Erträge.")
    st.write("3. Flexibilitätsraum/Flex-Matrix")
    st.write("Die Heatmap stellt den Flexibilitätsraum dar. Jede Zelle repräsentiert eine mögliche Verschiebung von Ladeleistungen über einen Zeitraum von 15 Minuten.")
    st.write("Die x-Achse beschreibt die Zeitpunkte zu denen für die Werte der Verschiebungen entladen wird.")
    st.write("Die y-Achse beschreibt die Zeitpunkte zu denen für die Werte der Verschiebungen geladen wird.")
    st.write("Die Farbe einer Zelle beschreibt den wirtschaftlichen Nutzen der Verschiebung.")
    st.write("Die Zelle mit dem größten wirtschaftlichen Nutzen ist zu Beginn bereits ausgewählt und mit einem roten Rechteck umrahmt. Sie können innerhalb der Heatmap per Mausklick eine beliebige Zelle wählen, welche anschließend den Fahrpan anpasst.")
    st.write("Durch das Bewegen der Maus über eine Zelle erhalten Sie Informationen zu der jeweiligen Flexibilität.")
    st.write("5. Fahrplananpassung")
    st.write("Die Fahrplananpassung zeigt die Auswirkungen der gewählten Flexibilität auf den anfangs ausgwewählten Baseline-Fahrplan. An dem angepassten Fahrplan können Veränderungen der Ladeleistungen und deren zeitliche Verschiebung abgelesen werden.")


col1, col2 = st.columns([1, 1])
with col1:
    col_choose_schedule_button_1, col_choose_schedule_button_2 = st.columns(2)
    with col_choose_schedule_button_1:
        if st.button("Baseline-Fahrplan Option 1", use_container_width=True):
            st.session_state['schedule_button_chosen'] = False
            st.session_state['button_col_choose_schedule_button_2_pressed'] = False
            st.session_state['button_col_choose_schedule_button_1_pressed'] = True
    with col_choose_schedule_button_2:
        if st.button("Baseline-Fahrplan Option 2", use_container_width=True):
            st.session_state['schedule_button_chosen'] = False
            st.session_state['button_col_choose_schedule_button_1_pressed'] = False
            st.session_state['button_col_choose_schedule_button_2_pressed'] = True    
    if st.session_state.get('schedule_button_chosen', True):
        st.warning("Bitte einen Fahrplan auswählen.")




flex_data = data_service.get_flex_message_json()
flex_matrix_heatmap = None

if st.session_state.get('button_col_choose_schedule_button_1_pressed', False):
    charging_schedule_data = data_service.get_vehicle_schedule_json()

if st.session_state.get('button_col_choose_schedule_button_2_pressed', False):
    charging_schedule_data = data_service.get_vehicle_schedule_2_json()

hours = []

if st.session_state.get('button_col_choose_schedule_button_2_pressed', False) or st.session_state.get('button_col_choose_schedule_button_1_pressed', False):
    def build_row_vehicles(vehicle_entries):
        row = {}
        for entry in vehicle_entries:
            time = datetime.fromisoformat(entry["time"]).strftime("%H:%M")
            row[time] = entry["value"]
        return row

    row1 = build_row_vehicles(charging_schedule_data["vehicle-1"])
    row2 = build_row_vehicles(charging_schedule_data["vehicle-2"])

    data_frame_vehicles = pd.DataFrame([row1, row2], index=["Fahrzeug A", "Fahrzeug B"])
    data_frame_vehicles = data_frame_vehicles.reindex(sorted(data_frame_vehicles.columns), axis=1)

    aggregated = data_frame_vehicles.sum()
    

    quarter_hours = []
    quarter_labels = []

    max_time = "12:00"

    for hour, value in zip(aggregated.index, aggregated.values):
        h = int(hour[:2])
        for minute in [0, 15, 30, 45]:
            label = f"{h:02d}:{minute:02d}"
            if label > max_time:
                break
            quarter_labels.append(label)
            quarter_hours.append(value)

    aggregated_quarter = pd.Series(quarter_hours, index=quarter_labels)


    full_labels = [f"{h:02d}:{m:02d}" for h in range(24) for m in [0, 15, 30, 45]]
    aggregated_quarter_full = pd.Series(0.0, index=full_labels)
    aggregated_quarter_full.update(aggregated_quarter)

    real_mask = aggregated_quarter_full.index.isin(aggregated_quarter.index)
    real_data = aggregated_quarter_full.copy()
    real_data[~real_mask] = None  

    baseline_data = aggregated_quarter_full.copy()
    baseline_data[real_mask] = None

    aggregated_quarter_full = pd.Series(
        data=0.0,
        index=full_labels
    )

    aggregated_quarter_full.update(aggregated_quarter)


    aggregated_quarter_full["24:00"] = 0.0

    tick_vals = list(aggregated_quarter_full.index)  
    tick_labels = [f"{h:02d}:00" if m == 0 else "" for h in range(24) for m in [0, 15, 30, 45]] + ["00:00"]


    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=aggregated_quarter_full.index,
        y=aggregated_quarter_full.values,
        mode="lines",
        line=dict(shape="hv", width=0, color="rgba(0,0,0,0)"), 
        fill="tozeroy",
        fillcolor="rgba(0, 0, 0, 0)",
        name="Gesamt (0–24h)",
        showlegend=False,
        hoverinfo="skip",
    ))

    first_real = aggregated_quarter.index[0]
    last_real = aggregated_quarter.index[-1]

    extended_index = [first_real, *aggregated_quarter.index, last_real]
    extended_values = [0, *aggregated_quarter.values, 0]

    fig.add_trace(go.Scatter(
        x=extended_index,
        y=extended_values,
        mode="lines",
        line=dict(shape="hv", width=2.5, color="royalblue"),
        fill="tozeroy",
        fillcolor="rgba(65, 105, 225, 0.2)",
        showlegend=False,
        hoverinfo="skip",
    ))

    fig.add_hline(
        y=20,
        line_dash="dash",
        line_color="red",
        annotation_text="Ladelimit 20 kW",
        annotation_position="top left",
    )

    fig.update_xaxes(
        tickmode="array",
        tickvals=tick_vals,
        ticktext=tick_labels,
    )
            


    fig.update_layout(
        xaxis_title="Uhrzeit",
        yaxis_title="Leistung [kW]",
        height=400,
    )

    with col1:
        st.plotly_chart(fig, width="stretch")
        st.text("Abbildung 1: Baseline Fahrplan (Depot-Optimizer)")






energy_forecast_a = data_service.get_energy__charts_forecast_A()
energy_forecast_b = data_service.get_energy_forecast_B()
energy_forecast_c = data_service.get_energy_forecast_C()

with col1:
    st.title("Strompreisprognosen")

    col_choose_forecast_button_1, col_choose_forecast_button_2, col_choose_forecast_button_3 = st.columns(3)

    with col_choose_forecast_button_1:
        if st.button("Option A", use_container_width=True):
            st.session_state['button_b_pressed'] = False
            st.session_state['button_c_pressed'] = False
            st.session_state['button_a_pressed'] = True


    with col_choose_forecast_button_2:
        if st.button("Option B", use_container_width=True):
            st.session_state['button_a_pressed'] = False
            st.session_state['button_c_pressed'] = False            
            st.session_state['button_b_pressed'] = True

    with col_choose_forecast_button_3:
        if st.button("Option C", use_container_width=True):
            st.session_state['button_a_pressed'] = False
            st.session_state['button_b_pressed'] = False
            st.session_state['button_c_pressed'] = True




for key in ["model_a", "model_b", "model_c"]:
    if key not in st.session_state:
        st.session_state[key] = False

with col1:
    if st.session_state.get('button_a_pressed', False):
        energy_forecast_service.create_chart(energy_forecast_a)
        st.text("Abbildung: Strompreisoption A")
        energy_forecast_service.select_model("model_a")

with col1:
    if st.session_state.get('button_b_pressed', False):
        energy_forecast_service.create_chart(energy_forecast_b)
        st.text("Abbildung: Strompreisoption B")
        energy_forecast_service.select_model("model_b")

with col1:
    if st.session_state.get('button_c_pressed', False):
        energy_forecast_service.create_chart(energy_forecast_c)
        st.text("Abbildung: Strompreisoption C")
        energy_forecast_service.select_model("model_c")

if st.session_state["model_a"]:
    selected_forecast = energy_forecast_a
elif st.session_state["model_b"]:
    selected_forecast = energy_forecast_b
elif st.session_state["model_c"]:
    selected_forecast = energy_forecast_c
else:
    selected_forecast = None
    with col1: 
        st.warning("Bitte eine Prognose auswählen.")

entries = flex_data["payload"]["flexmatrix"]


for entry in entries:
    increaseTimeEntry = datetime.fromisoformat(entry["buyContract"]["deliveryStart"])
    decreaseTimeEntry = datetime.fromisoformat(entry["sellContract"]["deliveryStart"])
    if entry["quantity"]["value"] > 0:
        hours.append(increaseTimeEntry.hour)
        hours.append(decreaseTimeEntry.hour)

min_hour = min(hours)
max_hour = max(hours)
max_slot = (max_hour) * 4 + 1

matrix = np.zeros((max_slot, max_slot))

vehicle_naming_matrix = np.full((max_slot, max_slot),"", dtype=object)
count = 0

for entry in entries:
    increaseTimeEntry = datetime.fromisoformat(entry["buyContract"]["deliveryStart"])
    decreaseTimeEntry = datetime.fromisoformat(entry["sellContract"]["deliveryStart"])
    kW_value = entry["quantity"]["value"]

    increase_slot = (increaseTimeEntry.hour - min_hour) * 4 + increaseTimeEntry.minute // 15
    decrease_slot = (decreaseTimeEntry.hour - min_hour) * 4 + decreaseTimeEntry.minute // 15

    for i in range(4):
        for j in range(4):
            if increase_slot + i <= 46 and decrease_slot + j <= 46:
                matrix[increase_slot + i, decrease_slot + j] = kW_value
min_slot = 0
matrix = matrix[min_slot:, min_slot:]
vehicle_naming_matrix = vehicle_naming_matrix[min_slot:, min_slot:]

size = matrix.shape[0]

times = [f"{(min_hour + i // 4):02d}:{(i % 4) * 15:02d}" for i in range(size)]
dataFrame = pd.DataFrame(
    matrix,
    index=times,
    columns=times
)

dataFrame.index.name = "Leistung [kW]"


styled_dataFrame = dataFrame.style.format("{:.0f}")

cell_text = np.empty(matrix.shape, dtype=object)
hover_data = np.empty(matrix.shape, dtype=object)
calculated_energy_cost = np.empty(matrix.shape, dtype=object)


if selected_forecast is not None:
    rows, cols = matrix.shape
    highest_earning_flexmatrix_overall = 0
    position_row_highest_earning = 0
    position_col_highest_earning = 0
    position_col_saver = 0
    charging_power_chosen_flexibility = None
    for i in range(rows):
        highest_earning_in_row = -1000
        for j in range(cols):
            wert = matrix[i, j]
            preis_laden = selected_forecast[i]["strompreis_eur_kwh"]
            preis_entladen = selected_forecast[j]["strompreis_eur_kwh"]
            if wert > 0:
                calculated_energy_cost[i, j] = (preis_laden * (wert / 4)) * (-1) + preis_entladen * (wert / 4)
                cell_text[i, j] = f"{calculated_energy_cost[i, j]:.2f}€"
                hover_data[i, j] = (
                    f"Laden: {min_hour + i // 4:02d}:{(i % 4) * 15:02d} ({preis_laden:.3f} €/kWh)<br>"
                    f"Entladen: {min_hour + j // 4:02d}:{(j % 4) * 15:02d} ({preis_entladen:.3f} €/kWh)<br>"
                    f"Ladeleistung: {wert:.2f} kW<br>"
                    f"Ertrag: {calculated_energy_cost[i, j]:.3f} €<br>"
                )
            else:
                cell_text[i, j] = ""
                hover_data[i, j] = ""
                calculated_energy_cost[i, j] = ""
            
            if calculated_energy_cost[i, j] != "" and highest_earning_in_row < float(calculated_energy_cost[i, j]):
                highest_earning_in_row = float(calculated_energy_cost[i, j])
                
                position_col_saver = j
        if highest_earning_in_row > highest_earning_flexmatrix_overall:
            position_row_highest_earning = i
            position_col_highest_earning = position_col_saver
            highest_earning_flexmatrix_overall = highest_earning_in_row
            charging_power_chosen_flexibility = matrix[position_row_highest_earning,position_col_highest_earning]


    calculated_data_frame = pd.DataFrame(
        calculated_energy_cost,
        index=times,
        columns=times
    )


    display_data = calculated_data_frame.replace(0, 0)

    flex_matrix_heatmap = px.imshow(
        display_data,
        labels=dict(x="Entladen", y="Laden", color="Ertrag [€]"),
        aspect="auto",
        color_continuous_scale="Viridis",
        color_continuous_midpoint=0,
    )

    flex_matrix_heatmap.update_traces(xgap=2, ygap=2)

    flex_matrix_heatmap.update_traces(
        texttemplate="%{text}",
        customdata=hover_data,
        hovertemplate="%{customdata}<extra></extra>",
    )

    flex_matrix_heatmap.update_layout(
        xaxis_title="Entladen (Zeit)",
        yaxis_title="Laden (Zeit)",
        height=600,
    )

    flex_matrix_heatmap.add_shape(
        type="rect",
        x0=position_col_highest_earning - 0.5,
        x1=position_col_highest_earning + 0.5,
        y0=position_row_highest_earning - 0.5,
        y1=position_row_highest_earning + 0.5,
        line=dict(color="red", width=3),
        fillcolor="rgba(0,0,0,0)", 
    )


    @st.fragment
    def heatmap_with_click():

        def get_cell_color(value, data_min, data_max, midpoint=0):
            max_abs = max(abs(data_min - midpoint), abs(data_max - midpoint))
            zmin = midpoint - max_abs
            zmax = midpoint + max_abs
            
            if zmax == zmin:
                norm = 0.5
            else:
                norm = (value - zmin) / (zmax - zmin)
            norm = max(0.0, min(1.0, norm))
            
            color = pc.sample_colorscale("RdYlGn", [norm])[0]
            return color
        
        if "selected_cell" in st.session_state:
            x_idx, y_idx = st.session_state["selected_cell"]
            flex_matrix_heatmap.add_shape(
                type="rect",
                x0=x_idx - 0.5,
                x1=x_idx + 0.5,
                y0=y_idx - 0.5,
                y1=y_idx + 0.5,
                line=dict(color="black", width=2),
                fillcolor="rgba(0,0,0,0)",
        )
        clicked = plotly_events(
            flex_matrix_heatmap,
            click_event=True,
            hover_event=False,
            select_event=False,
            override_height=600,
            override_width="100%",
            key="heatmap_click",
        )

        if clicked:
            point = clicked[0]
            new_cell = (times.index(point["x"]), times.index(point["y"]))

            if new_cell != st.session_state.get("selected_cell"):
                x_idx, y_idx = new_cell
                charging_power_on_click = matrix[y_idx, x_idx] * (-1)
                st.session_state["last_clicked_cell_data"] = hover_data[y_idx][x_idx]
                st.session_state["selected_cell"] = new_cell
                st.session_state["charging_power_on_click"] = charging_power_on_click
                st.rerun()

        unchanged_pairs = list(zip(aggregated_quarter.index, aggregated_quarter.values))
        pairs = list(zip(aggregated_quarter.index, aggregated_quarter.values))
        numeric_cost = np.where(calculated_energy_cost == '', np.nan, calculated_energy_cost).astype(float)
        if st.session_state.get("last_clicked_cell_data"):
            x_idx, y_idx = st.session_state["selected_cell"]
            cell_value = calculated_energy_cost[y_idx, x_idx]
            line_color = get_cell_color(
                cell_value,
                data_min=np.nanmin(numeric_cost),
                data_max=np.nanmax(numeric_cost),
                midpoint=0,
            )
            charging_power_on_click = st.session_state["charging_power_on_click"]
            
            x_1, y_1 = pairs[x_idx]
            pairs[x_idx] = (x_1, y_1 + charging_power_on_click)

            x_2, y_2 = pairs[y_idx]
            pairs[y_idx] = (x_2, y_2 - charging_power_on_click)
            highlight_charge = y_idx
            highlight_discharge = x_idx
        else: 
            highlight_charge = position_row_highest_earning
            highlight_discharge = position_col_highest_earning
            cell_value = calculated_energy_cost[position_row_highest_earning, position_col_highest_earning]
            line_color = get_cell_color(
                cell_value,
                data_min=np.nanmin(numeric_cost),
                data_max=np.nanmax(numeric_cost),
                midpoint=0,
            )
            x_1, y_1 = pairs[position_row_highest_earning]
            pairs[position_row_highest_earning] = (x_1, y_1 + charging_power_chosen_flexibility)

            x_2, y_2 = pairs[position_col_highest_earning]
            pairs[position_col_highest_earning] = (x_2, y_2 - charging_power_chosen_flexibility)

        x_vals = [f"{(i // 4) + 1:02d}:{(i % 4) * 15:02d}" for i in range(len(pairs))]
        y_vals = [p[1] for p in pairs]

        fig = go.Figure()

        fig.add_trace(go.Scatter(
            x=x_vals,
            y=y_vals,
            mode="lines",
            line=dict(shape="hv", width=2, color="royalblue"), 
            fill="tozeroy",
            fillcolor="rgba(65, 105, 225, 0.2)",
            name="Ladeleistung",
        ))
        
        highlight_color = "rgba(255, 140, 0, 0.5)"
        highlight_line = "darkorange"

        fig.add_trace(go.Scatter(
            x=[x_vals[highlight_charge], x_vals[highlight_charge], x_vals[highlight_charge+1], x_vals[highlight_charge+1]],
            y=[unchanged_pairs[highlight_charge][1], y_vals[highlight_charge], y_vals[highlight_charge], unchanged_pairs[highlight_charge][1]],
            fill="toself",
            fillcolor=highlight_color,
            line=dict(color=highlight_line, width=2),
            mode="lines",
            name="Änderung des Ladeplans",
            showlegend=False,  
        ))

        fig.add_trace(go.Scatter(
            x=[x_vals[highlight_discharge], x_vals[highlight_discharge], x_vals[highlight_discharge+1], x_vals[highlight_discharge+1]],
            y=[unchanged_pairs[highlight_discharge][1], y_vals[highlight_discharge], y_vals[highlight_discharge], unchanged_pairs[highlight_discharge][1]],
            fill="toself",
            fillcolor=highlight_color,
            line=dict(color=highlight_line, width=2),
            mode="lines",
            name="Änderung des Ladeplans",
            showlegend=True,
        ))

        fig.add_hline(
            y=20,
            line_dash="dash",
            line_color="red",
            annotation_text="Ladelimit 20 kW",
            annotation_position="top left",
        )

        fig.update_layout(
            xaxis_title="Uhrzeit",
            yaxis_title="Leistung [kW]",
            height=400,
        )

        if fig is not None:
            with chart_placeholder.container():
                st.plotly_chart(fig)
                st.text("Abbildung 3: Angepasster Fahrplan nach Auswahl einer Flexibilität")

    with col2:

        heatmap_container = st.container()
        

        chart_placeholder = st.empty()


    with heatmap_container:
        heatmap_with_click()
        st.text("Abbildung 2: Darstellung der Flex-Optionen als Heatmap-Flexmatrix:")






    

hide_sidebar = """
    <style>
        [data-testid="stSidebar"] { display: none; }
        [data-testid="stSidebarCollapsedControl"] { display: none; }
    </style>
"""
st.markdown(hide_sidebar, unsafe_allow_html=True)