#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Location/Street Assessment Survey analysis utilities.
Parses and summarizes responses captured from the voice survey workflow.
"""

import json
import os
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path


class LocationSurveyAnalyzer:
    def __init__(self, json_files=None):
        """Initialize analyzer"""
        self.json_files = json_files if json_files else []
        self.questionnaire = None
        self.all_results = []
        self.loaded_files = []
        
    def load_data(self, json_files=None):
        """Load JSON data files (single file or list of files)"""
        if json_files:
            self.json_files = json_files if isinstance(json_files, list) else [json_files]
        elif not self.json_files:
            # Automatically find all survey_results files
            json_files = sorted(
                [f for f in os.listdir('.') if f.startswith('survey_results_') and f.endswith('.json')],
                reverse=True
            )
            if json_files:
                self.json_files = json_files
            else:
                raise FileNotFoundError("No survey_results JSON files found")
        
        # Load all specified files
        for json_file in self.json_files:
            try:
                with open(json_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    
                # Get questionnaire info from first file (assuming all files have same questionnaire)
                if self.questionnaire is None:
                    self.questionnaire = data.get('questionnaire', {})
                
                # Collect all results
                results = data.get('results', [])
                for result in results:
                    result['source_file'] = json_file
                
                self.all_results.extend(results)
                self.loaded_files.append(json_file)
                
            except Exception as e:
                print(f"Warning: Failed to load {json_file}: {e}")
        
        if not self.all_results:
            raise FileNotFoundError("No data found in specified files")
        
    def parse_ai_analysis(self, ai_analysis_str):
        """Parse the AI analysis string (which may include markdown code fences)"""
        if not ai_analysis_str:
            return []
        
        # Try to extract JSON from ```json ``` blocks
        json_match = re.search(r'```json\s*(\[.*?\])\s*```', ai_analysis_str, re.DOTALL)
        if json_match:
            ai_analysis_str = json_match.group(1)
        
        # Try to extract JSON from generic ``` ``` blocks
        json_match = re.search(r'```\s*(\[.*?\])\s*```', ai_analysis_str, re.DOTALL)
        if json_match:
            ai_analysis_str = json_match.group(1)
        
        try:
            return json.loads(ai_analysis_str)
        except json.JSONDecodeError:
            # Return an empty list if parsing fails
            return []
    
    def extract_answer_type(self, answer_text):
        """Derive the answer category (yes/no/unsure/mixed/unknown) from the response text"""
        if not answer_text:
            return 'unknown'
        
        answer_lower = answer_text.lower()
        
        # Detect negative cues
        if any(word in answer_lower for word in ['no', 'not', 'nope', 'none', 'doesn\'t', 'don\'t']):
            if any(word in answer_lower for word in ['yes', 'ok', 'good', 'well']):
                return 'mixed'
            return 'no'
        
        # Detect positive cues
        if any(word in answer_lower for word in ['yes', 'has', 'have', 'there is', 'there are']):
            return 'yes'
        
        # Detect uncertainty
        if any(word in answer_lower for word in ['unsure', 'uncertain', 'not sure', 'maybe', 'perhaps']):
            return 'unsure'
        
        return 'unknown'
    
    def analyze_results(self):
        """Analyze all results"""
        question_stats = defaultdict(lambda: {
            'total_responses': 0,
            'yes': 0,
            'no': 0,
            'unsure': 0,
            'mixed': 0,
            'unknown': 0,
            'details': []
        })
        
        # Track unparsed or unmatched responses
        unprocessed_responses = []
        
        for result in self.all_results:
            ai_analysis = result.get('ai_analysis', '')
            parsed_analysis = self.parse_ai_analysis(ai_analysis)
            
            # If no valid matches, track as unprocessed
            if not parsed_analysis or not any(match.get('matched_question_id') for match in parsed_analysis if match):
                unprocessed_responses.append({
                    'timestamp': result.get('timestamp', ''),
                    'transcription': result.get('transcription', ''),
                    'ai_analysis': ai_analysis
                })
            
            for match in parsed_analysis:
                q_id = match.get('matched_question_id')
                if q_id is None:
                    # Track responses that needed clarification or couldn't be matched
                    unprocessed_responses.append({
                        'timestamp': result.get('timestamp', ''),
                        'transcription': result.get('transcription', ''),
                        'answer': match.get('extracted_answer', 'Unknown'),
                        'confidence': match.get('confidence', 'low'),
                        'clarification_needed': match.get('clarification_needed', True)
                    })
                    continue
                
                question_stats[q_id]['total_responses'] += 1
                
                answer_text = match.get('extracted_answer', '')
                answer_type = self.extract_answer_type(answer_text)
                question_stats[q_id][answer_type] += 1
                
                # Save detailed information
                question_stats[q_id]['details'].append({
                    'timestamp': result.get('timestamp', ''),
                    'answer': answer_text,
                    'answer_type': answer_type,
                    'confidence': match.get('confidence', 'unknown'),
                    'transcription': result.get('transcription', '')
                })
        
        # Add unprocessed responses to the stats as a special category
        question_stats['unprocessed'] = {
            'total_responses': len(unprocessed_responses),
            'yes': 0,
            'no': 0,
            'unsure': 0,
            'mixed': 0,
            'unknown': len(unprocessed_responses),
            'details': unprocessed_responses
        }
        
        return dict(question_stats)
    
    def print_statistics(self):
        """Print statistical results"""
        print("=" * 80)
        print("Location/Street Assessment Survey Results")
        print(f"Data Files: {len(self.loaded_files)} file(s)")
        print(f"Loaded Files: {', '.join(self.loaded_files)}")
        print(f"Total Responses: {len(self.all_results)}")
        print("=" * 80)
        print()
        
        stats = self.analyze_results()
        questions = {q['id']: q for q in self.questionnaire.get('questions', [])}
        
        for q_id in sorted(stats.keys(), key=lambda x: (isinstance(x, str), x)):
            question = questions.get(q_id, {})
            q_text = question.get('question', f'Question {q_id}')
            stat = stats[q_id]
            
            total = stat['total_responses']
            if total == 0:
                continue
            
            # Special handling for unprocessed responses
            if q_id == 'unprocessed':
                print(f"\nUnprocessed Responses (No Question Matched)")
                print(f"  Total Responses: {total}")
                print(f"  These responses could not be matched to any question")
                if stat['details']:
                    print("  Unmatched Responses:")
                    for detail in stat['details'][:3]:  # Only show first 3
                        transcription = detail.get('transcription', 'N/A')
                        if len(transcription) > 50:
                            transcription = transcription[:50] + "..."
                        print(f"    - [{detail.get('confidence', 'low')}] \"{transcription}\"")
                    if len(stat['details']) > 3:
                        print(f"    ... {len(stat['details'])-3} more unmatched responses")
            else:
                print(f"\nQuestion {q_id}: {q_text}")
                print(f"  Type: {question.get('type', 'unknown')}")
                print(f"  Total Responses: {total}")
                print(f"  Yes: {stat['yes']} ({stat['yes']/total*100:.1f}%)")
                print(f"  No: {stat['no']} ({stat['no']/total*100:.1f}%)")
                print(f"  Unsure: {stat['unsure']} ({stat['unsure']/total*100:.1f}%)")
                print(f"  Mixed: {stat['mixed']} ({stat['mixed']/total*100:.1f}%)")
                print(f"  Unknown: {stat['unknown']} ({stat['unknown']/total*100:.1f}%)")
                
                # Show detailed responses
                if stat['details']:
                    print("  Detailed Responses:")
                    for detail in stat['details'][:3]:  # Only show first 3
                        print(f"    - [{detail['confidence']}] {detail['answer']}")
                    if len(stat['details']) > 3:
                        print(f"    ... {len(stat['details'])-3} more responses")
    
    def export_summary(self, output_file=None):
        """Export statistical summary to file"""
        if not output_file:
            output_file = 'location_survey_summary.txt'
        
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write("=" * 80 + "\n")
            f.write("Location/Street Assessment Survey Results\n")
            f.write(f"Data Files: {len(self.loaded_files)} file(s)\n")
            f.write(f"Loaded Files: {', '.join(self.loaded_files)}\n")
            f.write(f"Total Responses: {len(self.all_results)}\n")
            f.write("=" * 80 + "\n\n")
            
            stats = self.analyze_results()
            questions = {q['id']: q for q in self.questionnaire.get('questions', [])}
            
            for q_id in sorted(stats.keys(), key=lambda x: (isinstance(x, str), x)):
                stat = stats[q_id]
                total = stat['total_responses']
                
                if total == 0:
                    continue
                
                if q_id == 'unprocessed':
                    f.write(f"\nUnprocessed Responses (No Question Matched)\n")
                    f.write(f"  Total Responses: {total}\n")
                    f.write(f"  These responses could not be matched to any question\n")
                else:
                    question = questions.get(q_id, {})
                    q_text = question.get('question', f'Question {q_id}')
                    
                    f.write(f"\nQuestion {q_id}: {q_text}\n")
                    f.write(f"  Type: {question.get('type', 'unknown')}\n")
                    f.write(f"  Total Responses: {total}\n")
                    f.write(f"  Yes: {stat['yes']} ({stat['yes']/total*100:.1f}%)\n")
                    f.write(f"  No: {stat['no']} ({stat['no']/total*100:.1f}%)\n")
                    f.write(f"  Unsure: {stat['unsure']} ({stat['unsure']/total*100:.1f}%)\n")
                    f.write(f"  Mixed: {stat['mixed']} ({stat['mixed']/total*100:.1f}%)\n")
                    f.write(f"  Unknown: {stat['unknown']} ({stat['unknown']/total*100:.1f}%)\n")
        
        print(f"\nSummary saved to: {output_file}")


def main():
    """Main function"""
    import sys
    import glob
    
    analyzer = LocationSurveyAnalyzer()
    
    try:
        # Check if files are specified as command line arguments
        if len(sys.argv) > 1:
            # Support glob patterns and file lists
            files = []
            for arg in sys.argv[1:]:
                # Check if it's a glob pattern
                if '*' in arg or '?' in arg:
                    files.extend(glob.glob(arg))
                else:
                    files.append(arg)
            
            if files:
                analyzer.load_data(files)
            else:
                raise FileNotFoundError("No files found matching the specified pattern")
        else:
            # Try to load all survey_results files
            analyzer.load_data()
        
        # Print statistical results
        analyzer.print_statistics()
        
        # Export summary
        analyzer.export_summary()
        
    except FileNotFoundError as e:
        print(f"Error: {e}")
        print("\nUsage: python analyze_location_survey.py [file1] [file2] ... [glob_pattern]")
        print("Example: python analyze_location_survey.py survey_results_*.json")
    except Exception as e:
        print(f"Error occurred: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()

