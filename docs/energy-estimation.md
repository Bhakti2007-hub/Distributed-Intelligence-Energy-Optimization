# Energy Estimation Methodology

> **Disclaimer**: All energy and carbon figures in ORBIT are **analytical estimates** computed from configurable simulation parameters. They are **not** measurements from physical power meters, smart PDUs, or CPU RAPL counters.

## Model Equations

### 1. Active Dynamic Power per Workload

For workload $w$ with CPU demand $c_w$ running on node $n$ with $C_n$ cores, idle power $P_{\text{idle},n}$ (W), and max envelope power $P_{\text{max},n}$ (W):

$$u_{w,n} = \min\!\left(1.0, \frac{c_w}{C_n}\right)$$

$$P_{\text{active},w,n} = (P_{\text{max},n} - P_{\text{idle},n}) \cdot u_{w,n}^{1.1}$$

The `1.1` exponent models a mildly super-linear dynamic switching and thermal leakage curve as utilization approaches full capacity.

### 2. Active Workload Energy (Wh)

$$E_{\text{active},w,n} = \frac{P_{\text{active},w,n} \cdot t_{w,n}}{3600}$$

where $t_{w,n}$ is the simulated execution duration in seconds (including transfer time).

### 3. Node Baseline Idle Energy (Wh)

Over a batch makespan $T$ (seconds), each **enabled** node draws baseline idle power:

$$E_{\text{idle},n} = \frac{P_{\text{idle},n} \cdot T}{3600}$$

Disabled nodes contribute `0` Wh in the simulated cluster window.

### 4. Facility PUE Overhead & Total Energy (Wh)

$$E_{\text{IT}} = \sum_{n} \left(E_{\text{idle},n} + \sum_{w \in W_n} E_{\text{active},w,n}\right)$$

$$E_{\text{total}} = \text{PUE} \cdot E_{\text{IT}}$$

Default `PUE = 1.25×` (configurable in `cluster_config`).

### 5. Energy per Workload & Estimated Carbon

$$E_{\text{per\_workload}} = \frac{E_{\text{total}}}{N_{\text{completed}}}$$

$$\text{CO}_2\text{e (g)} = \frac{E_{\text{total}}}{1000} \cdot I_{\text{grid}}$$

Default grid carbon intensity $I_{\text{grid}} = 400.0\text{ gCO}_2\text{e/kWh}$ (configurable).
