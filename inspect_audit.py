import pandas as pd
from sklearn.metrics import cohen_kappa_score, confusion_matrix, classification_report

df = pd.read_excel("data/audit_150_samples_human_labeled.xlsx")
df["pred"] = df["predicted_category"].astype(str).str.strip()
df["human"] = df["human_label"].astype(str).str.strip()

print("=" * 70)
print("AUDIT HUMAN LABELS VERIFICATION REPORT")
print("=" * 70)
print(f"Total samples: {len(df)}")
acc = (df["pred"] == df["human"]).mean()
kappa = cohen_kappa_score(df["pred"], df["human"])
print(f"Overall Raw Agreement: {acc:.4f} ({acc*100:.1f}%)")
print(f"Cohen's Kappa: {kappa:.4f}")

print("\n--- Per-Category Counts ---")
counts = pd.DataFrame({"Predicted (Automated)": df["pred"].value_counts(), "Human Labeled": df["human"].value_counts()}).fillna(0).astype(int)
print(counts)

print("\n--- Transition Matrix (Automated -> Human) ---")
diffs = df[df["pred"] != df["human"]]
trans = diffs.groupby(["pred", "human"]).size().reset_index(name="count").sort_values("count", ascending=False)
for _, r in trans.iterrows():
    print(f"  {r['pred']:<6} -> {r['human']:<6} : {r['count']} cases")

print("\n--- Detailed Discrepancy Samples & Human Notes ---")
for (p, h), grp in diffs.groupby(["pred", "human"]):
    print(f"\n>>> Discrepancy: Predicted [{p}] vs Human [{h}] ({len(grp)} cases) <<<")
    for _, row in grp.head(2).iterrows():
        print(f"  Audit ID #{row['audit_id']} | Task: {row['task_id']} | Model: {row['model']}")
        print(f"  Status: base={row['base_status']}, plus={row['plus_status']}")
        print(f"  Exception: {row['exception_type']} - {row['exception_message']}")
        print(f"  Human Notes: {row['human_notes']}")
        code_preview = str(row['code']).replace('\n', ' ')[:100]
        print(f"  Code: {code_preview}...")

print("\n--- Human Notes Pattern Analysis ---")
print("Common themes in human notes:")
for note in df["human_notes"].dropna().unique()[:15]:
    print(f" - {note}")
