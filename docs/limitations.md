# Limitations & Engineering Assumptions

To maintain scientific honesty, ORBIT explicitly documents the following boundaries:

1. **Simulated Execution**: Execution durations, network transfer times, queue contention, and CPU/memory utilizations are computed deterministically by mathematical equations rather than measured on a multi-host production cluster.
2. **Estimated Energy Only**: Watt-hour (`Wh`) and carbon (`gCO₂e`) metrics are derived from configured idle/max power envelopes, PUE, and grid intensity assumptions. They are not physical power-meter or RAPL measurements.
3. **Synthetic ML Training Data**: Because the ML model trains on data generated from the same physics module (`physics.py`), its high held-out `R²` demonstrates sound pipeline engineering, leakage prevention, and regressor fidelity—not guaranteed accuracy on real-world datacenter traces with OS noise, thermal throttling, or noisy neighbors.
4. **Sequential Per-Node Execution**: Each node models a single execution timeline slot (`available_at_s`) with contention penalty scaling rather than full multi-tenant cgroup/hypervisor bin-packing of overlapping containers on the same node.
5. **Optional Dask Mode**: When `use_dask=True` is toggled, ORBIT runs lightweight synthetic CPU kernels locally using Dask's threaded scheduler to demonstrate task-graph dispatch; it does not emulate remote network workers or physical power draw.
6. **Authentication & Multi-Tenancy**: As a local portfolio/research workbench, ORBIT does not implement user authentication, RBAC, or rate limiting.
7. **Database Scale**: SQLite is configured by default for zero-setup portability. Production multi-user deployments should point `ORBIT_DATABASE_URL` to PostgreSQL.
