
from pathlib import Path
import pandas as pd


# ======================================================
# CONFIGURATION
# ======================================================
ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "python" / "data" / "processed"
OUTPUT_DIR = DATA_DIR

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

EXCLUDED_FILES = {
    "project_artifact_inventory.csv",
    "project_data_quality_report.csv",
    "model_evaluation_consolidated.csv",
}

MODEL_REPORT_KEYWORDS = (
    "model_evaluation",
    "model_comparison",
    "validation_comparison",
    "backtest_comparison",
)

BUSINESS_REPORT_KEYWORDS = (
    "business_summary",
    "profitability_summary",
    "performance_summary",
    "segment_summary",
    "category_summary",
    "status_summary",
)

# ======================================================
# 1. DISCOVER EXISTING REPORTS
# ======================================================
def main():
    print("=" * 60)
    print("NOVACART AI - FINAL PROJECT EVALUATION")
    print("=" * 60)

    csv_files = sorted(
        file for file in DATA_DIR.glob("*.csv")
        if file.name not in EXCLUDED_FILES
    )

    if not csv_files:
        print("No CSV reports found in:", DATA_DIR)
        return

    inventory_rows = []
    quality_rows = []
    model_frames = []
    business_frames = []

    for file in csv_files:
        try:
            df = pd.read_csv(file, low_memory=False)

            inventory_rows.append({
                "file_name": file.name,
                "rows": len(df),
                "columns": len(df.columns),
                "file_size_kb": round(file.stat().st_size / 1024, 2),
                "status": "Readable",
            })

            quality_rows.append({
                "file_name": file.name,
                "rows": len(df),
                "duplicate_rows": int(df.duplicated().sum()),
                "total_missing_cells": int(df.isna().sum().sum()),
                "columns_with_missing_values": int(
                    df.isna().any().sum()
                ),
                "status": "Review required"
                if df.isna().any().any() or df.duplicated().any()
                else "No basic issues detected",
            })

            name = file.name.lower()

            if any(keyword in name for keyword in MODEL_REPORT_KEYWORDS):
                tagged = df.copy()
                tagged.insert(0, "source_file", file.name)
                model_frames.append(tagged)

            if any(keyword in name for keyword in BUSINESS_REPORT_KEYWORDS):
                tagged = df.copy()
                tagged.insert(0, "source_file", file.name)
                business_frames.append(tagged)

        except Exception as exc:
            inventory_rows.append({
                "file_name": file.name,
                "rows": None,
                "columns": None,
                "file_size_kb": round(file.stat().st_size / 1024, 2),
                "status": f"Read error: {exc}",
            })

            quality_rows.append({
                "file_name": file.name,
                "rows": None,
                "duplicate_rows": None,
                "total_missing_cells": None,
                "columns_with_missing_values": None,
                "status": "Could not inspect",
            })

    # ==================================================
    # 2. SAVE ARTIFACT INVENTORY
    # ==================================================
    inventory = pd.DataFrame(inventory_rows)
    inventory.to_csv(
        OUTPUT_DIR / "project_artifact_inventory.csv",
        index=False,
    )

    # ==================================================
    # 3. SAVE BASIC DATA QUALITY REPORT
    # ==================================================
    quality = pd.DataFrame(quality_rows)
    quality.to_csv(
        OUTPUT_DIR / "project_data_quality_report.csv",
        index=False,
    )

    # ==================================================
    # 4. CONSOLIDATE MODEL EVALUATION REPORTS
    # ==================================================
    if model_frames:
        model_evaluation = pd.concat(
            model_frames,
            ignore_index=True,
            sort=False,
        )
    else:
        model_evaluation = pd.DataFrame([{
            "source_file": "No matching model reports found",
        }])

    model_evaluation.to_csv(
        OUTPUT_DIR / "model_evaluation_consolidated.csv",
        index=False,
    )

    # ==================================================
    # 5. CONSOLIDATE BUSINESS SUMMARY REPORTS
    # ==================================================
    if business_frames:
        business_summary = pd.concat(
            business_frames,
            ignore_index=True,
            sort=False,
        )
        business_summary.to_csv(
            OUTPUT_DIR / "business_summary_consolidated.csv",
            index=False,
        )

    # ==================================================
    # 6. PRINT PROJECT HEALTH SUMMARY
    # ==================================================
    readable_count = (
        inventory["status"].eq("Readable").sum()
        if not inventory.empty else 0
    )

    failed_count = len(inventory) - readable_count

    total_rows = (
        pd.to_numeric(inventory["rows"], errors="coerce").sum()
        if not inventory.empty else 0
    )

    total_missing = (
        pd.to_numeric(
            quality["total_missing_cells"], errors="coerce"
        ).sum()
        if not quality.empty else 0
    )

    total_duplicates = (
        pd.to_numeric(
            quality["duplicate_rows"], errors="coerce"
        ).sum()
        if not quality.empty else 0
    )

    print("\n========== PROJECT HEALTH ==========")
    print(f"CSV reports inspected: {len(csv_files):,}")
    print(f"Readable reports: {readable_count:,}")
    print(f"Reports with read errors: {failed_count:,}")
    print(f"Total rows across inspected reports: {total_rows:,.0f}")
    print(f"Missing cells across reports: {total_missing:,.0f}")
    print(f"Duplicate rows across reports: {total_duplicates:,.0f}")

    print("\n========== MODEL REPORTS ==========")
    for frame in model_frames:
        print(f"- {frame['source_file'].iloc[0]}")

    if not model_frames:
        print("No recognised model evaluation files found.")

    print("\n========== BUSINESS REPORTS ==========")
    for frame in business_frames:
        print(f"- {frame['source_file'].iloc[0]}")

    if not business_frames:
        print("No recognised business summary files found.")

    print("\n========== OUTPUT FILES ==========")
    print("project_artifact_inventory.csv")
    print("project_data_quality_report.csv")
    print("model_evaluation_consolidated.csv")

    if business_frames:
        print("business_summary_consolidated.csv")

    print(f"\nSaved in: {OUTPUT_DIR}")
    print(
        "\nNote: these are basic CSV checks, not proof of business "
        "correctness. Review known limitations in demand prediction, "
        "churn labels, return attribution, profit reconciliation, "
        "and inventory reorder logic before production use."
    )


if __name__ == "__main__":
    main()
