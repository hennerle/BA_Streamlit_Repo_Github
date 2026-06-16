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
import plotly.io as pio
import streamlit.components.v1 as components
import os
import re
from streamlit_plotly_events import plotly_events

st.set_page_config(layout="wide", initial_sidebar_state="collapsed")

_component_dir = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "heatmap_zoomed_out"
)

_heatmap_component = components.declare_component(
    "heatmap_zoomed_out",
    path=_component_dir
)

def heatmap_zoomed_out(fig, times, height=600, key=None):
    return _heatmap_component(
        fig_json=fig.to_json(),
        times=times,
        height=height,
        key=key,
        default=None
    )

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
    st.write("Die Heatmap stellt den Flexibilitätsraum dar. Jede Zelle repräsentiert eine mögliche Verschiebung von Ladeleistungen über einen Zeitraum von einer Stunde.")
    st.write("Durch Anklicken einer Zelle öffnet sich die Zoom-Ansicht des gewählten 2×2-Stunden-Rasters, aufgeteilt in 8×8 Felder je 15 Minuten.")
    st.write("Die x-Achse beschreibt die Zeitpunkte zu denen für die Werte der Verschiebungen entladen wird.")
    st.write("Die y-Achse beschreibt die Zeitpunkte zu denen für die Werte der Verschiebungen geladen wird.")
    st.write("Die Farbe einer Zelle beschreibt den wirtschaftlichen Nutzen der Verschiebung.")
    st.write("Die Zelle mit dem größten wirtschaftlichen Nutzen ist zu Beginn mit einem roten Rechteck umrahmt. Sie können innerhalb der Zoom-Ansicht der Heatmap per Mausklick eine beliebige Zelle wählen, welche anschließend den Fahrpan anpasst.")
    st.write("Durch das Bewegen der Maus über eine Zelle erhalten Sie Informationen zu der jeweiligen Flexibilität.")
    st.write("5. Fahrplananpassung")
    st.write("Die Fahrplananpassung zeigt die Auswirkungen der gewählten Flexibilität auf den anfangs ausgwewählten Baseline-Fahrplan. An dem angepassten Fahrplan können Veränderungen der Ladeleistungen und deren zeitliche Verschiebung abgelesen werden.")


col1, col2 = st.columns([1, 1])
with col1:
    col_choose_schedule_button_1, col_choose_schedule_button_2 = st.columns(2)
    with col_choose_schedule_button_1:
        if st.button("Baseline-Fahrplan Option 1", use_container_width=True):
            st.session_state["zoomed_in_state"] = False
            st.session_state["last_clicked_cell_data"] = []
            st.session_state["selected_cell"] = []
            st.session_state['schedule_button_chosen'] = False
            st.session_state['button_col_choose_schedule_button_2_pressed'] = False
            st.session_state['button_col_choose_schedule_button_1_pressed'] = True
    with col_choose_schedule_button_2:
        if st.button("Baseline-Fahrplan Option 2", use_container_width=True):
            st.session_state["zoomed_in_state"] = False
            st.session_state["last_clicked_cell_data"] = []
            st.session_state["selected_cell"] = []
            st.session_state['schedule_button_chosen'] = False
            st.session_state['button_col_choose_schedule_button_1_pressed'] = False
            st.session_state['button_col_choose_schedule_button_2_pressed'] = True    
    if st.session_state.get('schedule_button_chosen', True):
        st.warning("Bitte einen Fahrplan auswählen.")


if st.session_state.get('button_col_choose_schedule_button_2_pressed', False):
    flex_data = data_service.get_flex_message_2_json()
elif st.session_state.get('button_col_choose_schedule_button_1_pressed', False):
    flex_data = data_service.get_flex_message_json()
else: flex_data = []

flex_matrix_heatmap_zoomed_in = None

if st.session_state.get('button_col_choose_schedule_button_1_pressed', False):
    charging_schedule_data = data_service.get_vehicle_schedule_json()

if st.session_state.get('button_col_choose_schedule_button_2_pressed', False):
    charging_schedule_data = data_service.get_vehicle_schedule_2_json()

if "zoomed_in_state" not in st.session_state:
    st.session_state["zoomed_in_state"] = False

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
            st.session_state["zoomed_in_state"] = False
            st.session_state["heatmap_click"] = []
            st.session_state["last_clicked_cell_data"] = []
            st.session_state["selected_cell"] = []
            st.session_state['button_b_pressed'] = False
            st.session_state['button_c_pressed'] = False
            st.session_state['button_a_pressed'] = True


    with col_choose_forecast_button_2:
        if st.button("Option B", use_container_width=True):
            st.session_state["zoomed_in_state"] = False
            st.session_state["heatmap_click"] = []
            st.session_state["last_clicked_cell_data"] = []
            st.session_state["selected_cell"] = []
            st.session_state['button_a_pressed'] = False
            st.session_state['button_c_pressed'] = False            
            st.session_state['button_b_pressed'] = True

    with col_choose_forecast_button_3:
        if st.button("Option C", use_container_width=True):
            st.session_state["zoomed_in_state"] = False
            st.session_state["heatmap_click"] = []
            st.session_state["last_clicked_cell_data"] = []
            st.session_state["selected_cell"] = []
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
if flex_data:
    entries = flex_data["payload"]["flexmatrix"]


    for entry in entries:
        increaseTimeEntry = datetime.fromisoformat(entry["buyContract"]["deliveryStart"])
        decreaseTimeEntry = datetime.fromisoformat(entry["sellContract"]["deliveryStart"])
        if entry["quantity"]["value"] > 0:
            hours.append(increaseTimeEntry.hour)
            hours.append(decreaseTimeEntry.hour)

    min_hour = min(hours)
    min_hour_zoomed_out = 0
    max_hour_zoomed_out = 25 
    max_hour_zoomed_in = max(hours)
    max_slot_zoomed_in = (max_hour_zoomed_in) * 4 + 1
    max_slot_zoomed_out = max_hour_zoomed_out 

    matrix_zoomed_in = np.zeros((max_slot_zoomed_in, max_slot_zoomed_in))
    matrix_zoomed_out = np.zeros((max_slot_zoomed_out, max_slot_zoomed_out))

    vehicle_naming_matrix = np.full((max_slot_zoomed_in, max_slot_zoomed_in),"", dtype=object)
    count = 0

    for entry in entries:
        increaseTimeEntry = datetime.fromisoformat(entry["buyContract"]["deliveryStart"])
        decreaseTimeEntry = datetime.fromisoformat(entry["sellContract"]["deliveryStart"])
        kW_value = entry["quantity"]["value"]

        increase_slot_zoomed_in = (increaseTimeEntry.hour - min_hour) * 4 + increaseTimeEntry.minute // 15
        decrease_slot_zoomed_in = (decreaseTimeEntry.hour - min_hour) * 4 + decreaseTimeEntry.minute // 15
    

        increase_slot_zoomed_out = (increaseTimeEntry.hour) 
        decrease_slot_zoomed_out = (decreaseTimeEntry.hour)  

        matrix_zoomed_out[increase_slot_zoomed_out, decrease_slot_zoomed_out] = kW_value

        for i in range(4):
            for j in range(4):
                if increase_slot_zoomed_in + i <= 46 and decrease_slot_zoomed_in + j <= 46:
                    matrix_zoomed_in[increase_slot_zoomed_in + i, decrease_slot_zoomed_in + j] = kW_value
    min_slot = 0
    matrix_zoomed_in = matrix_zoomed_in[min_slot:, min_slot:]
    matrix_zoomed_out = matrix_zoomed_out[min_slot:, min_slot:]
    matrix_zoomed_in = np.pad(matrix_zoomed_in, pad_width=4, mode='constant', constant_values=0)
    vehicle_naming_matrix = vehicle_naming_matrix[min_slot:, min_slot:]

    size_zoomed_in = matrix_zoomed_in.shape[0]
    size_zoomed_out = matrix_zoomed_out.shape[0]


    times_zoomed_in = [f"{(min_hour + i // 4):02d}:{(i % 4) * 15:02d}" for i in range(size_zoomed_in)]
    times_zoomed_out = [f"{(min_hour_zoomed_out + i):02d}:00" for i in range(size_zoomed_out)]
    dataFrame_zoomed_in = pd.DataFrame(
        matrix_zoomed_in,
        index=times_zoomed_in,
        columns=times_zoomed_in
    )

    dataFrame_zoomed_in.index.name = "Leistung [kW]"


    styled_dataFrame = dataFrame_zoomed_in.style.format("{:.0f}")

    cell_text_zoomed_in = np.empty(matrix_zoomed_in.shape, dtype=object)
    hover_data_zoomed_in = np.empty(matrix_zoomed_in.shape, dtype=object)
    calculated_energy_cost_zoomed_in = np.empty(matrix_zoomed_in.shape, dtype=object)

    cell_text_zoomed_out = np.empty(matrix_zoomed_out.shape, dtype=object)
    hover_data_zoomed_out = np.empty(matrix_zoomed_out.shape, dtype=object)
    calculated_energy_cost_zoomed_out = np.empty(matrix_zoomed_out.shape, dtype=object)

    zmin_global = 0
    zmax_global = 0

    if st.session_state["zoomed_in_state"]:
        with col2:
            _, col_right = st.columns([8, 2])
            with col_right:
                if st.button("Zurück zur Vollansicht"):
                    st.session_state["zoomed_in_state"] = False
                    st.session_state["heatmap_click"] = []
                    st.session_state["last_clicked_cell_data"] = []
                    st.session_state["selected_cell"] = []
                    st.rerun()

        x_idx_zoomed_out, y_idx_zoomed_out = st.session_state["selected_cell_zoomed_out"]
        x_idx_cell_red_rectangle, y_idx_cell_red_rectangle = st.session_state["position_red_rectangle"]

        size_sub = 8 

        if y_idx_zoomed_out  * 4 - 4 >= 0:
            row_start = y_idx_zoomed_out  * 4 
        else:
            row_start = 0
        if x_idx_zoomed_out  * 4 - 4 >= 0:
            col_start = x_idx_zoomed_out  * 4 
        else:
            col_start = 0


        matrix_sub = matrix_zoomed_in[row_start:row_start+size_sub, col_start:col_start+size_sub]


        times_load = [
            f"{min_hour + (row_start - 4 + k) // 4:02d}:{((row_start + k) % 4) * 15:02d}"
            for k in range(size_sub)
        ]
        
        times_discharge = [
            f"{min_hour + (col_start - 4 + k) // 4:02d}:{((col_start + k) % 4) * 15:02d}"
            for k in range(size_sub)
        ]

        calc_sub = np.full((size_sub, size_sub), "", dtype=object)
        hover_sub = np.full((size_sub, size_sub), "", dtype=object)

        highest_earning = 0
        pos_row_best = 0
        pos_col_best = 0
        pos_col_saver = 0

        for i in range(size_sub):
            highest_in_row = -1000
            i_abs = row_start + i 
            for j in range(size_sub):
                j_abs = col_start + j
                try:
                    wert = matrix_sub[i, j]
                except IndexError:
                    wert = 0
                if i_abs >= len(selected_forecast) or j_abs >= len(selected_forecast):
                    continue

                preis_laden = selected_forecast[i_abs]["strompreis_eur_kwh"] if 0 <= i_abs + 4 < len(selected_forecast) else 0
                preis_entladen = selected_forecast[j_abs]["strompreis_eur_kwh"] if 0 <= j_abs + 4 < len(selected_forecast) else 0

                if wert > 0:
                    earning = (preis_laden * (wert / 4)) * (-1) + preis_entladen * (wert / 4)
                    calc_sub[i, j] = earning
                    hover_sub[i, j] = (
                        f"Laden: {min_hour + (i_abs - 4) // 4:02d}:{(i_abs % 4) * 15:02d} ({preis_laden:.3f} €/kWh)<br>"
                        f"Entladen: {min_hour + (j_abs - 4) // 4:02d}:{(j_abs % 4) * 15:02d} ({preis_entladen:.3f} €/kWh)<br>"
                        f"Ladeleistung: {wert:.2f} kW<br>"
                        f"Ertrag: {earning:.3f} €<br>"
                    )
                    if highest_in_row < earning:
                        highest_in_row = earning
                        pos_col_saver = j
                else:
                    calc_sub[i, j] = ""
                    hover_sub[i, j] = ""

            if highest_in_row > highest_earning:
                highest_earning = highest_in_row
                pos_row_best = i
                pos_col_best = pos_col_saver

        calc_df = pd.DataFrame(
            calc_sub,
            index=times_load,
            columns=times_discharge
        )
    
        numeric_df_plot = calc_df.replace(0, 0)
        flex_matrix_heatmap_zoomed_in = px.imshow(
            numeric_df_plot,
            labels=dict(x="Entladen", y="Laden", color="Ertrag [€]"),
            aspect="auto",
            color_continuous_scale="Viridis",
            color_continuous_midpoint=0,
            zmin=zmin_global,
            zmax=zmax_global,
        )
        flex_matrix_heatmap_zoomed_in.update_xaxes(
            tickvals=list(range(size_sub)),
            ticktext=times_discharge,
        )
        flex_matrix_heatmap_zoomed_in.update_yaxes(
            tickvals=list(range(size_sub)),
            ticktext=times_load,
        )
        flex_matrix_heatmap_zoomed_in.update_traces(
            xgap=2, ygap=2,
            customdata=hover_sub,
            hovertemplate="%{customdata}<extra></extra>",
        )
        flex_matrix_heatmap_zoomed_in.update_layout(
            xaxis_title="Entladen (Zeit)",
            yaxis_title="Laden (Zeit)",
            height=600,
        )

        flex_matrix_heatmap_zoomed_in.update_xaxes(
        tickvals=[i - 0.5 for i in range(size_sub)],
        ticktext=times_discharge,
        )
        flex_matrix_heatmap_zoomed_in.update_yaxes(
            tickvals=[i - 0.5 for i in range(size_sub)],
            ticktext=times_load,
        )


        @st.fragment
        def heatmap_with_click():
            flex_matrix_heatmap_zoomed_in.layout.shapes = []
            if (x_idx_cell_red_rectangle == x_idx_zoomed_out or x_idx_cell_red_rectangle == x_idx_zoomed_out + 1) and (y_idx_cell_red_rectangle == y_idx_zoomed_out or y_idx_cell_red_rectangle == y_idx_zoomed_out + 1):
                flex_matrix_heatmap_zoomed_in.add_shape(
                    type="rect",
                    x0=pos_col_best - 0.5, x1=pos_col_best + 0.5,
                    y0=pos_row_best - 0.5, y1=pos_row_best + 0.5,
                    line=dict(color="red", width=3),
                    fillcolor="rgba(0,0,0,0)",
                )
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
            
            if st.session_state.get("selected_cell"):
                x_idx, y_idx = st.session_state["selected_cell"]
                flex_matrix_heatmap_zoomed_in.add_shape(
                    type="rect",
                    x0=x_idx - 0.5,
                    x1=x_idx + 0.5,
                    y0=y_idx - 0.5,
                    y1=y_idx + 0.5,
                    line=dict(color="black", width=2),
                    fillcolor="rgba(0,0,0,0)",
            )
            clicked = plotly_events(
                flex_matrix_heatmap_zoomed_in,
                click_event=True,
                hover_event=False,
                select_event=False,
                override_height=600,
                override_width="100%",
                key=f"heatmap_click_{st.session_state.get('selected_schedule', 'default')}",
            )

            if clicked:
                point = clicked[0]
                new_cell = (times_discharge.index(point["x"]), times_load.index(point["y"]))
                if new_cell != st.session_state.get("selected_cell"):
                    x_idx, y_idx = new_cell
                    charging_power_on_click = matrix_sub[y_idx, x_idx] 
                    st.session_state["last_clicked_cell_data"] = hover_sub[y_idx][x_idx]
                    st.session_state["selected_cell"] = new_cell
                    st.session_state["charging_power_on_click"] = charging_power_on_click
                    st.rerun(scope="fragment")

            unchanged_pairs = list(zip(aggregated_quarter_full.index, aggregated_quarter_full.values))
            pairs = list(zip(aggregated_quarter_full.index, aggregated_quarter_full.values))
            
            numeric_cost = np.where(calc_sub == '', np.nan, calc_sub).astype(float)
            if st.session_state.get("last_clicked_cell_data"):
                x_idx, y_idx = st.session_state["selected_cell"]
                
                last_clicked_data = st.session_state["last_clicked_cell_data"]

                laden_time    = re.search(r"Laden: (\d{2}:\d{2})", last_clicked_data).group(1)
                entladen_time = re.search(r"Entladen: (\d{2}:\d{2})", last_clicked_data).group(1)
                ladeleistung  = float(re.search(r"Ladeleistung: ([\d.]+)", last_clicked_data).group(1))
                cell_value = calc_sub[y_idx, x_idx]

                charging_power_on_click = st.session_state["charging_power_on_click"]
                
                
                x_1, y_1 = laden_time, ladeleistung
                laden_idx = next(i for i, (t, _) in enumerate(pairs) if t == laden_time)
                x_1, y_1 = pairs[laden_idx]
                pairs[laden_idx] = (x_1, y_1 + charging_power_on_click)

                x_2, y_2 = entladen_time, ladeleistung
                entladen_idx = next(i for i, (t, _) in enumerate(pairs) if t == entladen_time)
                x_2, y_2 = pairs[entladen_idx]
                pairs[entladen_idx] = (x_2, y_2 - charging_power_on_click)
                highlight_charge = laden_idx
                highlight_discharge = entladen_idx


            x_vals_unchanged = [f"{(i // 4):02d}:{(i % 4) * 15:02d}" for i in range(len(unchanged_pairs))]
            y_vals_unchanged = [p[1] for p in unchanged_pairs]

            x_vals = [f"{(i // 4):02d}:{(i % 4) * 15:02d}" for i in range(len(pairs))]
            y_vals = [p[1] for p in pairs]

            fig = go.Figure()

            fig.add_trace(go.Scatter(
                x=x_vals_unchanged,
                y=y_vals_unchanged,
                mode="lines",
                line=dict(shape="hv", width=0, color="rgba(0,0,0,0)"),
                fill="tozeroy",
                fillcolor="rgba(0, 0, 0, 0)",
                name="Ladeleistung",
                showlegend=False,
                hoverinfo="skip",
            ))

            aq_index_set = set(aggregated_quarter.index)

            filtered = [(x, y) for x, y in zip(x_vals, y_vals) if x in aq_index_set]

            x_vals_without_zeros = [p[0] for p in filtered]
            y_vals_without_zeros = [p[1] for p in filtered]

            extended_index = [*x_vals_without_zeros, x_vals_without_zeros[-1]]
            extended_values = [*y_vals_without_zeros, 0]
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
            if st.session_state.get("last_clicked_cell_data"):
                fig.data = fig.data[:-1]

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
                fig.add_trace(go.Scatter(
                    x=[x_vals[highlight_charge], x_vals[highlight_charge], x_vals[highlight_charge+1], x_vals[highlight_charge+1]],
                    y=[unchanged_pairs[highlight_charge][1], y_vals[highlight_charge], y_vals[highlight_charge], unchanged_pairs[highlight_charge][1]],
                    fill="toself",
                    fillcolor="rgba(65, 105, 225, 0.2)",
                    fillpattern=dict(
                        shape="/",            
                        fgcolor="royalblue",
                        bgcolor="rgba(0,0,0,0)",
                        size=8,
                        solidity=0.4
                    ),
                    line=dict(color="royalblue", width=2),
                    mode="lines",
                    name="Änderung des Ladeplans",
                    showlegend=False,  
                ))
                fig.add_trace(go.Scatter(
                    x=[x_vals[highlight_discharge], x_vals[highlight_discharge], x_vals[highlight_discharge+1], x_vals[highlight_discharge+1]],
                    y=[unchanged_pairs[highlight_discharge][1], y_vals[highlight_discharge], y_vals[highlight_discharge], unchanged_pairs[highlight_discharge][1]],
                    fill="toself",
                    fillcolor="rgba(65, 105, 225, 0.2)",
                    fillpattern=dict(
                        shape="/",           
                        fgcolor="royalblue",
                        bgcolor="rgba(0,0,0,0)",
                        size=8,
                        solidity=0.4
                    ),
                    line=dict(color="royalblue", width=2),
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
            
            fig.update_xaxes(
                tickmode="array",
                tickvals=tick_vals,
                ticktext=tick_labels,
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
    else:
        if selected_forecast is not None:
            rows, cols = matrix_zoomed_out.shape
            highest_earning_flexmatrix_overall = 0
            position_row_highest_earning = 0
            position_col_highest_earning = 0
            position_col_saver = 0
            charging_power_chosen_flexibility = None
            for i in range(rows):
                highest_earning_in_row = -1000
                for j in range(cols):
                    wert = matrix_zoomed_out[i, j]
                    preis_laden = 0
                    preis_entladen = 0
                    for k in range (4):
                        idx_i = (i) * 4 + k
                        if idx_i < len(selected_forecast):
                            preis_laden += selected_forecast[idx_i]["strompreis_eur_kwh"]
                        idx_j = (j) * 4 + k
                        if idx_j < len(selected_forecast):
                            preis_entladen += selected_forecast[idx_j]["strompreis_eur_kwh"]
                    if wert > 0:
                        calculated_energy_cost_zoomed_out[i, j] = (preis_laden * (wert)) * (-1) + preis_entladen * (wert)
                        cell_text_zoomed_out[i, j] = f"{calculated_energy_cost_zoomed_out[i, j]:.2f}€"
                        hover_data_zoomed_out[i, j] = (
                            f"Zelle auswählen für Zoom-Ansicht"
                        )
                    else:
                        cell_text_zoomed_out[i, j] = ""
                        hover_data_zoomed_out[i, j] = ""
                        calculated_energy_cost_zoomed_out[i, j] = ""
                    
                    if calculated_energy_cost_zoomed_out[i, j] != "" and highest_earning_in_row < float(calculated_energy_cost_zoomed_out[i, j]):
                        highest_earning_in_row = float(calculated_energy_cost_zoomed_out[i, j])
                        
                        position_col_saver = j
                if highest_earning_in_row > highest_earning_flexmatrix_overall:
                    position_row_highest_earning = i
                    position_col_highest_earning = position_col_saver
                    highest_earning_flexmatrix_overall = highest_earning_in_row
                    charging_power_chosen_flexibility = matrix_zoomed_in[position_row_highest_earning,position_col_highest_earning]

            numeric_vals = calculated_energy_cost_zoomed_out[calculated_energy_cost_zoomed_out != ""]
            zmin_global = float(np.min(numeric_vals.astype(float)))
            zmax_global = float(np.max(numeric_vals.astype(float)))
            calculated_data_frame = pd.DataFrame(
                calculated_energy_cost_zoomed_out,
                index=times_zoomed_out,
                columns=times_zoomed_out
            )


            display_data_zoomed_out = calculated_data_frame.replace(0, 0)

            flex_matrix_heatmap_zoomed_out = px.imshow(
                display_data_zoomed_out,
                labels=dict(x="Entladen", y="Laden", color="Ertrag [€]"),
                aspect="auto",
                color_continuous_scale="Viridis",
                color_continuous_midpoint=0,
                zmin=zmin_global,
                zmax=zmax_global,
            )

            flex_matrix_heatmap_zoomed_out.update_traces(xgap=2, ygap=2)

            flex_matrix_heatmap_zoomed_out.update_traces(
                texttemplate="%{text}",
                customdata=hover_data_zoomed_out,
                hovertemplate="%{customdata}<extra></extra>",
            )

            flex_matrix_heatmap_zoomed_out.update_layout(
                xaxis_title="Entladen (Zeit)",
                yaxis_title="Laden (Zeit)",
                height=600,
            )

            flex_matrix_heatmap_zoomed_out.add_shape(
                type="rect",
                x0=position_col_highest_earning - 0.5,
                x1=position_col_highest_earning + 0.5,
                y0=position_row_highest_earning - 0.5,
                y1=position_row_highest_earning + 0.5,
                line=dict(color="red", width=3),
                fillcolor="rgba(0,0,0,0)", 
            )

            flex_matrix_heatmap_zoomed_out.update_xaxes(
                tickvals=[i - 0.5 for i in range(size_zoomed_out)],
                ticktext=times_zoomed_out,
            )
            flex_matrix_heatmap_zoomed_out.update_yaxes(
                tickvals=[i - 0.5 for i in range(size_zoomed_out)],
                ticktext=times_zoomed_out,
            )

            @st.fragment
            def heatmap_with_click_zoomed_out():

                if st.session_state.get("selected_cell"):
                    x_idx, y_idx = st.session_state["selected_cell"]
                    flex_matrix_heatmap_zoomed_out.add_shape(
                        type="rect",
                        x0=x_idx - 0.5,
                        x1=x_idx + 0.5,
                        y0=y_idx - 0.5,
                        y1=y_idx + 0.5,
                        line=dict(color="black", width=2),
                        fillcolor="rgba(0,0,0,0)",
                )

                clicked = heatmap_zoomed_out(
                    flex_matrix_heatmap_zoomed_out,
                    times=times_zoomed_out,
                    height=600,
                    key="heatmap_click"
                )

                if clicked:
                    x_idx = times_zoomed_out.index(clicked["x"])
                    y_idx = times_zoomed_out.index(clicked["y"])
                    charging_power_on_click = matrix_zoomed_out[y_idx, x_idx] * (-1)
                    st.session_state["selected_cell_zoomed_out"] = (x_idx, y_idx)
                    st.session_state["position_red_rectangle"] = (position_col_highest_earning, position_row_highest_earning)
                    st.session_state["charging_power_on_click"] = charging_power_on_click
                    st.session_state["zoomed_in_state"] = True
                    st.rerun()
            with col2:

                heatmap_container = st.container()
            

                chart_placeholder = st.empty()

            with heatmap_container:
                heatmap_with_click_zoomed_out()
                st.text("Abbildung 2: Darstellung der Flex-Optionen als Heatmap-Flexmatrix:")







    

hide_sidebar = """
    <style>
        [data-testid="stSidebar"] { display: none; }
        [data-testid="stSidebarCollapsedControl"] { display: none; }
    </style>
"""
st.markdown(hide_sidebar, unsafe_allow_html=True)