import gradio as gr
import matplotlib.pyplot as plt
import missingno as msno
import pandas as pd
import os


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


def _make_message_fig(message):
    fig, ax = plt.subplots(figsize=(6, 2))
    ax.text(0.5, 0.5, message, ha="center", va="center")
    ax.axis("off")
    plt.tight_layout()
    return fig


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
                f"No rows for {selected_unit} + {selected_type}. Try picking: {suggestions}"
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
        ax1.set_title("Monthly Price Trend: " + str(selected_food))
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
        ax2.set_title("Top 10 Most Expensive Markets: " + str(selected_food))
        ax2.set_xlabel("Average Price (KES)")
        plt.tight_layout()

        summary = (
            "Highest Price Spike: "
            + str(monthly_prices.idxmax())
            + " (KES "
            + str(round(monthly_prices.max(), 2))
            + ")\n"
            + "Most Expensive Market: "
            + str(top_10_markets.index[0])
            + " (KES "
            + str(round(top_10_markets.iloc[0], 2))
            + ")"
        )
        return trend_chart, market_chart, summary

    except Exception as e:
        plt.close("all")
        err_msg = f"Could not display prices: {e}"
        return _make_message_fig("Plot unavailable"), _make_message_fig("Check inputs"), err_msg


def chat_bot(user_message, history):
    text = user_message.lower()

    found_food = next((f for f in all_foods if f.lower() in text), None)
    found_market = next((m for m in all_markets if m.lower() in text), None)

    mentioned_location = " in " in f" {text} "
    unmatched_location_note = ""
    if mentioned_location and found_market is None:
        unmatched_location_note = (
            "Note: No matching market was found in the dataset for your location query—showing available matching records instead.\n"
        )

    if found_food is None and found_market is None:
        return "Ask about a food (e.g., Maize, Sugar) or a market (e.g., Nairobi, Mandera)!"

    result = data.dropna(subset=["price"])
    if found_food:
        result = result[result["commodity"] == found_food]
    if found_market:
        result = result[result["market"] == found_market]

    if len(result) == 0:
        return "No records found for that exact food and market combination."

    sorted_data = result.sort_values("price")
    low_row = sorted_data.iloc[0]
    high_row = sorted_data.iloc[-1]
    avg_price = str(round(result["price"].mean(), 2))

    reply = unmatched_location_note
    reply += "Average Price: KES " + avg_price + " (" + str(len(result)) + " records)\n"
    reply += "Highest: KES " + str(high_row["price"]) + " in " + str(high_row["market"]) + " (" + str(high_row["unit"]) + ")\n"
    reply += "Lowest: KES " + str(low_row["price"]) + " in " + str(low_row["market"]) + " (" + str(low_row["unit"]) + ")"
    return reply


initial_unit = all_units[0] if all_units else None
initial_type = all_types[0] if all_types else None

with gr.Blocks() as app:
    gr.Markdown("# Kenya Food Prices Explorer")

    with gr.Tabs():
        with gr.Tab("1. Missing Data"):
            chart_buttons = gr.Radio(
                ["Bar Chart", "Matrix", "Heatmap"],
                value="Bar Chart",
                label="Pick a Missingno Chart",
            )
            missing_plot = gr.Plot()
            missing_table = gr.Dataframe(label="Exact Rows with Missing Values")
            chart_buttons.change(
                show_missing_chart,
                inputs=chart_buttons,
                outputs=[missing_plot, missing_table],
            )
            app.load(
                show_missing_chart,
                inputs=chart_buttons,
                outputs=[missing_plot, missing_table],
            )

        with gr.Tab("2. Price Explorer"):
            with gr.Row():
                food_box = gr.Dropdown(
                    all_foods,
                    value=all_foods[0] if all_foods else None,
                    label="Food Item",
                )
                unit_box = gr.Dropdown(
                    all_units,
                    value=initial_unit,
                    label="Unit",
                )
                type_box = gr.Dropdown(
                    all_types,
                    value=initial_type,
                    label="Price Type",
                )
            run_button = gr.Button("Show Prices")
            findings_text = gr.Textbox(label="Summary", lines=2)
            line_plot = gr.Plot()
            bar_plot = gr.Plot()

            food_box.change(
                update_options,
                inputs=food_box,
                outputs=[unit_box, type_box],
            )
            run_button.click(
                check_prices,
                inputs=[food_box, unit_box, type_box],
                outputs=[line_plot, bar_plot, findings_text],
            )

        with gr.Tab("3. Price Assistant"):
            gr.Markdown(
                "Ask about any commodity or Kenyan market (e.g., *Maize in Nairobi* or *Potatoes in Mandera*)."
            )
            gr.ChatInterface(fn=chat_bot)

app.launch(server_name="0.0.0.0", server_port=int(os.environ.get("PORT", 7860)))