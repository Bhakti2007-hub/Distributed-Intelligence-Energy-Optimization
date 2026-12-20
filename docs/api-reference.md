# API Reference

Base URL: `http://127.0.0.1:8001`
Interactive OpenAPI / Swagger UI: `http://127.0.0.1:8001/docs`

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Backend health check and Dask availability |
| `GET` | `/api/overview` | Mission Control aggregate metrics, nodes, and recent experiments |
| `GET` | `/api/cluster/config` | Fetch cluster parameters (`pue_factor`, `grid_carbon_g_per_kwh`, etc.) |
| `PUT` | `/api/cluster/config` | Update cluster configuration |
| `GET` | `/api/nodes` | List all compute nodes |
| `POST` | `/api/nodes` | Add a simulated compute node |
| `PATCH` | `/api/nodes/{node_id}` | Update node capacity, power envelope, or enable/disable state |
| `DELETE` | `/api/nodes/{node_id}` | Remove a node (detaches assigned workloads to `pending`) |
| `GET` | `/api/workloads/templates` | Fetch 5 predefined workload templates |
| `GET` | `/api/workloads` | List workloads (optional `status` and `workload_type` filters) |
| `POST` | `/api/workloads` | Create a validated workload |
| `DELETE` | `/api/workloads/{workload_id}` | Delete a workload |
| `POST` | `/api/workloads/import-csv` | Bulk-import workloads from UTF-8 `.csv` with per-row validation |
| `POST` | `/api/simulations/run` | Run a reproducible simulation for one strategy (optional `use_dask`) |
| `POST` | `/api/simulations/compare` | Compare all scheduling algorithms under identical constraints & seed |
| `POST` | `/api/simulations/multi-run` | Execute multi-seed stability benchmark |
| `POST` | `/api/simulations/reset` | Reset runtime metrics/assignments (`restore_defaults=true` re-seeds) |
| `GET` | `/api/ml/status` | Active ML model metadata, held-out metrics, baseline delta, feature importance |
| `POST` | `/api/ml/train` | Generate/load dataset, train model + baseline, persist artifact |
| `POST` | `/api/ml/predict` | Score all nodes and recommend optimal eligible placement |
| `GET` | `/api/energy/summary` | Energy methodology, equations, node power profiles, latest breakdown |
| `GET` | `/api/experiments` | List saved experiments |
| `POST` | `/api/experiments` | Run & save an experiment snapshot (optionally with 4-strategy comparison) |
| `GET` | `/api/experiments/{id}` | Inspect full experiment configuration, metrics, and assignments |
| `DELETE` | `/api/experiments/{id}` | Delete a saved experiment |
| `GET` | `/api/experiments/{id}/report/csv` | Download structured CSV report |
| `GET` | `/api/experiments/{id}/report/pdf` | Download ReportLab-rendered PDF report |
