# SWYNEX Task 2: Colombia Services Trade

Exploratory data analysis of Colombia's annual balanced services trade from 2019 to 2025.

## Results

- [Excel workbook](Colombia_Services_Trade_EDA.xlsx) contains three editable charts, annual calculations and six findings.
- [Analysis report](report.md) explains the trends, patterns and unusual changes.
- [HTML report](report.html) provides a standalone visual view.
- [Annual summary](annual_summary.csv) contains the yearly totals and growth rates.

## Reproduce the analysis

The source is [WTO_Cleaned_Data.csv.gz](WTO_Cleaned_Data.csv.gz). Run Python 3 from this folder.

```bash
python analyze_wto.py --input WTO_Cleaned_Data.csv.gz --output regenerated
```

The script validates the selected annual balanced-services records and reconciles partner and sector totals against World totals. It writes a new report and charts to the output folder. Source values are in USD millions. Report charts use USD billions.

The analysis excludes separate commercial-services and quarterly series to keep comparisons consistent. Balanced values may be estimates and do not establish causation.

[Project explanation draft](linkedin_draft.txt)
