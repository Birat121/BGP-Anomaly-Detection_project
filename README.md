# BGP Routing Anomaly Detection Using Isolation Forest

## Overview

This project investigates the detection of Border Gateway Protocol (BGP) routing anomalies using unsupervised machine learning.

The system uses a simulated multi-AS network built with GNS3 and FRRouting (FRR). Routing information is collected from the network, processed using Python, and analysed using Isolation Forest to identify abnormal routing behaviour.

Two controlled BGP scenarios are investigated:

- Prefix Hijacking
- BGP Route Leaking

The project evaluates network behaviour across normal, attack and recovery phases.

## Research Objectives

- Build a simulated multi-AS BGP environment using GNS3 and FRRouting.
- Collect BGP routing information under normal and anomalous conditions.
- Extract relevant routing features from JSON snapshots.
- Train an Isolation Forest model using normal routing behaviour.
- Evaluate anomaly detection performance against simulated attacks.
- Analyse detection results and identify important routing features.

## Technologies Used

| Category           | Technologies         |
| ------------------ | -------------------- |
| Network Simulation | GNS3                 |
| Routing            | FRRouting (FRR), BGP |
| Programming        | Python               |
| Data Processing    | Pandas, NumPy        |
| Machine Learning   | Scikit-learn         |
| Explainability     | SHAP                 |
| Visualisation      | Matplotlib, Seaborn  |

## Network Scenarios

### 1. Prefix Hijacking

A competing autonomous system temporarily originates a prefix legitimately announced by another AS.

The experiment examines changes in origin AS information and competing BGP paths.

### 2. BGP Route Leaking

A router advertises a learned route contrary to the configured outbound routing policy.

The experiment examines changes in AS paths and route advertisements.

### Experiment Phases

Each scenario is evaluated across three phases:

1. Baseline – Normal routing behaviour.
2. Attack – Controlled anomalous routing behaviour.
3. Recovery – Restoration of the original routing behaviour.

## Project Workflow

1. Configure the GNS3 multi-AS topology.
2. Establish BGP peering using FRRouting.
3. Collect BGP routing snapshots in JSON format.
4. Extract routing features using Python.
5. Prepare datasets for machine learning.
6. Train the Isolation Forest model using normal-only data.
7. Evaluate detection performance.
8. Generate performance visualisations and feature explanations.

## Repository Structure

- `configs/` – FRR configuration examples.
- `scripts/` – Data collection, feature extraction and model evaluation.
- `datasets/sample/` – Sanitised sample datasets.
- `results/` – Evaluation metrics, predictions and figures.
- `topology/` – GNS3 topology documentation.
- `docs/` – Methodology and experiment documentation.
- `screenshots/` – Experimental evidence.

## Installation

Clone the repository:

```bash
git clone https://github.com/YOUR_USERNAME/BGP-Routing-Anomaly-Detection.git
cd BGP-Routing-Anomaly-Detection
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## Running the Project

The scripts are organised into separate stages:

1. BGP data collection.
2. Feature extraction.
3. Isolation Forest training.
4. Model evaluation.
5. Visualisation and explainability.

Refer to the documentation for the required configuration and execution order.

## Research Methodology

The Isolation Forest model is trained using normal-only BGP data. Attack and recovery datasets are kept separate for evaluation.

The project investigates routing features including:

- AS-path length.
- Prefix-related changes.
- BGP update and withdrawal frequency.
- Multiple Origin AS (MOAS) conflicts.
- Origin AS changes.

## Limitations

This is a controlled simulation study rather than a production Internet routing deployment. Experimental results depend on the simulated topology, routing configuration, collection interval and selected features.

## Author

MSc Cyber Security Project

## Disclaimer

This project is intended for academic research and controlled network simulation. All attack scenarios are performed within an isolated lab environment.
