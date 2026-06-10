import streamlit as st
import json
import pandas as pd
import numpy as np
import plotly.express as px
from datetime import datetime
import data_service
import altair as alt


def create_chart(data, color="#1f77b4"):
    df = pd.DataFrame(data)
    df["stunde"] = (
        pd.to_datetime(df["stunde"], utc=True)
        .dt.tz_convert("Europe/Berlin")
        .dt.tz_localize(None)
    )

    chart = (
        alt.Chart(df)
        .mark_line(interpolate="step-after", strokeWidth=2.5, color=color)
        .encode(
            x=alt.X("stunde:T", title="Uhrzeit", axis=alt.Axis(format="%H:%M")),
            y=alt.Y("strompreis_eur_kwh:Q", title="Strompreis (€/kWh)"),
            tooltip=[
                alt.Tooltip("stunde:T", title="Stunde", format="%H:%M"),
                alt.Tooltip("strompreis_eur_kwh:Q", title="Preis (€/kWh)", format=".2f"),
            ],
        )
    )

    nulllinie = (
        alt.Chart(pd.DataFrame({"y": [0]}))
        .mark_rule(strokeDash=[4, 4], color="gray")
        .encode(y="y:Q")
    )

    st.altair_chart(chart + nulllinie, use_container_width=True)


def select_model(selected_key):
    keys = ["model_a", "model_b", "model_c"]
    for key in keys:
        if key != selected_key:
            st.session_state[key] = False
        else:
            st.session_state[key] = True
