## Source Register

This project uses the official FY 2025–26 annual reports of three NSE-listed Indian IT companies.

| # | Company | NSE Symbol | Annual Report | Financial Year | Download Date |
|---|---|---|---|---|---|
| 1 | Tata Consultancy Services | TCS | TCS Integrated Annual Report 2025–26 | FY 2025–26 | 30-Nov-2026 |
| 2 | Infosys | INFY | Infosys Integrated Annual Report 2025–26 | FY 2025–26 | 30-Nov-2026 |
| 3 | HCL Technologies | HCLTECH | HCLTech Annual Report 2025–26 | FY 2025–26 | 30-Nov-2026 |

### Official Report Links

- **TCS:** https://www.tcs.com/content/dam/tcs/investor-relations/financial-statements/2025-26/ar/annual-report-2025-2026.pdf
- **Infosys:** https://www.infosys.com/investors/reports-filings/annual-report/annual/documents/infosys-ar-26.pdf
- **HCLTech:** https://www.hcltech.com/hcl-annual-report-2026/pdfs/Annual-Report-2025-26.pdf

## Report Details

The PDFs are not committed to this repository due to their size (approximately 47 MB). Download them into `data/raw/` using these filenames:

- `tcs_ar_fy26.pdf`
- `infosys_ar_fy26.pdf`
- `hcltech_ar_fy26.pdf`

| Company | File Size | Pages | Text Extraction |
|---|---:|---:|---|
| TCS | 22.1 MB | 360 | Text-based |
| Infosys | 8.9 MB | 383 | Text-based |
| HCLTech | 16.0 MB | 462 | Text-based |
| **Total** | **47.0 MB** | **1,205** | **Text-based** |

## Data and Comparison Methodology

- All three reports cover FY 2025–26 (1 April 2025 – 31 March 2026).
- The reports include the Board's Report, Management Discussion and Analysis, BRSR, and standalone and consolidated financial statements.
- Consolidated financial figures are used for comparison unless stated otherwise.
- Financial values are standardized to a common unit, preferably ₹ crore, wherever applicable.
- PyMuPDF is used for text extraction; no OCR is required.
- Extracted data retains company, report, financial year, unit, and page-number metadata.
- Repeated financial figures are checked against the report, and the verified source page is used for citation.
>>>>>>> 8bc1aa2 (Update README with source register and methodology)
