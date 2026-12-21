# BGP Data Collection Process

## 1. Overview

This document describes the process used to collect BGP routing observations for the project, *Unsupervised Detection of BGP Routing Anomalies Using Isolation Forest: A GNS3-Based Simulation Study*.

The data collection process uses GNS3, FRRouting (FRR) and Python to capture routing information under three experimental conditions:

1. Normal routing.
2. Prefix hijacking.
3. Route leaking.

Each experiment includes baseline, attack and recovery phases.

## 2. Experimental Setup

The network is implemented in GNS3 using five FRRouting Docker containers.

| Router | AS Number | Purpose |
|---|---|---|
| FRR-1 | AS65001 | Legitimate origin of 10.10.0.0/24 |
| FRR-2 | AS65002 | BGP observation point |
| FRR-3 | AS65003 | Legitimate origin of 10.30.0.0/24 |
| FRR-4 | AS65004 | Transit router |
| FRR-5 | AS65005 | Competing origin and route leak router |

FRR-2 is used as the main observation point for examining the routing information received from neighbouring Autonomous Systems.

## 3. Initial Router Verification

Before collecting data, the routers are started in GNS3 and their connectivity is checked.

The following steps are performed:

1. Start all FRRouting routers.
2. Access the router consoles or connect through Docker.
3. Enter the FRRouting command-line interface.
4. Check whether the BGP routing process is running.
5. Verify the configured BGP neighbours.
6. Confirm that the expected BGP sessions are established.
7. Check the routing table and advertised prefixes.

Example verification commands:

```bash
vtysh
```

```text
show ip bgp summary
show ip bgp
show ip route
```

If the BGP process is not running, its configuration and service status must be checked before continuing.

Data collection should only begin after the relevant routing sessions and expected routes have been verified.

## 4. Data Collection Procedure

A Python-based collection script is used to retrieve BGP routing observations from the simulated network.

The collector stores the observations in JSON format, which are subsequently processed to generate the feature dataset.

The collection procedure follows three phases:

### 4.1 Baseline Phase

The network operates with its intended normal BGP configuration.

Steps:

1. Confirm that the expected BGP neighbours are established.
2. Verify the legitimate route advertisements.
3. Start the Python collection script.
4. Collect the configured number of observations.
5. Store the collected JSON snapshots under the baseline scenario.

Example command:

```powershell
python collect_bgp_auto.py --scenario prefix_hijack --phase baseline --count 30 --interval 5
```

The same baseline collection procedure is used for the route leaking experiment, with the scenario changed accordingly.

### 4.2 Attack Phase

After completing the baseline collection, the relevant BGP configuration is modified to introduce the simulated anomaly.

The collector is run again using the attack phase.

### 4.3 Recovery Phase

Once the attack observations have been collected, the modified configuration is restored.

The routing table and BGP advertisements are checked to confirm that the expected routing behaviour has returned.

The collector is then run again using the recovery phase.

Each phase is collected separately to maintain a clear distinction between normal, attack and recovery observations.

## 5. Prefix Hijacking Experiment

### 5.1 Objective

The prefix hijacking experiment investigates the impact of a competing Autonomous System originating a prefix already legitimately advertised by another AS.

The legitimate origin of 10.10.0.0/24 is FRR-1 (AS65001).

FRR-5 (AS65005) is configured to originate the same prefix to create the controlled hijacking scenario.

### 5.2 Baseline

Before introducing the hijacking scenario:

1. Verify that FRR-1 originates 10.10.0.0/24.
2. Confirm that FRR-2 receives the expected legitimate route.
3. Collect the baseline observations.

### 5.3 Attack Configuration

On FRR-5, a static route and BGP network advertisement are configured for the competing prefix.

Example configuration:

```text
configure terminal
ip route 10.10.0.0/24 Null0
router bgp 65005
 network 10.10.0.0/24
end
write memory
```

The resulting BGP information is inspected at FRR-2 to determine whether the competing origin is visible.

Example verification:

```text
show ip bgp 10.10.0.0/24
```

Once the competing route is observed, the collector is executed using the attack phase.

### 5.4 Recovery Configuration

After the attack collection is complete, the competing advertisement is removed.

Example configuration:

```text
configure terminal
router bgp 65005
 no network 10.10.0.0/24
exit
no ip route 10.10.0.0/24 Null0
end
write memory
```

The BGP routing information is checked again, and the recovery observations are collected.

## 6. Route Leaking Experiment

### 6.1 Objective

The route leaking experiment investigates unintended route propagation between BGP neighbours.

The legitimate origin of 10.30.0.0/24 is FRR-3 (AS65003). FRR-5 (AS65005) is used to introduce the controlled route propagation scenario.

### 6.2 Baseline

Before the experiment:

1. Verify the legitimate route advertisement from AS65003.
2. Confirm the expected routing information at FRR-2.
3. Collect the baseline observations.

### 6.3 Attack Configuration

The route filtering configuration on FRR-5 is modified to permit the route propagation being investigated.

The following example removes the outbound filtering policy previously applied to the relevant neighbour:

```text
configure terminal
router bgp 65005
 no neighbor 10.0.25.1 route-map BLOCK-LEAK out
end
write memory
```

The routing table at FRR-2 is inspected to verify whether the route is received through the expected AS path.

Example:

```text
show ip bgp 10.30.0.0/24
```

If the expected leaked route is visible, the attack-phase collection is started.

### 6.4 Recovery Configuration

After collecting the attack observations, the filtering policy is restored.

Example configuration:

```text
configure terminal
ip prefix-list BLOCK-LEAK seq 5 permit 10.30.0.0/24

route-map BLOCK-LEAK deny 10
 match ip address prefix-list BLOCK-LEAK

route-map BLOCK-LEAK permit 20

router bgp 65005
 neighbor 10.0.25.1 route-map BLOCK-LEAK out
end
write memory
```

The routing information is verified again before collecting the recovery observations.

**Important:** The commands above assume the neighbour and route-map configuration match the implemented topology. The route-map direction and neighbour relationship must be verified against the actual FRR configuration.

## 7. Snapshot Collection

The Python collector is used to gather routing observations during each experimental phase.

An example collection command is:

```powershell
python collect_bgp_auto.py --scenario route_leak --phase baseline --count 30 --interval 5
```

The scenario and phase arguments are changed for the remaining collection runs.

The exact number of observations and collection interval should be checked against the collector's supported command-line arguments.

The collected JSON snapshots contain the routing information used for subsequent feature extraction.

## 8. Dataset Organisation

The collected data is organised according to the experiment and collection phase.

Example structure:

```text
datasets/
├── prefix_hijack/
│   ├── baseline/
│   ├── attack/
│   └── recovery/
│
└── route_leak/
    ├── baseline/
    ├── attack/
    └── recovery/
```

The JSON snapshots are processed using Python scripts to extract relevant BGP features and produce structured CSV datasets.

## 9. Data Processing

After collection, the JSON observations are processed to extract the features used by the Isolation Forest model.

The processing workflow includes:

1. Load the collected JSON snapshots.
2. Parse the relevant BGP routing information.
3. Extract AS-path and prefix-related characteristics.
4. Calculate update, withdrawal and route-change features where available.
5. Handle missing or invalid values.
6. Organise the extracted features into CSV files.
7. Prepare the normal observations for model training and the attack/recovery observations for evaluation.

## 10. Training and Evaluation Data

The Isolation Forest model is trained using normal baseline observations only.

The attack and recovery observations are kept separate from the normal training dataset and are used to evaluate the model's behaviour under the experimental conditions.

The known experimental scenario labels are used for evaluation, not as training labels for the Isolation Forest model.

## 11. Data Collection Considerations

The following considerations are maintained throughout the experiments:

- Each phase is collected separately.
- BGP routing information is verified before collection begins.
- Configuration changes are performed between collection runs.
- The routing state is checked after introducing and removing each anomaly.
- The original JSON observations are retained for reproducibility.
- Dataset files intended for public release are reviewed to remove sensitive information and unnecessary data.

## 12. Summary

The data collection process provides a structured dataset representing normal BGP behaviour, controlled routing anomalies and recovery conditions.

These observations form the basis for feature extraction, Isolation Forest training and subsequent anomaly detection evaluation.