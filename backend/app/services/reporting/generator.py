"""CSV and PDF experiment report generation for ORBIT."""

from __future__ import annotations

import csv
import io
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.models.db_models import ExperimentRunModel
from app.services.energy.estimator import ENERGY_DISCLAIMER, ENERGY_METHODOLOGY_NAME


# Orbital Instrumentation colors for PDF reports
HEX_MIDNIGHT = colors.HexColor("#211A29")
HEX_CARBON = colors.HexColor("#30263A")
HEX_CORAL = colors.HexColor("#F07861")
HEX_AMBER = colors.HexColor("#E7B65B")
HEX_MIST = colors.HexColor("#E9E4EE")
HEX_LAVENDER = colors.HexColor("#6D607B")
HEX_LIGHT_BG = colors.HexColor("#F5F2F8")


def generate_experiment_csv(experiment: ExperimentRunModel) -> str:
    """Export experiment summary, node configuration, comparison, and assignments to CSV."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)

    writer.writerow(["ORBIT EXPERIMENT REPORT (SIMULATED METRICS)"])
    writer.writerow(["Disclaimer", ENERGY_DISCLAIMER])
    writer.writerow([])

    writer.writerow(["EXPERIMENT SUMMARY"])
    writer.writerow(["Field", "Value"])
    writer.writerow(["Experiment ID", experiment.id])
    writer.writerow(["Name", experiment.name])
    writer.writerow(["Description", experiment.description])
    writer.writerow(["Strategy", experiment.strategy])
    writer.writerow(["Execution Mode", experiment.execution_mode])
    writer.writerow(["Seed", experiment.seed])
    writer.writerow(["Created At (UTC)", experiment.created_at.isoformat()])
    writer.writerow(["Nodes", experiment.node_count])
    writer.writerow(["Workloads", experiment.workload_count])
    writer.writerow(["Completed", experiment.completed_count])
    writer.writerow(["Unassignable / Failed", experiment.failed_count])
    writer.writerow(["Makespan (s)", experiment.makespan_s])
    writer.writerow(["Total Execution Time (s)", experiment.total_execution_time_s])
    writer.writerow(["Avg Execution Time (s)", experiment.avg_execution_time_s])
    writer.writerow(["Avg CPU Utilization (%)", experiment.avg_cpu_utilization])
    writer.writerow(["Avg Memory Utilization (%)", experiment.avg_memory_utilization])
    writer.writerow(["Load Imbalance Index", experiment.load_imbalance_index])
    writer.writerow(["Deadline Met Rate", experiment.deadline_met_rate])
    writer.writerow(["Estimated Total Energy (Wh)", experiment.total_energy_wh])
    writer.writerow(["Energy per Workload (Wh)", experiment.energy_per_workload_wh])
    writer.writerow(["Estimated CO2 (gCO2e)", experiment.estimated_co2_g])
    writer.writerow(["Energy Methodology", ENERGY_METHODOLOGY_NAME])
    writer.writerow([])

    config_nodes: list[dict[str, Any]] = experiment.config_snapshot.get("nodes", [])
    if config_nodes:
        writer.writerow(["NODE CONFIGURATION"])
        writer.writerow(["Node ID", "Name", "Class", "CPU Cores", "Clock (GHz)", "Memory (GB)", "Idle (W)", "Max (W)", "Bandwidth (Gbps)", "Enabled"])
        for n in config_nodes:
            writer.writerow([
                n.get("id"),
                n.get("name"),
                n.get("node_class"),
                n.get("cpu_cores"),
                n.get("cpu_speed_ghz"),
                n.get("memory_gb"),
                n.get("idle_power_watts"),
                n.get("max_power_watts"),
                n.get("network_bandwidth_gbps"),
                n.get("enabled"),
            ])
        writer.writerow([])

    if experiment.comparison_snapshot:
        writer.writerow(["SCHEDULING STRATEGY COMPARISON"])
        writer.writerow([
            "Strategy",
            "Completed",
            "Makespan (s)",
            "Avg Exec (s)",
            "Avg CPU Util (%)",
            "Load Imbalance",
            "Est Energy (Wh)",
            "Deadline Met Rate",
        ])
        for row in experiment.comparison_snapshot:
            writer.writerow([
                row.get("strategy_label", row.get("strategy")),
                row.get("completed_count"),
                row.get("makespan_s"),
                row.get("avg_execution_time_s"),
                row.get("avg_cpu_utilization_pct"),
                row.get("load_imbalance_index"),
                row.get("total_energy_wh"),
                row.get("deadline_met_rate"),
            ])
        writer.writerow([])

    writer.writerow(["WORKLOAD ASSIGNMENTS"])
    writer.writerow([
        "Workload ID",
        "Workload Name",
        "Type",
        "Assigned Node",
        "Status",
        "Start (s)",
        "Exec (s)",
        "Transfer (s)",
        "End (s)",
        "Est Active Energy (Wh)",
        "Deadline Met",
        "Reason",
    ])
    for a in experiment.assignments:
        writer.writerow([
            a.workload_id,
            a.workload_name,
            a.workload_type,
            a.node_id or "UNASSIGNED",
            a.status,
            a.start_time_s,
            a.execution_time_s,
            a.transfer_time_s,
            a.end_time_s,
            a.estimated_energy_wh,
            a.deadline_met,
            a.reason,
        ])

    return buffer.getvalue()


def generate_experiment_pdf(experiment: ExperimentRunModel) -> bytes:
    """Render a clean scientific PDF report for an ORBIT experiment."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"ORBIT Experiment Report — {experiment.name}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "OrbitTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=19,
        textColor=HEX_MIDNIGHT,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "OrbitSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        textColor=HEX_LAVENDER,
        spaceAfter=10,
    )
    section_style = ParagraphStyle(
        "OrbitSection",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11.5,
        textColor=HEX_CARBON,
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "OrbitBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=12,
        textColor=HEX_MIDNIGHT,
    )
    note_style = ParagraphStyle(
        "OrbitNote",
        parent=styles["Normal"],
        fontName="Helvetica-Oblique",
        fontSize=8,
        leading=11,
        textColor=HEX_LAVENDER,
        backColor=HEX_LIGHT_BG,
        borderPadding=6,
    )

    story: list[Any] = []
    story.append(Paragraph("ORBIT — Distributed Intelligence & Energy Optimization", title_style))
    story.append(
        Paragraph(
            f"Experiment Report &nbsp;|&nbsp; ID: {experiment.id} &nbsp;|&nbsp; Strategy: {experiment.strategy} &nbsp;|&nbsp; Seed: {experiment.seed}",
            subtitle_style,
        )
    )
    story.append(Paragraph(f"<b>Simulation Notice:</b> {ENERGY_DISCLAIMER}", note_style))
    story.append(Spacer(1, 8))

    # Summary KPI table
    story.append(Paragraph("1. Performance & Energy Summary", section_style))
    summary_rows = [
        ["Experiment Name", experiment.name, "Execution Mode", experiment.execution_mode],
        ["Nodes / Workloads", f"{experiment.node_count} / {experiment.workload_count}", "Completed / Unassignable", f"{experiment.completed_count} / {experiment.failed_count}"],
        ["Makespan (s)", f"{experiment.makespan_s:.2f}", "Avg Exec Time (s)", f"{experiment.avg_execution_time_s:.2f}"],
        ["Avg CPU Util (%)", f"{experiment.avg_cpu_utilization:.2f}%", "Avg Mem Util (%)", f"{experiment.avg_memory_utilization:.2f}%"],
        ["Load Imbalance", f"{experiment.load_imbalance_index:.4f}", "Deadline Met Rate", f"{experiment.deadline_met_rate * 100:.1f}%"],
        ["Est. Total Energy", f"{experiment.total_energy_wh:.4f} Wh", "Energy / Workload", f"{experiment.energy_per_workload_wh:.4f} Wh"],
        ["Est. CO2e", f"{experiment.estimated_co2_g:.3f} g", "Recorded (UTC)", experiment.created_at.strftime("%Y-%m-%d %H:%M")],
    ]
    summary_table = Table(summary_rows, colWidths=[38 * mm, 50 * mm, 42 * mm, 48 * mm])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), HEX_LIGHT_BG),
                ("BACKGROUND", (2, 0), (2, -1), HEX_LIGHT_BG),
                ("TEXTCOLOR", (0, 0), (-1, -1), HEX_MIDNIGHT),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DCD5E4")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(summary_table)

    # Energy methodology
    story.append(Paragraph("2. Energy Estimation Methodology", section_style))
    energy_info = experiment.metrics_snapshot.get("energy", {})
    story.append(Paragraph(f"<b>Model:</b> {energy_info.get('methodology', ENERGY_METHODOLOGY_NAME)}", body_style))
    assumptions = energy_info.get("assumptions", [])
    for assumption in assumptions:
        story.append(Paragraph(f"&bull; {assumption}", body_style))

    # Node configuration
    config_nodes = experiment.config_snapshot.get("nodes", [])
    if config_nodes:
        story.append(Paragraph("3. Cluster Node Configuration", section_style))
        node_data = [["Node ID", "Name", "Class", "Cores", "GHz", "RAM (GB)", "Idle/Max (W)", "Enabled"]]
        for n in config_nodes:
            node_data.append([
                str(n.get("id", "")),
                str(n.get("name", ""))[:20],
                str(n.get("node_class", "")),
                str(n.get("cpu_cores", "")),
                str(n.get("cpu_speed_ghz", "")),
                str(n.get("memory_gb", "")),
                f"{n.get('idle_power_watts', 0)}/{n.get('max_power_watts', 0)}",
                "Yes" if n.get("enabled") else "No",
            ])
        node_table = Table(node_data, colWidths=[19 * mm, 35 * mm, 29 * mm, 14 * mm, 14 * mm, 18 * mm, 25 * mm, 16 * mm])
        node_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), HEX_MIDNIGHT),
                    ("TEXTCOLOR", (0, 0), (-1, 0), HEX_MIST),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, HEX_LIGHT_BG]),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#DCD5E4")),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(node_table)

    # Comparison table if available
    if experiment.comparison_snapshot:
        story.append(Paragraph("4. Strategy Comparison Results", section_style))
        comp_data = [["Strategy", "Completed", "Makespan (s)", "Avg Exec (s)", "CPU Util", "Imbalance", "Energy (Wh)", "Deadlines"]]
        for row in experiment.comparison_snapshot:
            comp_data.append([
                str(row.get("strategy_label", row.get("strategy", "")))[:22],
                str(row.get("completed_count", 0)),
                f"{float(row.get('makespan_s', 0)):.2f}",
                f"{float(row.get('avg_execution_time_s', 0)):.2f}",
                f"{float(row.get('avg_cpu_utilization_pct', 0)):.1f}%",
                f"{float(row.get('load_imbalance_index', 0)):.3f}",
                f"{float(row.get('total_energy_wh', 0)):.4f}",
                f"{float(row.get('deadline_met_rate', 0)) * 100:.0f}%",
            ])
        comp_table = Table(comp_data, colWidths=[40 * mm, 18 * mm, 21 * mm, 21 * mm, 17 * mm, 18 * mm, 22 * mm, 17 * mm])
        comp_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), HEX_CARBON),
                    ("TEXTCOLOR", (0, 0), (-1, 0), HEX_AMBER),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, HEX_LIGHT_BG]),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#DCD5E4")),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(comp_table)

    # Workload assignments
    story.append(Paragraph("5. Workload Assignments", section_style))
    assign_data = [["Workload", "Type", "Node", "Status", "Exec (s)", "End (s)", "Energy (Wh)", "Deadline"]]
    for a in experiment.assignments[:40]:
        assign_data.append([
            f"{a.workload_id} {a.workload_name[:16]}",
            a.workload_type[:16],
            a.node_id or "NONE",
            a.status,
            f"{a.execution_time_s:.2f}",
            f"{a.end_time_s:.2f}",
            f"{a.estimated_energy_wh:.4f}",
            "Met" if a.deadline_met else "Miss",
        ])
    assign_table = Table(assign_data, colWidths=[42 * mm, 27 * mm, 17 * mm, 19 * mm, 16 * mm, 16 * mm, 21 * mm, 16 * mm])
    assign_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), HEX_MIDNIGHT),
                ("TEXTCOLOR", (0, 0), (-1, 0), HEX_CORAL),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, HEX_LIGHT_BG]),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#DCD5E4")),
                ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
            ]
        )
    )
    story.append(assign_table)
    if len(experiment.assignments) > 40:
        story.append(Spacer(1, 4))
        story.append(Paragraph(f"Showing first 40 of {len(experiment.assignments)} assignments. Export CSV for full records.", body_style))

    doc.build(story)
    return buffer.getvalue()
