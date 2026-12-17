import os
import gradio as gr
import matplotlib.pyplot as plt
import missingno as msno
import pandas as pd


data = pd.read_csv("wfp_food_prices_ken.csv")

if str(data.iloc[0, 0]).startswith("#"):
    data = data.iloc[1:].reset_index(drop=True)

data["price"] = pd.to_numeric(data["price"], errors="coerce")
data["date"] = pd.to_datetime(data["date"], errors="coerce")
data["month"] = data["date"].dt.to_period("M").astype(str)

all_foods = sorted(data["commodity"].dropna().unique().tolist())
all_markets = sorted(data["market"].dropna().unique().tolist())
all_units = sorted(data["unit"].dropna().unique().tolist())
all_types = sorted(data["pricetype"].dropna().unique().tolist())

county_cols = [c for c in ["admin1", "admin2"] if c in data.columns]
available_counties = sorted(
    {
        val
        for col in county_cols
        for val in data[col].dropna().astype(str).str.strip()
        if val
    }
)


def _make_message_fig(message):
    fig, ax = plt.subplots(figsize=(6, 2))
    ax.text(0.5, 0.5, message, ha="center", va="center")
    ax.axis("off")
    plt.tight_layout()
    return fig


#  Missing data 

def show_missing_chart(chart_choice):
    plt.close("all")
    fig, ax = plt.subplots(figsize=(10, 5))

    if chart_choice == "Bar Chart":
        msno.bar(data, ax=ax)
    elif chart_choice == "Matrix":
        msno.matrix(data, ax=ax, sparkline=False)
    elif chart_choice == "Heatmap":
        msno.heatmap(data, ax=ax)

    ax.set_title("Missing Data - " + chart_choice)
    plt.tight_layout()

    missing_rows = data[data.isnull().any(axis=1)].copy()
    missing_rows.insert(0, "Row_Number", missing_rows.index)
    return fig, missing_rows


# Price explorer

def update_options(selected_food):
    food_rows = data[data["commodity"] == selected_food].dropna(subset=["price", "date"])
    valid_units = sorted(food_rows["unit"].dropna().unique().tolist())
    valid_types = sorted(food_rows["pricetype"].dropna().unique().tolist())

    paired = (
        food_rows.dropna(subset=["unit", "pricetype"])
        .groupby(["unit", "pricetype"])
        .size()
        .sort_values(ascending=False)
    )

    if len(paired) > 0:
        best_unit, best_type = paired.index[0]
    else:
        best_unit = valid_units[0] if valid_units else None
        best_type = valid_types[0] if valid_types else None

    return (
        gr.Dropdown(choices=valid_units, value=best_unit),
        gr.Dropdown(choices=valid_types, value=best_type),
    )


def check_prices(selected_food, selected_unit, selected_type):
    try:
        if not selected_food or not selected_unit or not selected_type:
            plt.close("all")
            msg = "Please select a Food Item, Unit, and Price Type."
            return _make_message_fig(msg), _make_message_fig(msg), msg

        filtered_data = data[
            (data["commodity"] == selected_food)
            & (data["unit"] == selected_unit)
            & (data["pricetype"] == selected_type)
        ].dropna(subset=["price", "date"])

        if len(filtered_data) == 0:
            valid_pairs = (
                data[data["commodity"] == selected_food]
                .dropna(subset=["price", "date", "unit", "pricetype"])
                .groupby(["unit", "pricetype"])
                .size()
                .sort_values(ascending=False)
            )
            suggestions = ", ".join([f"{u} + {t}" for u, t in valid_pairs.index[:4]])
            tip = (
                f"No rows for {selected_unit} + {selected_type}. Try: {suggestions}"
                if suggestions
                else f"No price/date records found for {selected_food}."
            )
            plt.close("all")
            return (
                _make_message_fig("No data for this combination!"),
                _make_message_fig("Try a suggested pair."),
                tip,
            )

        plt.close("all")
        monthly_prices = filtered_data.groupby("month")["price"].mean()
        trend_chart, ax1 = plt.subplots(figsize=(9, 4))
        monthly_prices.plot(kind="line", marker="o", ax=ax1)
        ax1.set_title(f"Monthly Price Trend: {selected_food}")
        ax1.set_ylabel("Price (KES)")
        plt.xticks(rotation=45)
        plt.tight_layout()

        top_10_markets = (
            filtered_data.groupby("market")["price"]
            .mean()
            .sort_values(ascending=False)
            .head(10)
        )
        market_chart, ax2 = plt.subplots(figsize=(9, 4))
        top_10_markets.sort_values().plot(kind="barh", ax=ax2, color="coral")
        ax2.set_title(f"Top 10 Most Expensive Markets: {selected_food}")
        ax2.set_xlabel("Average Price (KES)")
        plt.tight_layout()

        summary = (
            f"Highest Price Spike: {monthly_prices.idxmax()} (KES {monthly_prices.max():.2f})\n"
            f"Most Expensive Market: {top_10_markets.index[0]} (KES {top_10_markets.iloc[0]:.2f})"
        )
        return trend_chart, market_chart, summary

    except Exception as e:
        plt.close("all")
        return _make_message_fig("Plot unavailable"), _make_message_fig("Check inputs"), f"Error: {e}"

# Price assisntant
def chat_bot(user_message, history):
    text = (user_message or "").strip().lower()
    if not text:
        return "Ask about a product and county—for example: **'milk in kajiado'** or **'maize in nakuru'**."

    matched_county = next((c for c in available_counties if c.lower() in text), None)
    matched_market = next((m for m in all_markets if str(m).lower() in text), None)

    food_term = text.split(" in ", 1)[0].strip()
    for prefix in ("price of ", "prices for ", "price for ", "check ", "find ", "show "):
        if food_term.startswith(prefix):
            food_term = food_term[len(prefix):].strip()

    matched_foods = [
        f for f in all_foods
        if (food_term and food_term in str(f).lower()) or (str(f).lower() in text)
    ]

    if not matched_foods and not matched_county and not matched_market:
        return "I couldn't match a product or county. Try 'milk in kajiado' or 'maize in nakuru'."

    matching_rows = data.dropna(subset=["price"]).copy()
    if matched_foods:
        matching_rows = matching_rows[matching_rows["commodity"].isin(matched_foods)]

    location_label = None
    if matched_county and county_cols:
        location_label = f"{matched_county} County"
        mask = pd.Series(False, index=matching_rows.index)
        for col in county_cols:
            mask = mask | (matching_rows[col].astype(str).str.strip().str.lower() == matched_county.lower())
        matching_rows = matching_rows[mask]
    elif matched_market:
        location_label = str(matched_market)
        matching_rows = matching_rows[matching_rows["market"].astype(str) == str(matched_market)]

         # If asked for a place that isn't in the CSV (like Machakos), show all Kenya records for that food!
        location_note = ""
        if " in " in f" {text} " and location_label is None and matched_foods:
                places = ", ".join(sorted(matching_rows["market"].dropna().unique().tolist())[:8])
                location_note = f"(That location isn't in the dataset—showing all Kenya records. Available markets include: {places})\n\n"
        

    if len(matching_rows) == 0:
        return f"No records found for{food_term or 'that item'} in {location_label or 'the dataset'}."

    found_items = ", ".join(sorted(matching_rows["commodity"].dropna().unique().tolist()))
    unit_summary = matching_rows.dropna(subset=["unit"]).groupby("unit")["price"].agg(["count", "mean", "min", "max"]).sort_values("count", ascending=False)


    unit_lines = [
        f"{u}: Avg KES {r['avg']:.2f}| Range: KES {r['min']:.2f} – KES {r['max']:.2f} ({int(r['count'])} records)"
        for u, r in unit_summary.head(10).iterrows()
    ]

    header = f"{location_label or 'Matching Items'} — Found: {found_items}"
    return f"{header}\nTotal Records: {len(matching_rows)}\n\nPrices by Unit:\n" + "\n".join(unit_lines)

initial_unit = all_units[0] if all_units else None
initial_type = all_types[0] if all_types else None
counties_list_text = ", ".join(available_counties) if available_counties else "No county columns found."

with gr.Blocks() as app:
    gr.Markdown("# Kenya Food Prices Explorer")
    with gr.Tabs():
        with gr.Tab("1. Missing Data"):
            chart_buttons = gr.Radio(["Bar Chart", "Matrix", "Heatmap"], value="Bar Chart", label="Pick a Missingno Chart")
            missing_plot = gr.Plot()
            missing_table = gr.Dataframe(label="Exact Rows with Missing Values")
            chart_buttons.change(show_missing_chart, inputs=chart_buttons, outputs=[missing_plot, missing_table])
            app.load(show_missing_chart, inputs=chart_buttons, outputs=[missing_plot, missing_table])

        with gr.Tab("2. Price Explorer"):
            with gr.Row():
                food_box = gr.Dropdown(all_foods, value=all_foods[0] if all_foods else None, label="Food Item")
                unit_box = gr.Dropdown(all_units, value=initial_unit, label="Unit")
                type_box = gr.Dropdown(all_types, value=initial_type, label="Price Type")
            run_button = gr.Button("Show Prices")
            findings_text = gr.Textbox(label="Summary", lines=2)
            line_plot = gr.Plot()
            bar_plot = gr.Plot()
            food_box.change(update_options, inputs=food_box, outputs=[unit_box, type_box])
            run_button.click(check_prices, inputs=[food_box, unit_box, type_box], outputs=[line_plot, bar_plot, findings_text])

        with gr.Tab("3. Price Assistant"):
            with gr.Accordion(f"Available Counties ({len(available_counties)})", open=False):
                gr.Markdown(f"Counties in dataset: {counties_list_text}")

            gr.ChatInterface(
                fn=chat_bot,
                title="Kenya Food Prices Assistant",
                description="Search any food word (like 'milk' or 'maize') and a county name (like 'Kajiado' or 'Nakuru') to see prices per unit.",
            )

app.launch(server_name="0.0.0.0", server_port=int(os.environ.get("PORT", 7860)))
