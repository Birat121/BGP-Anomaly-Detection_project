# Research Methodology

## 1. Introduction

This project investigates the use of unsupervised machine learning for detecting Border Gateway Protocol (BGP) routing anomalies. The research focuses on identifying abnormal routing behaviour using the Isolation Forest algorithm in a controlled network simulation environment.

The experimental environment is developed using Graphical Network Simulator-3 (GNS3) and FRRouting (FRR). Controlled BGP routing scenarios are created to represent normal routing behaviour, prefix hijacking and route leaking.

The primary objective is to determine whether an Isolation Forest model trained exclusively on normal BGP routing observations can identify deviations associated with abnormal routing activities.

## 2. Research Objectives

The main objectives are:

- Design and implement a multi-AS BGP network using GNS3 and FRRouting.
- Establish normal BGP routing behaviour and collect baseline observations.
- Simulate prefix hijacking and route leaking scenarios.
- Extract relevant routing features from collected BGP data.
- Train an Isolation Forest model using normal observations only.
- Evaluate the model's ability to identify anomalous routing behaviour.
- Examine model performance during baseline, attack and recovery phases.

## 3. Experimental Environment

The experimental network is implemented using GNS3 with FRRouting instances running in Docker containers.

The simulated network consists of five Autonomous Systems (AS), each represented by an FRRouting router.

| Router | Autonomous System | Role |
|---|---|---|
| FRR-1 | AS65001 | Legitimate origin of 10.10.0.0/24 |
| FRR-2 | AS65002 | Observation and data collection point |
| FRR-3 | AS65003 | Legitimate origin of 10.30.0.0/24 |
| FRR-4 | AS65004 | Transit Autonomous System |
| FRR-5 | AS65005 | Competing origin and route leak experiment router |

The topology enables the observation of BGP routing information as routes are advertised, propagated, modified and withdrawn.

## 4. Research Design

A controlled experimental approach is adopted. Three routing conditions are investigated:

### 4.1 Normal Routing

The network operates under its legitimate BGP configuration. Routers establish BGP sessions and exchange their expected network prefixes.

This phase provides the baseline observations used to understand normal routing behaviour.

### 4.2 Prefix Hijacking

A controlled prefix hijacking scenario is created by configuring FRR-5 (AS65005) to originate the prefix 10.10.0.0/24, which is legitimately originated by FRR-1 (AS65001).

This creates a competing origin for the same prefix, allowing the observation of changes in BGP origin information and AS-path characteristics.

### 4.3 Route Leaking

A route leaking scenario is introduced through FRR-5, allowing a route learned from one BGP relationship to be advertised to another neighbour in a manner that represents unintended route propagation.

The resulting routing information is examined at the observation router to identify changes in AS-path behaviour and route propagation.

### 4.4 Recovery

After each simulated anomaly, the relevant configuration is restored to its intended state.

The recovery phase is used to observe whether routing information returns towards the expected normal condition.

## 5. Data Collection and Feature Engineering

BGP routing information is collected from the simulated environment using a Python-based collection process.

The collected observations are stored as JSON snapshots. These snapshots are subsequently processed to extract numerical features suitable for machine learning.

The feature set focuses on characteristics of BGP routing behaviour, including:

- AS-path length.
- Prefix length changes.
- BGP update and withdrawal frequency.
- Multiple Origin AS (MOAS) conflicts.
- Origin AS changes.
- AS-path change frequency.

The extracted features are organised into a structured dataset for model development and evaluation.

## 6. Machine Learning Approach

Isolation Forest is selected as the primary anomaly detection algorithm because it is an unsupervised learning method designed to identify observations that differ from the majority of the dataset.

Unlike supervised classification approaches, Isolation Forest does not require labelled attack examples during training.

### 6.1 Training

The Isolation Forest model is trained using observations collected under normal BGP routing conditions only.

This approach reflects a practical anomaly detection scenario in which normal network behaviour is available for training, but labelled attack examples may be limited or unavailable.

### 6.2 Detection

After training, the model is applied to observations from the normal, attack and recovery scenarios.

The model produces anomaly predictions based on how isolated individual observations are within the feature space.

The predictions are compared with the known experimental conditions to assess whether the simulated anomalies are distinguishable from normal routing behaviour.

## 7. Evaluation Strategy

The model is evaluated using the collected experimental observations and their corresponding scenario labels.

The evaluation considers:

- **Detection performance:** Whether simulated anomalous observations are identified.
- **False Positive Rate (FPR):** The proportion of normal observations incorrectly classified as anomalous.
- **Detection delay:** The time between the introduction of an anomaly and its detection, if supported by timestamped transition data.
- **Recovery behaviour:** Whether observations during recovery return towards the normal classification pattern.
- **Computational cost:** The processing requirements associated with feature extraction and model execution.

Results are analysed to understand the strengths and limitations of the proposed approach.

## 8. Research Limitations

The experiments are conducted in a controlled GNS3 simulation environment rather than a live production Internet routing environment.

The results therefore demonstrate the behaviour of the proposed detection approach under the implemented experimental conditions and should not be interpreted as proof of detection effectiveness across all real-world BGP attacks.

The performance of the model may also depend on the selected features, training observations, contamination setting and decision threshold.

## 9. Summary

This methodology provides a structured approach to investigating unsupervised BGP anomaly detection. By combining controlled routing experiments, Python-based feature extraction and Isolation Forest, the project evaluates whether deviations from normal BGP behaviour can be identified without using labelled attack data during model training.