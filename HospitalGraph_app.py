
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Hospital Readmissions Explorer", layout="wide")


FOCUS = "IL"
FOCUS_NAME = "Illinois"

NAVY = "#0b3954"
BLUE = "#4f8fb8"
CORAL = "#e07a5f"
GRAY = "#c9d1d9"

DIVERGING = [[0, "#2a7ab0"], [0.5, "#f3f3f3"], [1, "#d9772b"]]

CSV = "FY_2026_Hospital_Readmissions_Reduction_Program_Hospital.csv"

HIGH = "Higher than chance alone explains"
LOW = "lower than chance alone explains"
NORMAL = "Within normal variation"

FLAG_COLORS = {
    HIGH: CORAL,
    LOW: BLUE,
    NORMAL: "#8a99a8"
}


@st.cache_data
def load():

    raw = pd.read_csv(CSV)
    raw.columns = [c.strip().strip('"') for c in raw.columns]

    df = pd.DataFrame({
        "id": raw["Facility ID"].astype(str).str.strip(),
        "state": raw["State"].astype(str).str.strip(),
        "hospital": raw["Facility Name"].astype(str).str.strip(),
        "condition": raw["Measure Name"].astype(str).str.strip(),
        "ERR": pd.to_numeric(raw["Excess Readmission Ratio"], errors="coerce"),
        "discharges": pd.to_numeric(raw["Number of Discharges"], errors="coerce"),
        "expected_rate": pd.to_numeric(raw["Expected Readmission Rate"], errors="coerce")
    })

    df = df.dropna(subset=["ERR"])

    df["condition"] = (
        df["condition"].str.upper()
        .str.replace("READM-30-", "", regex=False)
        .str.replace("-HRRP", "", regex=False)
    )

    df["condition"] = df["condition"].replace({
        "AMI": "Heart attack",
        "CABG": "Bypass surgery",
        "COPD": "COPD",
        "HF": "Heart failure",
        "HIP-KNEE": "Hip/knee replacement",
        "PN": "Pneumonia"
    })

    df["hospital"] = df["hospital"].str.title()

    df["expected_n"] = df["discharges"] * df["expected_rate"] / 100

    se = 1 / np.sqrt(df["expected_n"].where(df["expected_n"] > 0))

    df["flag"] = NORMAL
    df.loc[df["ERR"] > 1 + 1.96 * se, "flag"] = HIGH
    df.loc[df["ERR"] < 1 - 1.96 * se, "flag"] = LOW
    df.loc[se.isna(), "flag"] = "Not enough data to judge"

    return df


df = load()
states = sorted(df["state"].unique())


il = df[df["state"] == FOCUS]

il_med = il.groupby("condition")["ERR"].median()
nat_med = df.groupby("condition")["ERR"].median()

gap = (il_med - nat_med).dropna().rename("gap").reset_index()
gap = gap.sort_values("gap")

worst = gap.iloc[-1]
best = gap.iloc[0]

il_pct = (il["ERR"] > 1).mean()
nat_pct = (df["ERR"] > 1).mean()

n_hosp = il["id"].nunique()
any_above = (il.groupby("id")["ERR"].max() > 1).mean()

n_high = (il["flag"] == HIGH).sum()
n_low = (il["flag"] == LOW).sum()


st.title("Hospital Readmissions: How Does Illinois Compare?")

st.caption(
    "Group Member: Carlos Bustamante & Kelvin Berko | "
    "Data: CMS Hospital Readmissions Reduction Program, FY 2026"
)

b1, b2, b3, b4 = st.columns(4)

b1.link_button(
    "Data Source (CMS)",
    "https://data.cms.gov/provider-data/dataset/9n3s-kdb3"
)

b2.link_button("Python analysis notebook (GitHub)", "https://github.com/carlosbUs-il/is445_demo")
b3.link_button("Python analysis notebook (GitHub)", "https://github.com/K-B246/is445_demo")
b4.link_button("App code (GitHub)", "https://github.com/carlosbUs-il/is445_demo/blob/main/streamlit_app.py")

st.info(
    f"**Key findings.** {FOCUS_NAME} has {n_hosp} hospitals in the program. "
    f"{il_pct:.0%} of its hospital results are above the expected 1.0, compared with "
    f"{nat_pct:.0%} nationally, and {any_above:.0%} of its hospitals are above 1.0 on at least one condition. "
    f"Compared with the nation, {FOCUS_NAME} looks least favorable on **{worst.condition}** "
    f"({worst.gap:+.3f}) and most favorable on **{best.condition}** ({best.gap:+.3f})."
)


st.header("What am I looking at?")
st.write("Medicare can reduce payments to hospitals when too many patients end up back in the hospital soon after leaving. For every hospital and health condition, the government publishes a ratio comparing how many patients comeback to how many that are *expected* to come back, taking into consideration how sick they were. A ratio of **1.0 means exactly what was expected**. Above 1.0 and it's more that what was expected, and anything below a 1.0 means fewer.")
st.write("Use the controls below to choose from a state and also a health condition. The map colors each state by their ratio: blue is better than expected, orange is worse, and grey is near expected. **Click a state** (or choose one from the list) to see its hospitals.")



st.header("Explore by state and condition")

k1, k2 = st.columns(2)

cond = k1.selectbox("Health condition", sorted(df["condition"].unique()))
pick = k2.selectbox(
    "Or choose a state from the list",
    states,
    index=states.index(FOCUS)
)

cdf = df[df["condition"] == cond]

state_med = (
    cdf.groupby("state")["ERR"]
    .median()
    .reset_index()
)

fig_map = px.choropleth(
    state_med,
    locations="state",
    locationmode="USA-states",
    color="ERR",
    scope="usa",
    color_continuous_scale=DIVERGING,
    range_color=(0.9, 1.1),
    color_continuous_midpoint=1.0,
    labels={"ERR": "Median ratio", "state": "State"}
)

fig_map.update_layout(
    title=dict(
        text=f"Typical readmission ratio by state: {cond}",
        font=dict(size=20, color=NAVY)
    ),
    coloraxis_colorbar=dict(
        title="Median<br>ratio",
        tickfont=dict(size=13)
    ),
    margin=dict(l=0, r=0, t=50, b=0),
    height=430,
    font=dict(size=14)
)

fig_map.update_traces(
    marker_line_color="white",
    marker_line_width=1
)

event = st.plotly_chart(
    fig_map,
    on_select="rerun",
    selection_mode="points",
    key="map",
    width="stretch"
)

pts = event.selection.points if event and event.selection else []
clicked = pts[0].get("location") if pts else None

state = clicked or pick

st.caption(
    f"Showing: **{state}**. A map click overrides the list; "
    "click the same state again to clear it."
)

sub = cdf[cdf["state"] == state].copy()

left, right = st.columns([3, 2])


with left:

    if sub.empty:
        st.info(f"No {cond} data for {state}.")

    else:

        sub["group"] = np.where(
            sub["ERR"] > 1,
            "Above expected (>1.0)",
            "At or below expected (≤1.0)"
        )

        sub["ERR_clip"] = sub["ERR"].clip(0.6, 1.5 - 1e-9)

        fig_h = px.histogram(
            sub,
            x="ERR_clip",
            color="group",
            range_x=(0.6, 1.5),
            color_discrete_map={
                "Above expected (>1.0)": CORAL,
                "At or below expected (≤1.0)": BLUE
            },
            labels={
                "ERR_clip": "Readmission ratio (1.0 = as expected)"
            }
        )

        fig_h.update_traces(
            xbins=dict(start=0.6, end=1.5, size=0.05)
        )

        fig_h.add_vline(
            x=1.0,
            line_dash="dash",
            line_color=NAVY
        )

        fig_h.update_layout(
            title=dict(
                text=f"{cond} in {state}: spread across {len(sub)} hospitals",
                font=dict(size=20, color=NAVY)
            ),
            yaxis_title="Number of hospitals",
            legend_title_text="",
            legend=dict(orientation="h", y=-0.25),
            bargap=0.05,
            font=dict(size=14),
            height=400
        )

        st.plotly_chart(fig_h, width="stretch")


with right:

    if not sub.empty:

        rank_tbl = (
            state_med.sort_values("ERR", ascending=False)
            .reset_index(drop=True)
        )

        rk = rank_tbl.index[rank_tbl["state"] == state]

        m1, m2 = st.columns(2)

        m1.metric(
            f"{state} typical ratio",
            f"{sub['ERR'].median():.3f}",
            f"{sub['ERR'].median() - cdf['ERR'].median():+.3f} vs. nation",
            delta_color="inverse"
        )

        m2.metric(
            "Hospitals above 1.0",
            f"{(sub['ERR'] > 1).mean():.0%}"
        )

        if len(rk):
            st.metric(
                "State rank (1 = highest ratio)",
                f"{rk[0] + 1} of {len(rank_tbl)}"
            )


if not sub.empty:

    st.markdown(f"**All {len(sub)} hospitals: {cond} in {state}**")

    tbl = (
        sub.sort_values("ERR", ascending=False)
        [["hospital", "ERR", "discharges", "flag"]]
        .rename(columns={
            "hospital": "Hospital",
            "ERR": "Ratio",
            "discharges": "Discharges",
            "flag": "Compared with chance"
        })
    )

    st.dataframe(
        tbl.style.format({
            "Ratio": "{:.3f}",
            "Discharges": "{:,.0f}"
        }),
        hide_index=True,
        width="stretch",
        height=260
    )

    st.download_button(
        "Download this table (CSV)",
        tbl.to_csv(index=False),
        file_name=f"{state}_{cond}_readmissions.csv",
        mime="text/csv"
    )


st.header(f"{FOCUS_NAME} in context")

gap["direction"] = np.where(
    gap["gap"] > 0,
    "Worse than nation",
    "Better than nation"
)

fig_gap = px.bar(
    gap,
    x="gap",
    y="condition",
    orientation="h",
    color="direction",
    color_discrete_map={
        "Worse than nation": CORAL,
        "Better than nation": BLUE
    },
    labels={
        "gap": f"{FOCUS_NAME} median ratio minus national median ratio",
        "condition": "Condition"
    }
)

fig_gap.add_vline(x=0, line_color=NAVY)

fig_gap.update_layout(
    title=dict(
        text=f"How {FOCUS_NAME} compares with the nation, by condition",
        font=dict(size=20, color=NAVY)
    ),
    legend_title_text="",
    font=dict(size=14),
    height=380
)

st.plotly_chart(fig_gap, width="stretch")


st.subheader(f"Is a high ratio real, or just chance? ({cond}, {state} highlighted)")

f = cdf.dropna(subset=["expected_n"])
f = f[f["expected_n"] > 0]

if f.empty:

    st.info("Not enough data for a funnel plot for this condition.")

else:

    xs = np.logspace(
        np.log10(f["expected_n"].min()),
        np.log10(f["expected_n"].max()),
        200
    )

    fig_f = go.Figure()

    rest = f[f["state"] != state]

    fig_f.add_trace(
        go.Scatter(
            x=rest["expected_n"],
            y=rest["ERR"],
            mode="markers",
            name="Other states",
            marker=dict(color=GRAY, size=5),
            text=rest["hospital"],
            hovertemplate="%{text}<br>Ratio %{y:.3f}<extra></extra>"
        )
    )

    mine = f[f["state"] == state]

    for flag, color in FLAG_COLORS.items():

        part = mine[mine["flag"] == flag]

        if not part.empty:

            fig_f.add_trace(
                go.Scatter(
                    x=part["expected_n"],
                    y=part["ERR"],
                    mode="markers",
                    name=f"{state}: {flag}",
                    text=part["hospital"],
                    marker=dict(
                        color=color,
                        size=9,
                        line=dict(color="white", width=1)
                    ),
                    hovertemplate="%{text}<br>Ratio %{y:.3f}<extra></extra>"
                )
            )

    for z, dash, label in [
        (1.96, "dash", "95% limits"),
        (3.09, "dot", "99.8% limits")
    ]:

        upper = 1 + z / np.sqrt(xs)
        lower = np.clip(1 - z / np.sqrt(xs), 0, None)

        fig_f.add_trace(
            go.Scatter(
                x=xs,
                y=upper,
                mode="lines",
                name=label,
                line=dict(color=NAVY, dash=dash, width=1.3)
            )
        )

        fig_f.add_trace(
            go.Scatter(
                x=xs,
                y=lower,
                mode="lines",
                line=dict(color=NAVY, dash=dash, width=1.3),
                showlegend=False
            )
        )

    fig_f.add_hline(y=1.0, line_color=NAVY)

    fig_f.update_layout(
        title=dict(
            text="Hospital ratio vs. size: do outliers exceed random variation?",
            font=dict(size=20, color=NAVY)
        ),
        xaxis=dict(
            title="Expected readmissions (a measure of hospital size)",
            type="log"
        ),
        yaxis=dict(
            title="Readmission ratio",
            range=[0.3, 2.2]
        ),
        legend=dict(orientation="h", y=-0.28),
        font=dict(size=14),
        height=520
    )

    st.plotly_chart(fig_f, width="stretch")

    st.caption(
        "Funnel plot: small hospitals sit at the left, where ratios naturally swing more, "
        "so the limits are wider there. Points outside the dashed lines differ from 1.0 "
        "by more than chance alone would usually explain."
    )


st.caption(
    f"Both charts above were created by the groupmembers for this project using the CMS data linked at the "
    f"top. Code: see the App code link."
)

st.header(f"What this tells us about Illinois")
st.write("Hospitals all over the U.S. get a readmission ratio for each condition their patients are in after coming back to the hospital. These ratios compare to how often and frequent patients keep coming back to the hospital with any resolved issues. If a hospital accrue a score of above 1.0, the average for most hospitals, it means that too many patients who first visit keep coming back due to unresolved or new issues during their time there. Graph: This grpah is meant to document the conditions that Illinois hospitals are worse at treating when it comes to the national median. The worst of the conditions is with hip/knee reaplacement and the least bad on COPD. The more readmission rates that Illinois does accrue, until they reach over 1.0, Medicare will cut funding for the hospitals until readimission for these condtions decrease. Funnel Plot: Each dot on the Funnel plot is meant to represent a hospital's readmission rate for heart failure. The left most graphs have the fewest cases of heart failure and have more variation with their documentaiton of readmission rates while those consisiting of the right side have more concrete data and give batter results for the graph to work with and give more information having less variation. The dashed lines are meant to show the range that is expected and as the funnel gets narrowed down it means we are working with a bigger hospital size.")

st.header("Why these chart choices?")
st.write("**Map:** a color scale with a neutral middle at 1.0 was chosen because it has a meaningful center. Blue and orange show better and worse than what was expected.")
st.write("**Histogram:** shows how the state's hospitals are spreadout, with the same 1.0 split with the same colors as well.")
st.write("**Bar chart:** compares conditions, colored by if the state is better or worse than the nation.")
st.write("**Funnel plot:** the standard way to compare hospitals of different patient sizes fairly.")

with st.expander("Methods and limitations"):
    st.markdown("- **Data:** CMS Hospital Readmissions Reduction Program, FY 2026 hospital file.\n"
        "- **Ratio:** predicted readmissions divided by expected readmissions, risk-adjusted by CMS.\n"
        "- **Missing data:** hospital results marked as too few cases or not available are removed, "
        "which can bias state comparisons toward larger hospitals.\n"
        "- **State typical ratio:** the median of its hospitals' ratios, not weighted by hospital size.\n"
        "- **Funnel limits:** an approximation using expected readmissions (discharges times expected rate) "
        "with a Poisson-style standard error. They are for exploration, not official CMS classification.\n"
        "- **Ranks and flags** describe one year of data and should not be used alone to judge quality.")