# Voice Survey Analysis System

#### Overview
- Provides a Gradio-based interface (`app.py`) for capturing spoken responses and mapping them to survey questions automatically
- Supports the location/street assessment survey (`questionnaire.json`) and the transit-stop version (`app_transit.py`)
- Includes analysis scripts for summarizing `survey_results_*.json` and `transit_survey_results_*.json`

#### Directory Structure
- `app.py`: Voice interface for the location/street assessment survey
- `app_transit.py`: Voice interface for the transit-stop survey
- `analyze_location_survey.py`: Location survey analysis script
- `analyze_transit_survey.py`: Transit survey analysis script
- `questionnaire*.json`: Survey definitions
- `survey_results_*.json` / `transit_survey_results_*.json`: AI processing outputs
- `env_template.txt`: Example environment variable file

#### Environment Requirements
- Python 3.9+
- Recommended virtual environment: `python3 -m venv .venv && source .venv/bin/activate`
- Install dependencies:
  - `pip install -U gradio fastapi-poe python-dotenv speechrecognition`
  - If microphone recording fails, install PortAudio (macOS: `brew install portaudio`)

#### Environment Variables
- Copy `env_template.txt` to `.env`
- Set `POE_API_KEY` (the app falls back to the bundled test key if empty)
- Add proxy-related variables if needed for network access

#### Run the Apps
1. Launch the location survey UI: `python app.py`
   - The server auto-selects an available port and starts the Gradio interface
   - The page provides recording, AI processing, JSON/CSV export, and analysis buttons
2. Launch the transit survey UI: `python app_transit.py`

#### Typical Workflow
- Record audio on the page and click “Process Recording”
- Check the AI match results in the `AI Analysis Result` textbox
- Click “📊 Analyze Results” to run `analyze_location_survey.py` and produce a statistical summary (`location_survey_summary.txt`)
- Use the `Export JSON/CSV` buttons to save the latest record

#### Output Files
- Each processed response is stored as `survey_results_YYYYMMDD_HHMMSS.json`
- Analysis scripts create summary files like `location_survey_summary.txt` or `transit_survey_summary.txt`

#### Direct Script Usage
- Location survey: `python analyze_location_survey.py`
- Transit survey: `python analyze_transit_survey.py`
- Accepts file names or globs, e.g. `python analyze_location_survey.py survey_results_20251110_*.json`

#### FAQ
- If microphone input or speech recognition fails, confirm `SpeechRecognition` and `portaudio` are installed
- If the POE API call fails, verify connectivity and `POE_API_KEY`
- JSON/CSV exports are written to the project root by default
