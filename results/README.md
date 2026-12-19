# Results

`python -m sales_outreach.evaluate` runs every sample account through the workflow and writes two files here:

- `report-<timestamp>.md`: gate accuracy, whether the model agreed with the rules, failed checks and flagged claims
- `run-<timestamp>.json`: the same data in JSON

Run files are ignored by git. Copy a report you want to keep to `results/sample-report.md` and commit it.
