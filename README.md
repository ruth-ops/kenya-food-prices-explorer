# 🇰🇪 Kenya Food Prices Explorer & Assistant

An interactive 3-tab **Gradio** web application built with **Pandas**, **Matplotlib**, and **`missingno`** to explore World Food Programme (WFP) food price trends across Kenyan markets following the **CRISP-DM** framework.

## Features
- **Tab 1 — Missing Data (`missingno`):** Interactive Bar, Matrix, and Heatmap charts paired with a live table of incomplete rows (identifying missing coordinates in *Hola, Tana River*).
- **Tab 2 — Price Explorer:** Cascading dropdowns for Commodity, Unit, and Price Type to visualize monthly price spikes and the top 10 most expensive markets.
- **Tab 3 — Price Assistant:** A rule-based Pandas chatbot that answers questions about commodity and market prices across Kenya.

## How to Run Locally

1. Clone this repository:
   ```bash
   git clone https://github.com/ruth-ops/kenya-food-prices-explorer.git
   cd kenya-food-prices-explorer
   ```

2. Install the required libraries:
   ```bash
   pip install -r requirements.txt
   ```

3. Launch the Gradio app:
   ```bash
   python food_prices.py
   ```
## Live App
**[Open Kenya food prices explorer on render](https://kenya-food-prices-explorer.onrender.com/)
