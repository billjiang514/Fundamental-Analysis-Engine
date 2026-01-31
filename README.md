# Fundamental-Analysis-Engine
A Python-based automated tool for fundamental stock screening and financial statement analysis.
# RationalInvest: Automated Fundamental Analysis Engine

## Overview
RationalInvest is a Python-based quantitative tool designed to bridge the gap between **fundamental analysis** and **automated screening**. 

Unlike traditional screeners, this tool not only filters stocks based on metrics (P/E, ROE, Debt/Equity) but also parses raw financial statements to identify **value discrepancies** that strictly quantitative models might miss.

## Key Features
- **Automated Data Fetching:** Integrates with [FMP/Yahoo Finance] API to pull real-time 10-K/10-Q data.
- **Custom Valuation Models:** Implements automated DCF (Discounted Cash Flow) and Graham Number calculations.
- **Risk Assessment:** Flags companies with deteriorating working capital or irregular cash flow patterns.
- **Visual Output:** Generates comprehensive PDF reports with trend visualization.

## Technologies Used
- **Python 3.9+**
- **Pandas & NumPy** (Data Manipulation)
- **Matplotlib/Seaborn** (Visualization)
- **Requests/yfinance** (API Handling)

## How to Run
1. Clone the repository:
   ```bash
   git clone [https://github.com/YourUsername/RationalInvest.git](https://github.com/YourUsername/RationalInvest.git)
   Install dependencies:

Bash

pip install -r requirements.txt
Run the main analysis script:

Bash

python main.py --ticker AAPL
