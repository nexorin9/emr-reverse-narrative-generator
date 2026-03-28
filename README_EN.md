# EMR Reverse Narrative Generator

Rewrites complete narratives from the outcome of discharge medical records in reverse, comparing them with the original forward narratives and marking overlooked clues that emerge during reverse narration but were not annotated in forward narration.

## Features

- **CLI Batch Analysis**: Supports batch import of medical records from CSV/JSON files, with progress bars and colored output
- **Web Real-time Query**: FastAPI-based RESTful API service, supporting single and batch analysis
- **Timeline Construction**: Automatically parses medical record events (admission, diagnosis, tests, orders, nursing, etc.) and builds standardized time sequences
- **Reverse Narrative Generation**: LLM-based counterfactual narrative generation from outcomes, with customizable Prompt templates
- **Diff Analysis Engine**: Intelligently compares forward/reverse narratives, identifies and categorizes overlooked clues (medication, test, symptom, etc.)
- **Confidence Scoring**: Quantifies confidence levels for overlooked clues (high/medium/low), with color coding
- **Multi-format Export**: Supports JSON/HTML/Markdown report export
- **Performance Optimization**: LRU cache mechanism to avoid duplicate analysis, with batch processing progress tracking
- **Mock Mode**: Experience full functionality without API Key (using simulated data)

## Tech Stack

- Python 3.10+
- LangChain + OpenAI GPT (supports custom base_url for proxy)
- FastAPI + Uvicorn
- Pydantic (data validation)
- Vue.js 3 + Element Plus (frontend interface)
- pytest (unit tests + integration tests)

## Installation

### Requirements

- Python 3.10 or higher
- OpenAI API Key (if using real LLM capabilities)

### Installation Steps

```bash
# Clone the project
git clone <repository-url>
cd emr-reverse-narrative-generator

# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt

# Configure environment variables
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY
```

## Quick Start (5-minute guide)

### Method 1: CLI Batch Analysis (Recommended for first try)

```bash
# Quick test with sample data (no API Key required)
python -m src.cli --input data/sample_records.json --output ./reports --format json

# View analysis reports
ls -la reports/
```

**CLI Output Example**:
```
═══════════════════════════════════════════════════════════════
                    EMR Reverse Narrative Analysis Report
═══════════════════════════════════════════════════════════════
Total analyzed: 5 records
Success: 5
Failed: 0
Average confidence: 0.82
═══════════════════════════════════════════════════════════════
```

### Method 2: Web Service

```bash
# Start API service
python -m uvicorn src.api:create_app --reload --host 0.0.0.0 --port 8000

# Access API documentation
# Open http://localhost:8000/docs in browser
```

### Method 3: Python API

```python
from src.analyzer import EMRAnalyzer

# Initialize analyzer (mock mode, no API Key needed)
analyzer = EMRAnalyzer(use_mock=True)

# Analyze medical record
report = analyzer.analyze_medical_record("""
Admission time: 2024-01-15 09:30
Chief complaint: Chest tightness and shortness of breath for 3 days
Present illness: Patient developed chest tightness 3 days ago without obvious cause, accompanied by sweating, nitroglycerin ineffective...
Discharge diagnosis: Acute ST-segment elevation myocardial infarction
Discharge time: 2024-01-22 14:00
Length of stay: 7 days
""")

# Output results
print(f"Reverse narrative: {report.reverse_narrative.text}")
print(f"Number of overlooked clues: {len(report.diff_results.omissions)}")
print(f"Confidence: {report.reverse_narrative.confidence}")
```

## CLI Usage Guide

### Basic Commands

```bash
# Single record analysis (from stdin)
echo "Admission time: 2024-01-15..." | python -m src.cli --text-column text

# Batch analysis from CSV file
python -m src.cli --input data/sample_records.csv --output reports/ --text-column original_text

# Batch analysis from JSON file
python -m src.cli --input data/sample_records.json --output reports/ --format json
```

### Advanced Options

```bash
# Specify API model and parameters
python -m src.cli --input data/sample_records.json --model gpt-4 --temperature 0.3

# Disable cache (reanalyze every time)
python -m src.cli --input data/sample_records.json --no-cache

# Verbose output
python -m src.cli --input data/sample_records.json --verbose

# Quiet mode (only key info)
python -m src.cli --input data/sample_records.json --quiet

# Show performance metrics
python -m src.cli --input data/sample_records.json --show-metrics

# Control cache size
python -m src.cli --input data/sample_records.json --cache-size 200
```

### CLI Output Explanation

```
╔══════════════════════════════════════════════════════════════╗
║           EMR Reverse Narrative Tool v1.0                   ║
╚══════════════════════════════════════════════════════════════╝

Analyzing: [████████████] 5/5 100%  Time: 12.5s  ETA: 0.0s

═══════════════════════════════════════════════════════════════
                    Analysis Summary
═══════════════════════════════════════════════════════════════
  Total analyzed: 5 records
  Success: 5 (100%)
  Failed: 0 (0%)
  Average confidence: 0.82

High confidence overlooked clues (≥0.7):
  ✓ MR20240001 - Missing blood glucose monitoring (Confidence: 0.85)
  ✓ MR20240003 - Missing cardiac enzyme recheck (Confidence: 0.91)

═══════════════════════════════════════════════════════════════
✓ Report saved to: reports/report_20240115_143022.json
✓ Report saved to: reports/report_20240115_143022.csv
```

## API Usage Examples

### Start Service

```bash
python -m uvicorn src.api:create_app --reload --host 0.0.0.0 --port 8000
```

### Health Check

```bash
curl http://localhost:8000/health
```

Response:
```json
{
  "status": "ok",
  "version": "1.0.0",
  "mock_mode": false
}
```

### Single Record Analysis

```bash
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Admission time: 2024-01-15 09:30\nChief complaint: Chest tightness for 3 days\nDischarge diagnosis: Acute myocardial infarction\nDischarge time: 2024-01-22"
  }'
```

### Batch Record Analysis

```bash
curl -X POST http://localhost:8000/analyze/batch \
  -H "Content-Type: application/json" \
  -d '{
    "records": [
      {"text": "Medical record text 1..."},
      {"text": "Medical record text 2..."}
    ]
  }'
```

### Get Historical Reports

```bash
# List all reports
curl http://localhost:8000/reports

# Get specific report
curl http://localhost:8000/report/{report_id}
```

## Web Interface

After starting the web service, access `http://localhost:8000` to enter the interactive web interface:

```
┌─────────────────────────────────────────────────────────────┐
│                EMR Reverse Narrative Analysis               │
├───────────────────────┬─────────────────────────────────────┤
│  Medical Record Input │  Analysis Results                   │
│  ┌─────────────────┐  │  ┌────────────────────────────────┐ │
│  │                  │  │  │ Patient Info Card              │ │
│  │  Enter medical   │  │  │ Admission/discharge time,     │ │
│  │  record text...  │  │  │ diagnosis, department         │ │
│  │                  │  │  ├────────────────────────────────┤ │
│  │                  │  │  │ Timeline View                  │ │
│  │                  │  │  │ Horizontal scroll showing      │ │
│  │                  │  │  │ all clinical events            │ │
│  │                  │  │  ├────────────────────────────────┤ │
│  │                  │  │  │ Reverse Narrative              │ │
│  │                  │  │  │ Complete narrative text        │ │
│  │                  │  │  │ inferred from outcome           │ │
│  └─────────────────┘  │  ├────────────────────────────────┤ │
│                       │  │ Diff Analysis                   │ │
│  [Start Analysis]     │  │ Overlooked clues list           │ │
│  [Clear]              │  │ (high/medium/low分级)           │ │
│                       │  └────────────────────────────────┘ │
└───────────────────────┴─────────────────────────────────────┘
```

**Interface Features**:
- Input medical record text on the left, view analysis results in real-time on the right
- Timeline component supports horizontal scrolling to view all events
- Overlooked clues displayed by confidence level (red=high, yellow=medium, green=low)
- Support expand/collapse for each analysis module

## Output Report Formats

### JSON Format

```json
{
  "report_id": "uuid-string",
  "patient_id": "MR20240001",
  "admission_time": "2024-01-15T09:30:00",
  "discharge_time": "2024-01-22T14:00:00",
  "primary_diagnosis": "Community-acquired pneumonia",
  "timeline": {
    "events": [...],
    "phases": {"admission": [...], "inpatient": [...], "discharge": [...]}
  },
  "reverse_narrative": {
    "text": "Patient admitted for chest tightness for 3 days...",
    "confidence": 0.85,
    "evidence": ["ECG ST-segment elevation on admission", "Elevated cardiac markers"],
    "reasoning": ["Inferred based on discharge diagnosis"]
  },
  "diff_results": {
    "omissions": [
      {
        "category": "Test",
        "description": "Missing blood glucose monitoring",
        "confidence": 0.85,
        "level": "high",
        "location": "During hospitalization",
        "evidence": "Blood glucose monitoring mentioned in reverse narrative"
      }
    ]
  },
  "suggestions": ["Recommend adding blood glucose monitoring records..."],
  "created_at": "2024-01-22T15:30:00"
}
```

### HTML Format

Exported as HTML file with complete CSS styles, can be opened directly in browser, containing:
- Patient info card
- Visualization timeline
- Reverse narrative text
- Overlooked clues analysis (color-coded)
- Comprehensive improvement suggestions

### Markdown Format

```markdown
# EMR Reverse Narrative Analysis Report

## Patient Information
- Patient ID: MR20240001
- Admission time: 2024-01-15 09:30
- Discharge time: 2024-01-22 14:00

## Reverse Narrative
Patient admitted for chest tightness for 3 days...

## Overlooked Clues

| Category | Description | Confidence |
|----------|-------------|------------|
| Test | Missing blood glucose monitoring | High (0.85) |
```

## Project Structure

```
emr-reverse-narrative-generator/
├── src/
│   ├── __init__.py          # Package entry
│   ├── models.py            # Data model definitions
│   ├── parser.py            # Medical record text parser
│   ├── timeline.py          # Timeline builder
│   ├── reverse_narrative.py # Reverse narrative generator
│   ├── diff_engine.py       # Diff analysis engine
│   ├── confidence.py        # Confidence scoring
│   ├── analyzer.py          # Core analyzer (orchestration)
│   ├── prompts.py           # Prompt template system
│   ├── config.py            # Configuration management
│   ├── cache.py             # Cache and performance optimization
│   ├── cli.py               # Command line tool
│   ├── api.py               # FastAPI web service
│   └── exporters/          # Report exporters
│       ├── __init__.py
│       ├── base_exporter.py
│       ├── json_exporter.py
│       ├── html_exporter.py
│       └── markdown_exporter.py
├── tests/
│   ├── test_parser.py       # Parser unit tests
│   ├── test_timeline.py     # Timeline unit tests
│   ├── test_diff_engine.py  # Diff engine unit tests
│   ├── test_confidence.py   # Confidence unit tests
│   ├── test_analyzer.py     # Analyzer unit tests
│   └── test_integration.py  # Integration tests
├── data/
│   ├── sample_records.json  # Sample medical record data
│   ├── sample_records.csv   # Sample CSV format
│   └── README.md           # Data format description
├── web/
│   ├── index.html           # Web interface entry
│   └── src/
│       ├── main.js          # Vue entry
│       ├── api.js           # API calls
│       ├── components/      # Vue components
│       └── assets/          # Static assets
├── README.md
├── requirements.txt
├── pyproject.toml
├── .env.example
└── .gitignore
```

## Use Cases

- **Medical Record Quality Control**: Discover documentation omissions, improve medical record quality
- **Medical Safety**: Identify potential diagnostic and treatment oversights, ensure patient safety
- **Teaching & Training**: Reverse thinking training, develop clinical reasoning skills
- **Research Analysis**: Explore diagnosis and treatment path rationality, optimize clinical workflows
- **Medical Insurance Audit**: Assist in verifying diagnosis and treatment completeness, support appeal material preparation

## FAQ

### Q: Can I use it without an OpenAI API Key?

Yes. The project has a built-in Mock mode that uses simulated data to complete the full analysis process. Set `use_mock=True` when initializing the analyzer.

### Q: How to handle sensitive medical record data?

All analysis is performed locally, and data is not uploaded to external servers. Recommendations:
1. Use `.env` to configure API Key, do not hardcode
2. For production environments, deploy on internal networks
3. Please handle exported reports with confidentiality care

### Q: What medical record formats are supported?

Currently supported:
- Free text format (medical record text with lower structuralization)
- JSON format (containing `original_text` field)
- CSV format (containing text column)

### Q: How to improve analysis accuracy?

1. Provide as complete medical record text as possible (including admission records, discharge summaries)
2. Include clear diagnosis and outcome information
3. GPT-4 performs better than GPT-3.5
4. Adjust temperature parameter (recommended 0.3-0.5)

### Q: How to speed up batch analysis?

1. Use `--cache-size` parameter to increase cache size
2. Do not resubmit the same medical record for analysis
3. GPT-4 is slower but higher quality than GPT-3.5

### Q: How to deploy API service to production?

```bash
# Use gunicorn instead of uvicorn
pip install gunicorn
gunicorn -w 4 -k uvicorn.workers.UvicornWorker src.api:create_app

# Or use Docker containerized deployment
```

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
