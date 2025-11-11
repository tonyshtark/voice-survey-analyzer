# Survey Result Analyzer Guide

This project ships with two standalone analysis utilities that parse and summarize the answers collected from different questionnaires.

## Files

### 1. `analyze_location_survey.py`
- **Purpose**: Analyze results from the Location/Street Assessment survey
- **Input files**: `survey_results_*.json`
- **Highlights**:
  - Counts the number of Yes/No/Unsure responses per question
  - Computes percentages for each answer type
  - Displays answer details with confidence scores
  - Automatically extracts answer categories

### 2. `analyze_transit_survey.py`
- **Purpose**: Analyze results from the Transit Stop/Station Quality & Safety survey
- **Input files**: `transit_survey_results_*.json`
- **Highlights**:
  - Counts Yes/No/Unsure responses per question
  - Computes percentages for each answer type
  - Displays answer details with confidence scores
  - **Special handling**:
    - Question 5 (Shelter type): counts the occurrences of shelter types (rain/sun/heat/cold/wind)
    - Question 8 (Amenities): aggregates and prints descriptive answers

## Usage

### Basic commands

```bash
# Analyze location/street assessment results
python analyze_location_survey.py

# Analyze transit stop/station results
python analyze_transit_survey.py
```

### Automatic file detection

Both scripts automatically search for the latest exported files:
- `analyze_location_survey.py` → looks for the newest `survey_results_*.json`
- `analyze_transit_survey.py` → looks for the newest `transit_survey_results_*.json`

### Manually specify files

To analyze a specific file, provide it explicitly:

```python
analyzer = LocationSurveyAnalyzer()
analyzer.load_data('survey_results_20251021_153332.json')  # choose the file you need
analyzer.print_statistics()
```

## Output

### Console output

Each script prints detailed statistics, including:

1. **File information**
   - File name
   - Export timestamp
   - Total number of responses

2. **Per-question statistics**
   - Question id and text
   - Question type
   - Total responses
   - Counts and percentages for Yes/No/Unsure/Mixed/Unknown
   - Confidence notes
   - Sample answers

3. **Custom statistics** (only `analyze_transit_survey.py`)
   - Question 5: Shelter type distribution
   - Question 8: Amenity descriptions with timestamps

### File output

Each script exports a text summary:
- `location_survey_summary_YYYYMMDD_HHMMSS.txt`
- `transit_survey_summary_YYYYMMDD_HHMMSS.txt`

These summaries mirror the console output and are suitable for sharing or archiving.

## Metrics

### Answer classification

- **✅ Yes**: explicit positive confirmation
  - Keywords: yes, has, have, there is, there are
- **❌ No**: explicit negative answer
  - Keywords: no, not, nope, none, doesn't, don't
- **❓ Unsure**: uncertain responses
  - Keywords: unsure, uncertain, not sure, maybe, perhaps
- **⚠️ Mixed**: conflicting statements that include both positive and negative cues
- **❔ Unknown**: content that does not match any category

### Confidence levels

- **high**: strong match between response and question
- **medium**: partially confident match
- **low**: weak or uncertain match

## Special Features

### Questionnaire-specific logic

#### Extra handling in `analyze_transit_survey.py`
- **Question 5**: Detects the presence of shelter types and tallies the counts for each category (rain/sun/heat/cold/wind)
- **Question 8**: Collects amenity descriptions and preserves their timestamps

## Error Handling

If no data file is found, the script prints:

```
Error: No survey_results JSON files found
Please make sure survey_results_*.json exists in the current directory
```

## Implementation Notes

### JSON parsing

Both scripts can parse AI outputs wrapped in Markdown code fences:

```json
{
  "ai_analysis": "```json\n[{...}]\n```"
}
```

The analyzer automatically strips the fences and loads the JSON payload.

### Data extraction

Regular expressions and simple NLP heuristics help:
- Map answers to standard categories
- Detect positive/negative keywords
- Recognize multi-select or descriptive answers

## Sample Output

### `analyze_location_survey.py`

```
================================================================================
Location/Street Assessment Survey Results
Data Files: survey_results_20251021_153332.json
Export Time: 2025-10-21 15:33:32
Total Responses: 2
================================================================================

Question 2: Are there shade trees?
  Type: yes-no
  Total Responses: 1
  ✅ Yes: 0 (0.0%)
  ❌ No: 1 (100.0%)
  ❓ Unsure: 0 (0.0%)
  ⚠️ Mixed: 0 (0.0%)
  ❔ Unknown: 0 (0.0%)
  Sample Answers:
    - [high] No, there are no shade trees
```

### `analyze_transit_survey.py`

```
================================================================================
Transit Stop/Station Quality & Safety Survey Results
Data Files: transit_survey_results_20251021_164110.json
Export Time: 2025-10-21 16:41:10
Total Responses: 1
================================================================================

Question 8: The transit stop or station has useful amenities (if yes, describe what they are)
  Type: yes-no-descriptive
  Total Responses: 1
  ✅ Yes: 1 (100.0%)
  Amenities:
    - Yes - the transit stop features beautiful art
```

## Notes

1. Ensure the JSON structure matches the exported format from the Gradio app
2. The scripts default to the most recent result file when multiple exist
3. Summary files are written to the same directory as the scripts

## Dependencies

- Python 3.6+
- Standard library modules: `json`, `os`, `re`, `collections`, `datetime`, `pathlib`

No third-party packages are required for the analyzer scripts.





