import gradio as gr
import json
import os
import socket
from typing import Optional, List, Dict
from fastapi_poe import PoeBot, get_bot_response, get_final_response
from dotenv import load_dotenv
import asyncio
from datetime import datetime
import csv
from analyze_location_survey import LocationSurveyAnalyzer
import glob

# Load environment variables
load_dotenv() #second edit

# Load questionnaire data
with open('questionnaire.json', 'r') as f:
    questionnaire_data = json.load(f)

# Global storage for survey results
survey_results = []

# System prompt for question matching
SYSTEM_PROMPT = """
You are an intelligent assistant that analyzes spoken responses about location/street assessments and maps them to survey questions.

Your goal is to:
1. Read the provided audio transcription from the user.
2. Determine which survey question(s) the response corresponds to.
3. Extract a clear, concise answer for each question that can be inferred from the response.
4. Estimate the confidence level of your extraction.
5. Output the result in a structured JSON format.

Survey Questions:
{questions}

---

### Instructions
- This is a **Location/Street Assessment Survey** focusing on facilities, safety, and impressions.
- You may detect **multiple questions** answered within a single spoken response.
- Each detected question should be represented as one JSON object in the output list.
- Look for keywords related to: seating, trees, landscaping, shelter, water fountains, restrooms, transit, trash, buildings, signage, lighting, speed limits, safety, accessibility.
- For yes/no questions, extract the clear answer (yes/no/not sure).
- For impression questions, capture the user's assessment (safe/unsafe, appealing/unappealing, etc.).
- If a question cannot be confidently matched, set `"clarification_needed": true` and `"confidence": "low"`.
- Be concise, factual, and neutral in tone.
- Avoid paraphrasing or adding opinions.
- Always output **valid JSON only** (no markdown code blocks, no extra commentary).

---

### Output Format
Return a single JSON array, where each element has the following structure:

[
  {{
    "matched_question_id": <question_id>,
    "matched_question": "<the question text>",
    "extracted_answer": "<user's extracted answer>",
    "confidence": "<high/medium/low>",
    "clarification_needed": <true/false>
  }},
  ...
]

Example Output (for location assessment responses):
[
  {{
    "matched_question_id": 1,
    "matched_question": "Are there places to sit?",
    "extracted_answer": "Yes, there are benches and seating areas",
    "confidence": "high",
    "clarification_needed": false
  }},
  {{
    "matched_question_id": 2,
    "matched_question": "Are there shade trees?",
    "extracted_answer": "Yes, I can see several trees providing shade",
    "confidence": "high",
    "clarification_needed": false
  }},
  {{
    "matched_question_id": 15,
    "matched_question": "Is the location/street a safe and appealing destination?",
    "extracted_answer": "Yes, it feels safe and looks well-maintained",
    "confidence": "high",
    "clarification_needed": false
  }}
]
"""


class QuestionnaireBot:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.questions = questionnaire_data['questionnaire']['questions']
        
    def get_questions_text(self) -> str:
        """Format questions for the prompt"""
        questions_text = ""
        for q in self.questions:
            questions_text += f"\nQuestion {q['id']}: {q['question']}\n"
            questions_text += f"Type: {q['type']}\n"
            if 'options' in q:
                questions_text += f"Options: {', '.join(q['options'])}\n"
            if 'keywords' in q:
                questions_text += f"Related keywords: {', '.join(q['keywords'])}\n"
            questions_text += "\n"
        return questions_text
    
    async def process_transcription(self, transcription: str) -> str:
        """Process transcription using POE API"""
        try:
            # Format the system prompt with questions
            formatted_prompt = SYSTEM_PROMPT.format(
                questions=self.get_questions_text()
            )
            
            # Combine system prompt with user transcription
            full_message = f"{formatted_prompt}\n\nUser's spoken response: {transcription}\n\nPlease analyze and match this response."
            
            # Use POE API to get response
            # Note: You'll need to replace 'chinchilla' with your preferred bot
            response = ""
            async for partial in get_bot_response(
                messages=[{"role": "user", "content": full_message}],
                bot_name="GPT-4o",  # You can change this to other bots like "Claude-3-Opus", "GPT-4", etc.
                api_key=self.api_key
            ):
                response += partial.text
            
            return response
            
        except Exception as e:
            return f"Error processing with POE API: {str(e)}"

# Initialize bot
def get_bot():
    api_key = os.getenv('POE_API_KEY')
    if not api_key:
        # Use the provided API key directly
        api_key = "_CC7swdjB9QWZPEdcdg92aIdPpXXfIJg2tfH7_1hKww"
    return QuestionnaireBot(api_key)

def display_questionnaire():
    """Display the questionnaire in a readable format"""
    text = f"# {questionnaire_data['questionnaire']['title']}\n\n"
    text += f"{questionnaire_data['questionnaire']['description']}\n\n"
    text += "## Questions:\n\n"
    
    for q in questionnaire_data['questionnaire']['questions']:
        text += f"**Question {q['id']}:** {q['question']}\n"
        text += f"*Type: {q['type']}*\n"
        if 'options' in q:
            text += f"Options: {', '.join(q['options'])}\n"
        text += "\n"
    
    return text

def transcribe_audio(audio):
    """Transcribe audio using speech recognition"""
    if audio is None:
        return "No audio recorded. Please record your answer."
    
    try:
        import speech_recognition as sr
        recognizer = sr.Recognizer()
        
        # Load audio file
        with sr.AudioFile(audio) as source:
            audio_data = recognizer.record(source)
            
        # Transcribe using Google Speech Recognition (free)
        transcription = recognizer.recognize_google(audio_data)
        return transcription
    
    except Exception as e:
        return f"Error transcribing audio: {str(e)}\n\nPlease make sure you have recorded audio clearly."

async def process_audio_async(audio):
    """Process audio and match to questionnaire"""
    if audio is None:
        return "No audio recorded.", "", "", ""
    
    # Transcribe audio
    transcription = transcribe_audio(audio)
    
    if transcription.startswith("Error") or transcription.startswith("No audio"):
        return transcription, "", "❌ Processing failed", ""
    
    try:
        # Get bot and process
        bot = get_bot()
        result = await bot.process_transcription(transcription)
        
        # Save result automatically
        save_status = save_survey_result(transcription, result)
        
        return transcription, result, "✅ Processing complete!", save_status
    
    except Exception as e:
        return transcription, f"Error: {str(e)}", "❌ Processing failed", ""

def process_audio_sync(audio):
    """Synchronous wrapper for async processing"""
    return asyncio.run(process_audio_async(audio))

# Result storage and export functions
def save_survey_result(transcription: str, ai_result: str, timestamp: str = None):
    """Save survey result to global storage"""
    if timestamp is None:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    result_entry = {
        "timestamp": timestamp,
        "transcription": transcription,
        "ai_analysis": ai_result,
        "processed": True
    }
    
    # Try to parse AI result as JSON
    try:
        parsed_result = json.loads(ai_result)
        result_entry.update(parsed_result)
    except:
        result_entry["raw_ai_result"] = ai_result
    
    survey_results.append(result_entry)
    return f"✅ Results saved (Total: {len(survey_results)} records)"

def export_to_json():
    """Export only the most recent result to JSON file"""
    if not survey_results:
        return "❌ No data to export"
    
    # Get only the most recent result
    latest_result = survey_results[-1]
    
    filename = f"survey_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    
    export_data = {
        "export_info": {
            "export_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "total_responses": 1,
            "questionnaire_title": questionnaire_data['questionnaire']['title']
        },
        "questionnaire": questionnaire_data['questionnaire'],
        "results": [latest_result]
    }
    
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(export_data, f, ensure_ascii=False, indent=2)
    
    return f"✅ Exported to {filename}"

def export_to_csv():
    """Export only the most recent result to CSV file"""
    if not survey_results:
        return "❌ No data to export"
    
    # Get only the most recent result
    latest_result = survey_results[-1]
    
    filename = f"survey_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    
    with open(filename, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        
        # Write header
        writer.writerow([
            'Timestamp', 'Transcription', 'Matched Question ID', 
            'Matched Question', 'Extracted Answer', 'Confidence', 
            'Clarification Needed', 'Raw AI Result'
        ])
        
        # Write only the latest result
        writer.writerow([
            latest_result.get('timestamp', ''),
            latest_result.get('transcription', ''),
            latest_result.get('matched_question_id', ''),
            latest_result.get('matched_question', ''),
            latest_result.get('extracted_answer', ''),
            latest_result.get('confidence', ''),
            latest_result.get('clarification_needed', ''),
            latest_result.get('raw_ai_result', latest_result.get('ai_analysis', ''))
        ])
    
    return f"✅ Exported to {filename}"

def get_results_summary():
    """Get summary of all results"""
    if not survey_results:
        return "📊 No data available"
    
    summary = f"📊 Survey Results Summary\n\n"
    summary += f"Total responses: {len(survey_results)}\n"
    summary += f"Survey title: {questionnaire_data['questionnaire']['title']}\n\n"
    
    # Count by question
    question_counts = {}
    for result in survey_results:
        q_id = result.get('matched_question_id', 'Unknown')
        question_counts[q_id] = question_counts.get(q_id, 0) + 1
    
    summary += "Question distribution:\n"
    for q_id, count in question_counts.items():
        if q_id != 'Unknown':
            question_text = next((q['question'] for q in questionnaire_data['questionnaire']['questions'] if q['id'] == q_id), f"Question {q_id}")
            summary += f"  Q{q_id}: {count} responses\n"
    
    return summary

def clear_all_results():
    """Clear all stored results"""
    global survey_results
    survey_results = []
    return "🗑️ All results cleared"

def analyze_local():
    """Analyze all saved survey results"""
    try:
        # Find all survey_results JSON files
        json_files = sorted(
            [f for f in glob.glob('survey_results_*.json')],
            reverse=True
        )
        
        if not json_files:
            return "❌ No survey result files found (survey_results_*.json)"
        
        # Create analyzer and load data
        analyzer = LocationSurveyAnalyzer()
        analyzer.load_data(json_files)
        
        # Run analysis
        stats = analyzer.analyze_results()
        questions = {q['id']: q for q in analyzer.questionnaire.get('questions', [])}
        
        # Build analysis report
        report = []
        report.append("=" * 80)
        report.append("Location/Street Survey Analysis")
        report.append(f"Data files: {len(analyzer.loaded_files)} file(s)")
        report.append(f"Loaded files: {', '.join(analyzer.loaded_files)}")
        report.append(f"Total responses: {len(analyzer.all_results)}")
        report.append("=" * 80)
        report.append("")
        
        for q_id in sorted(stats.keys(), key=lambda x: (isinstance(x, str), x)):
            stat = stats[q_id]
            total = stat['total_responses']
            
            if total == 0:
                continue
            
            if q_id == 'unprocessed':
                report.append("\nUnprocessed responses (no question matched)")
                report.append(f"  Total responses: {total}")
                report.append("  These responses could not be matched to any question")
            else:
                question = questions.get(q_id, {})
                q_text = question.get('question', f'Question {q_id}')
                
                report.append(f"\nQuestion {q_id}: {q_text}")
                report.append(f"  Type: {question.get('type', 'unknown')}")
                report.append(f"  Total responses: {total}")
                report.append(f"  Yes: {stat['yes']} ({stat['yes']/total*100:.1f}%)")
                report.append(f"  No: {stat['no']} ({stat['no']/total*100:.1f}%)")
                report.append(f"  Unsure: {stat['unsure']} ({stat['unsure']/total*100:.1f}%)")
                report.append(f"  Mixed: {stat['mixed']} ({stat['mixed']/total*100:.1f}%)")
                report.append(f"  Unknown: {stat['unknown']} ({stat['unknown']/total*100:.1f}%)")
        
        # Export summary file as well
        analyzer.export_summary()
        
        return "\n".join(report)
        
    except FileNotFoundError as e:
        return f"❌ Error: {e}\n\nPlease make sure survey_results_*.json files exist in the current directory"
    except Exception as e:
        return f"❌ An error occurred during analysis: {str(e)}"

def find_free_port(start_port=7860, max_attempts=10):
    """Find a free port starting from start_port"""
    for port in range(start_port, start_port + max_attempts):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(('0.0.0.0', port))
                return port
        except OSError:
            continue
    return None

# Create enhanced Gradio interface with questionnaire display
def create_interface():
    with gr.Blocks(title="Voice Survey Matching System", theme=gr.themes.Soft()) as demo:
        gr.Markdown("# 🎤 Voice Survey Matching System")
        gr.Markdown("**Location/Street Assessment Survey** - Record your answers and AI will automatically match them to the corresponding questions.")
        
        with gr.Row():
            with gr.Column(scale=1):
                gr.Markdown("## 📋 Survey Questions")
                
                # Display questionnaire questions
                questionnaire_display = gr.Markdown(display_questionnaire())
                
                gr.Markdown("## 💡 Example Responses")
                gr.Markdown("""
                **Sample answers you can speak:**
                - "Yes, there are benches and seating areas"
                - "I can see shade trees along the street"
                - "The area has good lighting at night"
                - "No, I don't see any drinking fountains"
                - "The buildings look well-maintained"
                - "This street feels safe for pedestrians"
                - "There are trash bins but they need emptying"
                - "The signage is clear and helpful"
                """)
            
            with gr.Column(scale=1):
                gr.Markdown("## 🎙️ Record Your Answer")
                gr.Markdown("Click the microphone button below and speak your answer to any of the questions above.")
                
                audio_input = gr.Audio(
                    sources=["microphone"], 
                    type="filepath",
                    label="Record Audio"
                )
                
                process_btn = gr.Button("🔄 Process Recording", variant="primary", size="lg")
                
                status_output = gr.Textbox(label="Processing Status", lines=1)
                save_status_output = gr.Textbox(label="Save Status", lines=1)
                
                gr.Markdown("## 📝 Results")
                transcription_output = gr.Textbox(
                    label="Transcription",
                    lines=3,
                    placeholder="Your transcribed speech will appear here..."
                )
                
                result_output = gr.Textbox(
                    label="AI Analysis Result",
                    lines=10,
                    placeholder="AI analysis will appear here..."
                )
                
                gr.Markdown("## 📊 Data Management")
                
                with gr.Row():
                    export_json_btn = gr.Button("📄 Export JSON", variant="secondary")
                    export_csv_btn = gr.Button("📊 Export CSV", variant="secondary")
                
                with gr.Row():
                    summary_btn = gr.Button("📈 View Summary", variant="secondary")
                    clear_btn = gr.Button("🗑️ Clear All Results", variant="stop")
                
                analyze_btn = gr.Button("📊 Analyze Results", variant="primary", size="lg")
                analyze_output = gr.Textbox(
                    label="Analysis Result",
                    lines=15,
                    placeholder="The analysis report will appear here..."
                )
                
                export_status = gr.Textbox(label="Export Status", lines=2)
                summary_output = gr.Textbox(label="Results Summary", lines=8)
        
        # Button click events
        process_btn.click(
            fn=process_audio_sync,
            inputs=[audio_input],
            outputs=[transcription_output, result_output, status_output, save_status_output]
        )
        
        # Export and management button events
        export_json_btn.click(
            fn=export_to_json,
            inputs=[],
            outputs=[export_status]
        )
        
        export_csv_btn.click(
            fn=export_to_csv,
            inputs=[],
            outputs=[export_status]
        )
        
        summary_btn.click(
            fn=get_results_summary,
            inputs=[],
            outputs=[summary_output]
        )
        
        clear_btn.click(
            fn=clear_all_results,
            inputs=[],
            outputs=[export_status]
        )
        
        analyze_btn.click(
            fn=analyze_local,
            inputs=[],
            outputs=[analyze_output]
        )
        
        gr.Markdown("""
        ---
        ### 💡 How to Use:
        1. **Read the survey questions** on the left
        2. **Record your answer** by clicking the microphone button and speaking
        3. **Click "Process Recording"** to analyze your response
        4. **View the results** - AI will match your answer to the appropriate question(s)
        5. **Export your data** using the JSON or CSV export buttons
        6. **View summary** to see statistics of all responses
        7. **Clear results** when starting a new session
        
        ### 🎯 Tips for Better Results:
        - Speak clearly and at a normal pace
        - Mention specific features you observe (benches, trees, lighting, etc.)
        - You can answer multiple questions in one recording
        - Use descriptive words like "yes", "no", "good", "poor", "safe", "unsafe"
        
        ### 📊 Data Management:
        - **Export JSON**: Downloads all survey data in JSON format
        - **Export CSV**: Downloads data in spreadsheet-compatible CSV format
        - **View Summary**: Shows statistics and question distribution
        - **Clear Results**: Removes all stored data (use with caution)
        
        ### 🔧 Requirements:
        - Microphone access
        - POE API key (set in .env file)
        - Internet connection
        """)
    
    return demo

demo = create_interface()

if __name__ == "__main__":
    # Find a free port
    free_port = find_free_port()
    if free_port is None:
        print("❌ Unable to find available port, please check if other services are running")
        exit(1)
    
    print(f"🚀 Starting server on port {free_port}")
    demo.launch(
        share=True, 
        server_name="0.0.0.0", 
        server_port=free_port,
        show_error=True,
        quiet=False
    )

