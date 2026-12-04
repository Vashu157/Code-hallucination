import fs from "node:fs/promises";
import path from "node:path";
import { FileBlob, SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const workspace = process.cwd();
const inputPath = path.join(workspace, "data", "audit_150_samples.csv");
const outputDir = path.join(workspace, "outputs", "audit_150_labeled");
const outputPath = path.join(outputDir, "audit_150_samples_human_labeled.xlsx");

const labels = [
  // 1-10
  "Clean", "Clean", "Clean", "Clean", "LDH", "DCH", "Clean", "Clean", "Clean", "Clean",
  // 11-20
  "PCH", "Clean", "Clean", "Clean", "ESH", "Clean", "Clean", "Clean", "Clean", "LFH",
  // 21-30
  "IH", "DCH", "Clean", "LFH", "Clean", "Clean", "PCH", "LFH", "IH", "DCH",
  // 31-40
  "LDH", "Clean", "Clean", "DCH", "IH", "DCH", "Clean", "LDH", "Clean", "LDH",
  // 41-50
  "IH", "Clean", "Clean", "ESH", "Clean", "LFH", "PCH", "ESH", "Clean", "Clean",
  // 51-60
  "LFH", "Clean", "IH", "Clean", "IH", "DCH", "DCH", "Clean", "LFH", "PCH",
  // 61-70
  "Clean", "Clean", "LDH", "SAH", "Clean", "Clean", "IH", "SAH", "LDH", "Clean",
  // 71-80
  "LDH", "SAH", "IH", "LFH", "SAH", "IH", "Clean", "Clean", "Clean", "Clean",
  // 81-90
  "Clean", "Clean", "DCH", "PCH", "Clean", "SAH", "SAH", "LFH", "LFH", "LDH",
  // 91-100
  "Clean", "LFH", "LFH", "Clean", "LDH", "Clean", "IH", "Clean", "Clean", "Clean",
  // 101-110
  "Clean", "SAH", "Clean", "DCH", "LDH", "LDH", "IH", "Clean", "LDH", "Clean",
  // 111-120
  "Clean", "LDH", "Clean", "LDH", "IH", "Clean", "Clean", "Clean", "Clean", "Clean",
  // 121-130
  "LDH", "Clean", "LDH", "Clean", "LFH", "Clean", "Clean", "Clean", "Clean", "IH",
  // 131-140
  "IH", "Clean", "LFH", "ESH", "Clean", "IH", "Clean", "Clean", "PCH", "Clean",
  // 141-150
  "PCH", "DCH", "LFH", "IH", "LDH", "LDH", "IH", "LFH", "LFH", "DCH",
];

const notesByLabel = {
  Clean: "No hallucination detected.",
  DCH: "Does not handle the required input type or format.",
  SAH: "Accesses the structure with an invalid index or operation.",
  IH: "Uses a missing or mismatched local identifier.",
  ESH: "Uses an unavailable or unimported library reference.",
  PCH: "Resource-intensive approach does not meet scalability requirements.",
  CBH: "Does not safely handle an execution or recursion boundary.",
  LDH: "Partially meets the requirement but misses an edge case or detail.",
  LFH: "Core logic does not implement the requested behavior.",
};

if (labels.length !== 150) {
  throw new Error(`Expected 150 labels, found ${labels.length}.`);
}

const csvText = await fs.readFile(inputPath, "utf8");
const workbook = await Workbook.fromCSV(csvText, { sheetName: "Audit" });
const sheet = workbook.worksheets.getItem("Audit");
const sourcePreview = await workbook.render({
  sheetName: "Audit",
  range: "A1:O16",
  scale: 1,
  format: "png",
});

await fs.mkdir(outputDir, { recursive: true });
await fs.writeFile(path.join(outputDir, "source_preview.png"), new Uint8Array(await sourcePreview.arrayBuffer()));

const header = sheet.getRange("A1:O1").values[0];
const labelColumn = header.indexOf("human_label");
const notesColumn = header.indexOf("human_notes");
if (labelColumn < 0 || notesColumn < 0) {
  throw new Error("Could not find the human_label and human_notes columns.");
}

sheet.getRangeByIndexes(1, labelColumn, labels.length, 1).values = labels.map((label) => [label]);
sheet.getRangeByIndexes(1, notesColumn, labels.length, 1).values = labels.map((label) => [notesByLabel[label]]);
sheet.getRange("F1:F151").format.columnWidth = 16;
sheet.getRange("G1:G151").format.columnWidth = 62;
workbook.recalculate();

const check = await workbook.inspect({
  kind: "table",
  range: "Audit!A1:O8",
  include: "values,formulas",
  tableMaxRows: 8,
  tableMaxCols: 15,
});
console.log(check.ndjson);

const labelCheck = await workbook.inspect({
  kind: "table",
  range: "Audit!F2:G151",
  include: "values",
  tableMaxRows: 155,
  tableMaxCols: 2,
});
console.log(labelCheck.ndjson);

const errors = await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!",
  options: { useRegex: true, maxResults: 300 },
  summary: "final formula error scan",
});
console.log(errors.ndjson);

const labeledPreview = await workbook.render({
  sheetName: "Audit",
  range: "A1:O16",
  scale: 1,
  format: "png",
});
await fs.writeFile(path.join(outputDir, "labeled_preview.png"), new Uint8Array(await labeledPreview.arrayBuffer()));

const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(outputPath);
const savedFile = await FileBlob.load(outputPath);
const savedWorkbook = await SpreadsheetFile.importXlsx(savedFile);
const savedCheck = await savedWorkbook.inspect({
  kind: "table",
  range: "Audit!F2:G151",
  include: "values",
  tableMaxRows: 155,
  tableMaxCols: 2,
});
const savedValues = JSON.parse(savedCheck.ndjson).values;
if (savedValues.length !== labels.length || savedValues.some((row, index) => row[0] !== labels[index] || row[1] !== notesByLabel[labels[index]])) {
  throw new Error("Saved workbook labels did not match the reviewed labels.");
}
console.log(JSON.stringify({ outputPath, labelCount: labels.length, savedWorkbookVerified: true }));
