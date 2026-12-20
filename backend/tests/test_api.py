"""Integration tests for ORBIT FastAPI endpoints."""

from __future__ import annotations

import io


def test_health_and_overview(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    overview = client.get("/api/overview")
    assert overview.status_code == 200
    body = overview.json()
    assert body["total_nodes"] == 6
    assert body["total_workloads"] == 12
    assert "Simulated" in body["data_source_label"]


def test_node_crud_and_disable(client):
    create_resp = client.post(
        "/api/nodes",
        json={
            "id": "ORB-99",
            "name": "Test-Node-99",
            "node_class": "balanced",
            "cpu_cores": 8,
            "cpu_speed_ghz": 3.4,
            "memory_gb": 32,
            "idle_power_watts": 55,
            "max_power_watts": 180,
            "network_bandwidth_gbps": 10,
            "orbit_ring": 2,
            "orbit_angle_deg": 45,
        },
    )
    assert create_resp.status_code == 201
    assert create_resp.json()["id"] == "ORB-99"

    patch_resp = client.patch("/api/nodes/ORB-99", json={"enabled": False})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["enabled"] is False
    assert patch_resp.json()["status"] == "disabled"

    del_resp = client.delete("/api/nodes/ORB-99")
    assert del_resp.status_code == 200


def test_workload_creation_and_csv_import(client):
    bad = client.post(
        "/api/workloads",
        json={
            "name": "Bad Workload",
            "workload_type": "matrix_multiplication",
            "cpu_demand_cores": -2,
            "compute_units": 100,
            "memory_gb": 4,
            "input_size_mb": 100,
        },
    )
    assert bad.status_code == 422

    csv_content = (
        "name,workload_type,cpu_demand_cores,compute_units,memory_gb,input_size_mb,priority,deadline_seconds\n"
        "CSV MatMul,matrix_multiplication,4,350,12,500,3,90\n"
        "Bad Row,invalid_type,2,100,4,100,3,90\n"
    )
    files = {"file": ("batch.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    imp = client.post("/api/workloads/import-csv", files=files)
    assert imp.status_code == 200
    res = imp.json()
    assert res["imported_count"] == 1
    assert res["rejected_count"] == 1


def test_simulation_ml_compare_and_reports(client):
    train = client.post(
        "/api/ml/train",
        json={"num_samples": 400, "test_size": 0.2, "random_seed": 42, "algorithm": "random_forest", "regenerate_dataset": True},
    )
    assert train.status_code == 200
    assert train.json()["trained"] is True

    pred = client.post(
        "/api/ml/predict",
        json={
            "workload_type": "matrix_multiplication",
            "cpu_demand_cores": 4,
            "compute_units": 400,
            "memory_gb": 12,
            "input_size_mb": 512,
            "priority": 4,
        },
    )
    assert pred.status_code == 200
    assert pred.json()["recommended_node_id"] is not None

    sim = client.post(
        "/api/simulations/run",
        json={"strategy": "ml_intelligent", "seed": 42, "persist_experiment": True},
    )
    assert sim.status_code == 200
    exp_id = sim.json()["experiment_id"]
    assert exp_id is not None
    assert sim.json()["completed_count"] == 12

    compare = client.post("/api/simulations/compare", json={"seed": 42})
    assert compare.status_code == 200
    assert len(compare.json()["rows"]) == 4

    csv_rep = client.get(f"/api/experiments/{exp_id}/report/csv")
    assert csv_rep.status_code == 200
    assert "text/csv" in csv_rep.headers["content-type"]
    assert "ORBIT EXPERIMENT REPORT" in csv_rep.text

    pdf_rep = client.get(f"/api/experiments/{exp_id}/report/pdf")
    assert pdf_rep.status_code == 200
    assert pdf_rep.headers["content-type"] == "application/pdf"
    assert pdf_rep.content.startswith(b"%PDF")
