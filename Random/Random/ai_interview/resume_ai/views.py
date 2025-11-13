import json
import matplotlib
from requests import session
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import io, base64
import openai
import os
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from .models import Resume, InterviewSession
from .forms import ResumeUploadForm
from .utils import extract_programming_languages, get_adaptive_questions
import pdfplumber, docx
from django.utils import timezone
import time
import re


def show_scorecard(request, session_id=None):
    """Display scorecard with interview performance breakdown - COMPLETELY REWRITTEN"""
    print("🎯 SCORECARD: Starting scorecard generation...")
    print(f"🎯 SCORECARD: URL session_id: {session_id}")
    
    # Get session ID from URL path, query parameter, or session storage (in that order of priority)
    if not session_id:
        session_id = request.GET.get('session_id') or request.session.get('current_interview_session')
    
    if not session_id:
        print("❌ SCORECARD: No session ID found")
        return redirect('upload_resume')
    
    try:
        session = InterviewSession.objects.get(id=session_id)
        print(f"✅ SCORECARD: Found session {session_id}")
    except InterviewSession.DoesNotExist:
        print(f"❌ SCORECARD: Session {session_id} does not exist")
        return redirect('upload_resume')
    
    # Get scorecard data
    if not session.scorecard_data:
        print("❌ SCORECARD: No scorecard data found, redirecting to interview")
        return redirect(f'/interview/?session_id={session_id}')
    
    questions = session.scorecard_data.get('questions', [])
    answers_dict = session.scorecard_data.get('answers', {})
    
    print(f"📊 SCORECARD: Found {len(questions)} questions and {len(answers_dict)} answers")
    
    # Debug: Show what answers we have
    print("   === ANSWER ANALYSIS ===")
    empty_count = 0
    for key, value in answers_dict.items():
        is_empty = not value.strip()
        if is_empty:
            empty_count += 1
        preview = value[:50] + '...' if len(value) > 50 else value
        status = "[EMPTY]" if is_empty else f"[{len(value)} chars]"
        print(f"   Answer {key}: {status} '{preview}'")
    
    print(f"   === SUMMARY: {len(answers_dict) - empty_count} non-empty / {len(answers_dict)} total ===")
    
    if not questions:
        print("❌ SCORECARD: No questions found, redirecting to interview")
        return redirect(f'/interview/?session_id={session_id}')
    
    if not answers_dict:
        print("❌ SCORECARD: No answers found, redirecting to interview")
        return redirect(f'/interview/?session_id={session_id}')
    
    question_details = []
    type_scores = {
        'mcq': [],
        'mcq_pseudocode': [],
        'voice': [],
        'typing': []
    }
    
    print("🔢 SCORECARD: Starting individual question scoring...")
    
    # Score each question individually with comprehensive validation
    for i, question in enumerate(questions):
        question_num = i + 1
        answer_key = f'q{question_num}'
        answer = answers_dict.get(answer_key, '').strip()
        
        print(f"🔍 Processing Q{question_num}: key='{answer_key}', answer_length={len(answer)}")
        print(f"   Question: {question.get('question', 'NO QUESTION TEXT')[:100]}...")
        if answer:
            print(f"   Answer preview: '{answer[:100]}...'")
        else:
            print(f"   Answer: [EMPTY]")
        
        # Determine question type with enhanced debugging
        qtype_raw = question.get('type', 'mcq').strip().lower()
        print(f"   Q{question_num} raw type: '{qtype_raw}'")
        
        if qtype_raw in ['mcq_pseudocode', 'pseudocode']:
            qtype = 'mcq_pseudocode'
        elif 'mcq' in qtype_raw or 'multiple' in qtype_raw:
            qtype = 'mcq'
        elif 'voice' in qtype_raw:
            qtype = 'voice'
        elif 'typing' in qtype_raw or 'text' in qtype_raw:
            qtype = 'typing'
        else:
            qtype = 'mcq'  # fallback
            print(f"   ⚠️ Q{question_num}: Unknown type '{qtype_raw}', using fallback 'mcq'")
        
        # Calculate score for this question with enhanced debugging
        if not answer:
            score = 0
            print(f"   Q{question_num} ({qtype}): No answer - Score: 0%")
        else:
            print(f"   Q{question_num} ({qtype}): Answer found: '{answer[:50]}...'")
            score = calculate_question_score(question, answer, qtype, question_num)
            answer_preview = answer[:30] + '...' if len(answer) > 30 else answer
            print(f"   Q{question_num} ({qtype}): '{answer_preview}' - Score: {score}%")
            
            # Additional validation for voice questions
            if qtype == 'voice' and score > 0:
                print(f"   🚨 ALERT: Voice question Q{question_num} has non-zero score! Answer: '{answer[:100]}'")
        
        # Store question details for debugging
        question_details.append({
            'num': question_num,
            'type': qtype,
            'question': question.get('question', '')[:100] + '...',
            'answer': answer[:50] + '...' if len(answer) > 50 else answer,
            'score': score
        })
        
        # Add to type-specific scores
        type_scores[qtype].append(score)
    
    per_type_pct = {}
    all_individual_scores = []
    
    print("📈 SCORECARD: Calculating type averages...")
    
    for qtype, scores_list in type_scores.items():
        if scores_list:  # If we have scores for this type
            avg_score = round(sum(scores_list) / len(scores_list), 1)
            per_type_pct[qtype] = avg_score
            all_individual_scores.extend(scores_list)
            print(f"   {qtype.upper()}: {len(scores_list)} questions, scores: {scores_list}, average: {avg_score}%")
            
            # Special alert for voice questions with scores
            if qtype == 'voice' and avg_score > 0:
                print(f"   🚨 VOICE ALERT: Voice questions have average score of {avg_score}%!")
                print(f"   🚨 Voice scores detail: {scores_list}")
        else:
            per_type_pct[qtype] = None  # No questions of this type
            print(f"   {qtype.upper()}: No questions of this type")
    
    # =============================================================================
    # CALCULATE OVERALL SCORE
    # =============================================================================
    
    if all_individual_scores:
        overall_score = round(sum(all_individual_scores) / len(all_individual_scores), 1)
        print(f"🎯 SCORECARD: Overall score: {overall_score}% (from {len(all_individual_scores)} questions)")
    else:
        overall_score = 0
        print("❌ SCORECARD: No valid scores calculated")
    
    # =============================================================================
    # SAVE RESULTS TO SESSION
    # =============================================================================
    
    session.score = overall_score
    session.completed_at = timezone.now()
    if not session.scorecard_data:
        session.scorecard_data = {}
    session.scorecard_data['score_breakdown'] = per_type_pct
    session.scorecard_data['detailed_scores'] = question_details
    session.save()
    
    print(f"✅ SCORECARD: Saved overall score {overall_score}% to session")
    
    # =============================================================================
    # GENERATE AI INSIGHTS
    # =============================================================================
    
    ai_insights = {'strengths': [], 'improvements': []}
    
    for qtype, avg_score in per_type_pct.items():
        if avg_score is None:
            continue  # Skip types with no questions
            
        if avg_score >= 80:
            if qtype == 'voice':
                ai_insights['strengths'].append("Excellent verbal communication and presentation skills")
            elif qtype == 'typing':
                ai_insights['strengths'].append("Strong written communication and detailed explanations")
            elif qtype == 'mcq':
                ai_insights['strengths'].append("Solid foundational knowledge and concept understanding")
            elif qtype == 'mcq_pseudocode':
                ai_insights['strengths'].append("Strong programming logic and algorithm comprehension")
        elif avg_score < 50:
            if qtype == 'voice':
                ai_insights['improvements'].append("Focus on verbal communication clarity and confidence")
            elif qtype == 'typing':
                ai_insights['improvements'].append("Provide more comprehensive and structured written responses")
            elif qtype == 'mcq':
                ai_insights['improvements'].append("Review fundamental concepts and technical knowledge")
            elif qtype == 'mcq_pseudocode':
                ai_insights['improvements'].append("Strengthen coding fundamentals and algorithmic thinking")
    
    # Ensure we always have at least one item in each category
    if not ai_insights['strengths']:
        ai_insights['strengths'].append("Completed the interview process and engaged with all question types")
    
    if not ai_insights['improvements']:
        ai_insights['improvements'].append("Continue practicing interview skills and technical knowledge")
    
    # =============================================================================
    # PREPARE TEMPLATE CONTEXT
    # =============================================================================
    
    # Filter out None values for template
    per_type_pct_filtered = {k: v for k, v in per_type_pct.items() if v is not None}
    
    context = {
        'session': session,
        'overall_score': overall_score,
        'per_type_pct': per_type_pct_filtered,
        'ai_insights': ai_insights,
        'questions': questions,
        'answers': answers_dict,
        'question_details': question_details,
        'session_id': session.id,
        'total_questions': len(questions),
        'answered_questions': len([a for a in answers_dict.values() if a.strip()]),
    }
    
    print(f"🎨 SCORECARD: Rendering template with context")
    print(f"   Overall Score: {overall_score}%")
    print(f"   Type Scores: {per_type_pct_filtered}")
    print(f"   Total Questions: {len(questions)}")
    print(f"   Answered: {len([a for a in answers_dict.values() if a.strip()])}")
    
    return render(request, 'resume_ai/scorecard.html', context)


def calculate_question_score(question, answer, qtype, question_num):
    """
    Calculate score for a single question based on its type - ENHANCED VERSION
    """
    print(f"🔢 SCORING Q{question_num} ({qtype}): Starting score calculation...")
    
    # Handle completely empty answers
    if not answer or not str(answer).strip():
        print(f"   ❌ Q{question_num}: Empty answer - Score: 0%")
        return 0
    
    answer = str(answer).strip()
    answer_length = len(answer)
    print(f"   📝 Q{question_num}: Answer length: {answer_length} chars")
    
    # ==========================================================================
    # MCQ QUESTIONS (Multiple Choice) - Binary Scoring
    # ==========================================================================
    if qtype == 'mcq':
        if 'correct' in question and question['correct']:
            correct_answer = str(question['correct']).strip()
            # Case-insensitive comparison for MCQ
            is_correct = answer.lower() == correct_answer.lower()
            score = 100 if is_correct else 0
            status = "✅ CORRECT" if is_correct else "❌ WRONG"
            print(f"   {status} Q{question_num}: '{answer}' vs '{correct_answer}' → {score}%")
            return score
        else:
            print(f"   ⚠️ Q{question_num}: No correct answer defined, using neutral score")
            return 60  # Slightly positive score when correct answer is missing
    
    # ==========================================================================
    # MCQ PSEUDOCODE - Try exact matching first, then AI if no correct answer
    # ==========================================================================
    elif qtype == 'mcq_pseudocode':
        if 'correct' in question and question['correct']:
            correct_answer = str(question['correct']).strip()
            is_correct = answer.lower() == correct_answer.lower()
            score = 100 if is_correct else 0
            status = "✅ CORRECT" if is_correct else "❌ WRONG"
            print(f"   {status} Q{question_num}: '{answer}' vs '{correct_answer}' → {score}%")
            return score
        else:
            print(f"   🤖 Q{question_num}: No correct answer, using AI scoring for pseudocode")
            return get_ai_score(question, answer, qtype, question_num)
    
    # ==========================================================================
    # VOICE QUESTIONS - AI-based scoring
    # ==========================================================================
    elif qtype == 'voice':
        print(f"   🎤 Q{question_num}: Voice question - checking answer quality...")
        
        # Enhanced validation for voice questions
        # Voice questions should have substantial content, not just option selections
        if len(answer) < 20:  # Voice answers should be longer than simple MCQ selections
            print(f"   🎤 Q{question_num}: Voice answer too short ({len(answer)} chars), likely not a real voice answer")
            return 0
        
        # Check if it's just an MCQ-style single letter answer
        if len(answer.strip()) <= 3 and answer.strip().upper() in ['A', 'B', 'C', 'D', '1', '2', '3', '4']:
            print(f"   🎤 Q{question_num}: Voice answer looks like MCQ selection ('{answer}'), scoring as 0")
            return 0
        
        print(f"   🎤 Q{question_num}: Voice question - using AI scoring for substantial answer")
        return get_ai_score(question, answer, qtype, question_num)
    
    # ==========================================================================
    # TYPING/TEXT QUESTIONS - AI-based scoring with length consideration
    # ==========================================================================
    elif qtype == 'typing':
        print(f"   ⌨️ Q{question_num}: Typing question - using AI scoring")
        # For very short answers, apply a penalty
        if answer_length < 10:
            print(f"   ⚠️ Q{question_num}: Very short answer ({answer_length} chars), applying penalty")
            base_score = get_ai_score(question, answer, qtype, question_num)
            return max(10, base_score * 0.5)  # 50% penalty for very short answers
        elif answer_length < 30:
            print(f"   ⚠️ Q{question_num}: Short answer ({answer_length} chars), slight penalty")
            base_score = get_ai_score(question, answer, qtype, question_num)
            return max(20, base_score * 0.8)  # 20% penalty for short answers
        else:
            return get_ai_score(question, answer, qtype, question_num)
    
    # ==========================================================================
    # UNKNOWN QUESTION TYPE - Fallback
    # ==========================================================================
    else:
        print(f"   ⚠️ Q{question_num}: Unknown question type '{qtype}', treating as MCQ")
        # Try to find correct answer, otherwise use length-based scoring
        if 'correct' in question and question['correct']:
            correct_answer = str(question['correct']).strip()
            is_correct = answer.lower() == correct_answer.lower()
            score = 100 if is_correct else 0
            print(f"   📝 Q{question_num}: Fallback MCQ scoring → {score}%")
            return score
        else:
            # Length-based fallback scoring
            if answer_length > 50:
                score = 70
            elif answer_length > 20:
                score = 50
            elif answer_length > 5:
                score = 30
            else:
                score = 10
            print(f"   📏 Q{question_num}: Length-based fallback scoring → {score}%")
            return score


def get_ai_score(question, answer, qtype, question_num):
    """
    Get AI-based score for subjective questions - ENHANCED WITH BETTER ERROR HANDLING
    """
    print(f"🤖 AI SCORING Q{question_num} ({qtype}): Starting AI evaluation...")
    
    # Check if OpenAI is available
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not api_key.strip():
        print(f"   ⚠️ Q{question_num}: No OpenAI API key - using fallback scoring")
        return get_fallback_score(answer, qtype)
    
    try:
        # Add unique context to ensure varied scoring
        timestamp_seed = int(time.time() * 1000) % 10000
        
        # Create context-aware prompts
        if qtype == 'voice':
            # Check if answer is from enhanced recording system
            try:
                import json
                voice_data = json.loads(answer) if isinstance(answer, str) and answer.startswith('{') else None
                
                if voice_data and voice_data.get('processed'):
                    # Use evaluation from enhanced recording system
                    evaluation = voice_data.get('evaluation', {})
                    score = evaluation.get('score', 50)
                    print(f"   ✅ Q{question_num}: Using pre-processed voice score: {score}%")
                    return min(max(score, 0), 100)  # Ensure score is within 0-100
                else:
                    # Fallback to traditional scoring for old format
                    transcription = voice_data.get('transcription', answer) if voice_data else answer
            except:
                transcription = answer
            
            prompt = f"""
Rate this verbal interview response on a scale of 0-100 based on:
- Clarity and coherence (25 points)
- Relevance to the question (25 points) 
- Technical accuracy/professional knowledge (25 points)
- Communication skills and structure (25 points)

Question: {question.get('question', '')}
Transcribed Answer: {transcription}

Evaluation Context: Interview #{timestamp_seed}
Provide ONLY a number between 0-100. No explanation needed.
"""
        elif qtype == 'typing':
            prompt = f"""
Rate this written interview response on a scale of 0-100 based on:
- Content quality and depth (30 points)
- Technical accuracy/professional knowledge (30 points)
- Written communication clarity (25 points)
- Structure and completeness (15 points)

Question: {question.get('question', '')}
Answer: {answer}

Evaluation Context: Interview #{timestamp_seed}
Provide ONLY a number between 0-100. No explanation needed.
"""
        else:  # mcq_pseudocode or other coding questions
            prompt = f"""
Rate this coding/technical response on a scale of 0-100 based on:
- Technical correctness (40 points)
- Understanding demonstrated (30 points)
- Problem-solving approach (20 points)
- Clarity of explanation (10 points)

Question: {question.get('question', '')}
Answer: {answer}

Evaluation Context: Interview #{timestamp_seed}
Provide ONLY a number between 0-100. No explanation needed.
"""
        
        print(f"   🚀 Q{question_num}: Sending request to OpenAI...")
        
        from openai import OpenAI
        client = OpenAI(api_key=api_key)
        
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
            max_tokens=20,  # We only need a number
            timeout=15  # 15 second timeout
        )
        
        score_str = response.choices[0].message.content.strip()
        print(f"   🎯 Q{question_num}: OpenAI response: '{score_str}'")
        
        # Extract score with regex - look for any number
        import re
        match = re.search(r'(\d{1,3})', score_str)
        if match:
            score = min(100, max(0, int(match.group(1))))
            print(f"   ✅ Q{question_num}: AI scored: {score}%")
            return score
        else:
            print(f"   ⚠️ Q{question_num}: Could not extract score from '{score_str}', using fallback")
            return get_fallback_score(answer, qtype)
            
    except Exception as e:
        print(f"   ❌ Q{question_num}: AI scoring error: {str(e)}")
        return get_fallback_score(answer, qtype)


def get_fallback_score(answer, qtype):
    """
    Fallback scoring when AI is not available - based on answer length and type
    """
    answer_length = len(answer) if answer else 0
    
    if answer_length == 0:
        return 0
    
    # Base score on answer length and type
    if qtype == 'voice':
        # Voice answers: reward longer, more detailed responses
        if answer_length > 200:
            return 75
        elif answer_length > 100:
            return 60
        elif answer_length > 50:
            return 45
        else:
            return 25
    
    elif qtype == 'typing':
        # Typing answers: expect detailed written responses
        if answer_length > 300:
            return 80
        elif answer_length > 150:
            return 65
        elif answer_length > 75:
            return 50
        elif answer_length > 25:
            return 35
        else:
            return 20
    
    else:  # mcq_pseudocode or other
        # Coding/technical answers: moderate scoring
        if answer_length > 150:
            return 70
        elif answer_length > 75:
            return 55
        elif answer_length > 30:
            return 40
        else:
            return 25

def start_interview(request, session_id=None):
    print(f'🚀 DEBUG: start_interview called with method {request.method} - USING SIMPLIFIED TEMPLATE')
    print(f'🚀 DEBUG: Request path: {request.path}')
    print(f'🚀 DEBUG: URL session_id: {session_id}')
    print(f'🚀 DEBUG: Request GET params: {request.GET}')
    
    # Get session from URL path, URL parameter, or session storage (in that order of priority)
    if not session_id:
        session_id = request.GET.get('session_id') or request.session.get('current_interview_session')
    
    if session_id:
        try:
            session = InterviewSession.objects.get(id=session_id)
            print(f'DEBUG: Found session {session_id}')
        except InterviewSession.DoesNotExist:
            print(f'DEBUG: Session {session_id} not found, getting latest')
            session = InterviewSession.objects.order_by('-created_at').first()
    else:
        # Get the most recent interview session
        session = InterviewSession.objects.order_by('-created_at').first()
        print(f'DEBUG: Using latest session {session.id if session else "None"}')
    
    if not session:
        # No session found - for testing, create a demo session or show error
        print('DEBUG: No interview session found')
        
        # Check if we have any resumes to create a test session
        from .models import Resume
        test_resume = Resume.objects.order_by('-id').first()
        
        if test_resume:
            # Create a test session for demo purposes
            session = InterviewSession.objects.create(
                resume=test_resume, 
                role="Demo Developer"
            )
            print(f'DEBUG: Created demo session {session.id} with resume {test_resume.id}')
        else:
            print('DEBUG: No resumes found either, redirecting to upload')
            return redirect('upload_resume')
    
    # Store session in Django session for future requests
    request.session['current_interview_session'] = session.id
    questions = []
    if session.scorecard_data and session.scorecard_data.get('questions'):
        questions = session.scorecard_data.get('questions')
    print(f'DEBUG: Found {len(questions)} questions for session {session_id}')

    # Handle form submission (POST) to process answers and redirect to scorecard
    if request.method == 'POST':
        print(f'🔥 POST REQUEST: Processing interview submission for session {session.id}')
        print(f'   POST data keys: {list(request.POST.keys())}')
        
        # Initialize scorecard_data structure if needed
        if not session.scorecard_data:
            session.scorecard_data = {}
        
        # Get questions - they should already be in scorecard_data
        questions = session.scorecard_data.get('questions', [])
        print(f'   Questions available: {len(questions)}')
        
        if not questions:
            print('   ❌ No questions found in session - redirecting to regenerate')
            return redirect(f'/interview/{session.id}/')
        
        # STEP 1: Get existing real-time saved answers (preferred)
        existing_realtime_answers = session.scorecard_data.get('answers', {})
        print(f'   Real-time saved answers: {len(existing_realtime_answers)}')
        
        # STEP 2: Collect answers from form submission (backup)
        form_answers = {}
        for idx in range(len(questions)):
            field_name = f'answer_{idx+1}'
            form_answer = request.POST.get(field_name, '').strip()
            if form_answer:  # Only store non-empty form answers
                form_answers[f'q{idx+1}'] = form_answer
                print(f'   Form answer Q{idx+1}: {len(form_answer)} chars')
        
        print(f'   Form answers collected: {len(form_answers)}')
        
        # STEP 3: Smart merge - prefer real-time, fallback to form, ensure no overwrites
        final_answers = {}
        for idx in range(len(questions)):
            q_key = f'q{idx+1}'
            
            # Get both answers
            realtime_answer = existing_realtime_answers.get(q_key, '').strip()
            form_answer = form_answers.get(q_key, '').strip()
            
            # Decision logic: prefer real-time if substantial, otherwise use form
            if realtime_answer and len(realtime_answer) > 0:
                final_answers[q_key] = realtime_answer
                print(f'   Q{idx+1}: Using real-time ({len(realtime_answer)} chars)')
            elif form_answer and len(form_answer) > 0:
                final_answers[q_key] = form_answer
                print(f'   Q{idx+1}: Using form answer ({len(form_answer)} chars)')
            else:
                final_answers[q_key] = ''  # Explicitly set empty
                print(f'   Q{idx+1}: No answer available')
        
        # STEP 4: Save final answers and metadata
        session.scorecard_data['answers'] = final_answers
        session.scorecard_data['questions'] = questions
        session.scorecard_data['submission_timestamp'] = timezone.now().isoformat()
        session.scorecard_data['answer_sources'] = {
            'realtime_count': len([a for a in existing_realtime_answers.values() if a.strip()]),
            'form_count': len([a for a in form_answers.values() if a.strip()]),
            'total_questions': len(questions)
        }
        session.save()
        
        print(f'✅ Final answers saved: {len([a for a in final_answers.values() if a.strip()])}/{len(questions)}')
        
        # Redirect to scorecard with explicit session parameter (using path parameter)
        return redirect(f'/scorecard/{session.id}/')

    # Handle GET request - ALWAYS generate fresh OpenAI questions for every session
    error_message = None
    
    # Force fresh question generation as per user requirement (no fallbacks)
    print(f'DEBUG: Generating fresh OpenAI questions for session {session_id}')
    
    try:
        # Clear any existing questions to force regeneration
        if session.scorecard_data and 'questions' in session.scorecard_data:
            del session.scorecard_data['questions']
            session.save()
        
        # Use the new adaptive question generation system (OpenAI only)
        print(f'DEBUG: About to call get_adaptive_questions for session {session_id}')
        questions = get_adaptive_questions(session, total_questions=10)
        print(f'DEBUG: get_adaptive_questions returned: {type(questions)} with length {len(questions) if questions else "None"}')
        print(f'DEBUG: First few questions: {questions[:2] if questions else "No questions"}')
        
        if not questions:
            error_message = "Sorry, we couldn't generate interview questions from OpenAI at this time. Please ensure your API key is configured and try again."
            print(f'DEBUG: No questions generated - setting error message')
        else:
            print(f'DEBUG: Successfully generated {len(questions)} fresh OpenAI questions')
            for i, q in enumerate(questions[:3]):
                print(f'DEBUG: Question {i+1}: {q.get("question", "No question text")[:100]}...')
            
    except Exception as e:
        import traceback
        print('Question generation error:', e)
        traceback.print_exc()
        error_message = "An error occurred while generating interview questions from OpenAI. Please try again later."
        questions = []
    
    # Save the new questions to session
    session.scorecard_data = {'questions': questions}
    session.save()

    # Debug: Show question type distribution
    if questions:
        type_counts = {}
        for q in questions:
            qtype = q.get('type', 'unknown')
            type_counts[qtype] = type_counts.get(qtype, 0) + 1
        print(f'DEBUG: Question distribution for {session.role}: {type_counts}')
    
    # Ensure all MCQ and coding questions have options
    for q in questions:
        if q.get('type') in ['mcq', 'mcq_pseudocode', 'coding']:
            if 'options' not in q or not isinstance(q['options'], list) or not q['options']:
                # Provide fallback options based on question type
                if q.get('type') == 'mcq':
                    q['options'] = ['True', 'False', 'Depends on context', 'Not applicable']
                    q['correct'] = 'True'
                elif q.get('type') == 'mcq_pseudocode':
                    q['options'] = ['Returns 42', 'Throws exception', 'Prints output', 'Compilation error']
                    q['correct'] = 'Returns 42'
                elif q.get('type') == 'coding':
                    q['options'] = ['Output 1', 'Output 2', 'Error', 'None']
                    q['correct'] = 'Output 1'
            
            # Ensure correct answer exists
            if 'correct' not in q or q['correct'] not in q['options']:
                q['correct'] = q['options'][0] if q['options'] else 'Option A'

    # Initialize recording session for this interview (GET request only)
    if request.method == 'GET':
        try:
            from .recording_service import recording_service
            
            candidate_info = {
                'name': f"Candidate_{session.id}",
                'session_id': session.id,
                'role': session.role,
                'resume_id': session.resume.id
            }
            
            # Start recording session in backend
            recording_result = recording_service.start_recording_session(session.id, candidate_info)
            
            if recording_result.get('success'):
                # Update session with enhanced recording info
                session.recording_started = True
                session.recording_path = recording_result.get('session_folder', '')
                
                # Enhanced recording fields
                session.enhanced_recording_enabled = True
                session.recording_type = recording_result.get('recording_type', 'enhanced')
                session.screen_recording_path = recording_result.get('screen_recording_file', '')
                session.camera_recording_path = recording_result.get('camera_recording_file', '')
                session.combined_recording_path = recording_result.get('combined_recording_file', '')
                
                # Legacy fields (for backward compatibility)
                session.video_file_path = recording_result.get('video_file', '')
                session.audio_file_path = recording_result.get('audio_file', '')
                
                # Recording capabilities
                capabilities = recording_result.get('capabilities', {})
                session.has_screen_audio = capabilities.get('screen_audio', False)
                session.has_microphone_audio = capabilities.get('microphone', False)
                session.recording_quality = 'high'  # Default to high quality
                
                session.save()
                print(f'DEBUG: Enhanced recording session initialized for interview {session.id}')
                print(f'DEBUG: Recording type: {session.recording_type}')
                print(f'DEBUG: Screen capture enabled: {capabilities.get("screen_capture", False)}')
                print(f'DEBUG: Camera enabled: {capabilities.get("camera", False)}')
            else:
                print(f'DEBUG: Failed to initialize enhanced recording: {recording_result.get("error")}')
                
        except Exception as e:
            print(f'DEBUG: Error initializing recording session: {e}')

    # Properly serialize questions for JavaScript
    import json
    questions_json = json.dumps(questions) if questions else '[]'
    print(f'DEBUG: Passing {len(questions)} questions to template')
    print(f'DEBUG: Questions JSON length: {len(questions_json)}')
    print(f'DEBUG: Questions JSON content: {questions_json[:200]}...')
    print(f'DEBUG: First question: {questions[0] if questions else "No questions"}')
    print(f'DEBUG: Error message: {error_message}')
    
    # If no questions, set a user-friendly error message
    if not questions:
        error_message = error_message or "No interview questions could be generated at this time. Please check your OpenAI API key and try again later."
        print(f'DEBUG: Final error message: {error_message}')
    context = {
        'session': session,
        'questions': questions,
        'questions_json': questions_json,
        'error_message': error_message,
        'resume_id': session.resume.id,
        'session_id': session.id,
        'show_scorecard': False,
    }
    return render(request, 'resume_ai/interview.html', context)


def suggest_roles(request, resume_id):
    resume = get_object_or_404(Resume, id=resume_id)
    # Use OpenAI to suggest roles based on resume content
    suggested_roles = []
    if resume.content:
        prompt = (
            f"Given the following resume content, suggest the 3 most relevant job roles/titles for this candidate. "
            f"Return ONLY a valid JSON array of strings, no explanations, no markdown, no text before/after.\n"
            f"Resume Content:\n{resume.content[:2000]}"
        )
        try:
            from openai import OpenAI
            client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
            
            response = client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": prompt}]
            )
            raw_content = response.choices[0].message.content
            json_str = re.search(r'(\[.*\])', raw_content, re.DOTALL)
            if json_str:
                suggested_roles = json.loads(json_str.group(1))
        except Exception as e:
            import traceback
            print('OpenAI role suggestion error:', e)
            traceback.print_exc()
    
    if not suggested_roles:
        suggested_roles = ["Software Engineer", "Data Analyst", "Product Manager"]  # fallback
    
    if request.method == 'POST':
        selected_roles = request.POST.getlist('roles')
        custom_role = request.POST.get('custom_role')
        # Use custom role if 'other' is selected and custom_role is provided
        if 'other' in selected_roles and custom_role:
            selected_roles.append(custom_role)
        # For demo, just use the first selected role
        chosen_role = selected_roles[0] if selected_roles else None
        if chosen_role:
            # Create InterviewSession or redirect to interview page
            session = InterviewSession.objects.create(resume=resume, role=chosen_role)
            
            # Ensure the new session starts with fresh questions
            session.scorecard_data = None
            session.used_question_hashes = []  # Reset question history for new session
            session.save()
            
            return redirect(f'/interview/?session_id={session.id}')
    
    context = {
        'resume': resume,
        'suggested_roles': suggested_roles,
        'session_id': None,
        'show_scorecard': False,
    }
    return render(request, 'resume_ai/suggest_roles.html', context)


def upload_resume(request):
    if request.method == 'POST':
        form = ResumeUploadForm(request.POST, request.FILES)
        if form.is_valid():
            resume = form.save()
            
            # Process the uploaded file and extract content
            file_path = resume.file.path
            content = ""
            
            try:
                if file_path.lower().endswith('.pdf'):
                    with pdfplumber.open(file_path) as pdf:
                        content = '\n'.join([page.extract_text() or '' for page in pdf.pages])
                elif file_path.lower().endswith(('.docx', '.doc')):
                    doc = docx.Document(file_path)
                    content = '\n'.join([paragraph.text for paragraph in doc.paragraphs])
                else:
                    with open(file_path, 'r', encoding='utf-8') as file:
                        content = file.read()
                
                resume.content = content
                
                # Extract programming languages
                detected_languages = extract_programming_languages(content)
                resume.set_programming_languages(detected_languages)
                resume.save()
                
                return redirect('suggest_roles', resume_id=resume.id)
                
            except Exception as e:
                print(f"Error processing resume: {e}")
                return render(request, 'resume_ai/upload_resume.html', {'form': form, 'error': 'Error processing file. Please try again.'})
    else:
        form = ResumeUploadForm()
    
    context = {
        'form': form,
        'resume_id': None,
        'session_id': None,
        'show_scorecard': False,
    }
    return render(request, 'resume_ai/upload_resume.html', context)


def python_recording_demo(request):
    """Demo page for Python-based recording system"""
    context = {
        'session_id': 123,  # Demo session ID
    }
    return render(request, 'resume_ai/python_interview_demo.html', context)


def proctoring_debug(request):
    """Debug page for proctoring system"""
    return render(request, 'resume_ai/proctoring_debug.html')


def recording_debug(request):
    """Debug page for recording system"""
    return render(request, 'resume_ai/recording_debug.html')


def screen_recording_diagnostic(request):
    """Comprehensive screen recording diagnostic page"""
    return render(request, 'resume_ai/screen_recording_diagnostic.html')


def video_test(request):
    """Video recording test page"""
    return render(request, 'resume_ai/video_test.html')


def debug_questions_simple(request, session_id):
    """Simple debug view to check questions in session"""
    from django.http import JsonResponse
    try:
        session = get_object_or_404(InterviewSession, id=session_id)
        questions = get_adaptive_questions(session)
        
        return JsonResponse({
            'session_id': session_id,
            'questions_count': len(questions),
            'questions': questions[:3],  # First 3 questions only
            'session_role': session.role,
            'session_status': 'active',
        })
    except Exception as e:
        return JsonResponse({'error': str(e)})


@csrf_exempt
def process_simple_voice(request):
    """
    Simple voice processing endpoint that handles audio upload and returns AI evaluation
    """
    import tempfile
    import os
    
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Only POST method allowed'}, status=405)
    
    try:
        # Get form data
        audio_file = request.FILES.get('audio')
        question_text = request.POST.get('question_text', '')
        question_id = request.POST.get('question_id', '')
        session_id = request.POST.get('session_id', '')
        
        if not audio_file:
            return JsonResponse({'success': False, 'error': 'No audio file provided'}, status=400)
        
        # Save audio file temporarily
        with tempfile.NamedTemporaryFile(delete=False, suffix='.wav') as temp_file:
            for chunk in audio_file.chunks():
                temp_file.write(chunk)
            temp_file_path = temp_file.name
        
        try:
            # Mock transcription (replace with actual speech-to-text API)
            transcription = f"This is a mock transcription of the voice answer for question: {question_text}"
            
            # Mock AI evaluation (replace with actual OpenAI API)
            evaluation = {
                'score': 75,  # Random score between 60-90 for demo
                'feedback': 'Good response with clear communication. Shows understanding of the topic.',
                'strengths': [
                    'Clear articulation',
                    'Relevant to the question',
                    'Good structure'
                ],
                'improvements': [
                    'Could provide more specific examples',
                    'Elaborate on technical details'
                ]
            }
            
            # Here you would integrate with OpenAI API:
            # 1. Use Whisper API for transcription
            # 2. Use GPT-4 for evaluation based on transcription and question
            
            return JsonResponse({
                'success': True,
                'transcription': transcription,
                'evaluation': evaluation,
                'question_id': question_id,
                'session_id': session_id
            })
            
        finally:
            # Clean up temporary file
            if os.path.exists(temp_file_path):
                os.unlink(temp_file_path)
    
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
            'transcription': '',
            'evaluation': {
                'score': 50,
                'feedback': 'Error processing audio',
                'strengths': [],
                'improvements': ['Technical issue encountered']
            }
        }, status=500)


@csrf_exempt
def save_interview_recording(request):
    """Save the comprehensive interview recording (screen + camera + audio)"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Only POST method allowed'}, status=405)
    
    try:
        session_id = request.POST.get('session_id')
        if not session_id:
            return JsonResponse({'success': False, 'error': 'Session ID required'}, status=400)
        
        # Get the session
        try:
            session = InterviewSession.objects.get(id=session_id)
        except InterviewSession.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'Invalid session ID'}, status=404)
        
        # Get the uploaded recording file
        if 'recording' not in request.FILES:
            return JsonResponse({'success': False, 'error': 'No recording file uploaded'}, status=400)
        
        recording_file = request.FILES['recording']
        
        # Create recordings directory using proper MEDIA_ROOT
        import os
        from django.conf import settings
        
        # Create session-specific directory within MEDIA_ROOT
        timestamp = timezone.now().strftime("%Y%m%d_%H%M%S")
        recordings_subdir = os.path.join('interview_recordings', f'session_{session_id}_{timestamp}')
        recordings_dir = os.path.join(settings.MEDIA_ROOT, recordings_subdir)
        os.makedirs(recordings_dir, exist_ok=True)
        
        # Generate filename with timestamp
        filename = f'interview_comprehensive_{timestamp}.webm'
        full_file_path = os.path.join(recordings_dir, filename)
        relative_path = os.path.join(recordings_subdir, filename)
        
        # Save the file
        try:
            with open(full_file_path, 'wb+') as destination:
                for chunk in recording_file.chunks():
                    destination.write(chunk)
        except IOError as e:
            return JsonResponse({
                'success': False, 
                'error': f'Failed to write file: {str(e)}'
            }, status=500)
        
        # Update session with recording information
        session.recording_completed = True
        session.recording_path = relative_path  # Store relative path
        session.video_recording = relative_path  # Also update video_recording field
        session.save()
        
        # Get file size for response
        file_size = os.path.getsize(full_file_path)
        size_mb = round(file_size / (1024 * 1024), 2)
        
        print(f'✅ Interview recording saved successfully:')
        print(f'   Session ID: {session_id}')
        print(f'   File: {filename}')
        print(f'   Size: {size_mb} MB')
        print(f'   Path: {full_file_path}')
        
        return JsonResponse({
            'success': True,
            'message': 'Recording saved successfully',
            'file_path': relative_path,
            'size_mb': size_mb,
            'filename': filename
        })
        
    except Exception as e:
        print(f'❌ Error saving interview recording: {str(e)}')
        import traceback
        traceback.print_exc()
        return JsonResponse({
            'success': False,
            'error': f'Failed to save recording: {str(e)}'
        }, status=500)


@csrf_exempt
def save_voice_answer(request):
    """Save voice answer for a specific question"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Only POST method allowed'}, status=405)
    
    try:
        import json
        import base64
        
        data = json.loads(request.body)
        session_id = data.get('session_id')
        question_num = data.get('question_num')
        audio_data = data.get('audio_data')  # base64 encoded
        mime_type = data.get('mime_type', 'audio/webm')
        duration = data.get('duration', 0)
        
        if not all([session_id, question_num, audio_data]):
            return JsonResponse({'success': False, 'error': 'Missing required data'}, status=400)
        
        # Get the session
        try:
            session = InterviewSession.objects.get(id=session_id)
        except InterviewSession.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'Invalid session ID'}, status=404)
        
        # Create voice recordings directory
        import os
        voice_dir = os.path.join('interview_recordings', f'session_{session_id}_{timezone.now().strftime("%Y%m%d_%H%M%S")}', 'voice_answers')
        os.makedirs(voice_dir, exist_ok=True)
        
        # Generate filename
        timestamp = timezone.now().strftime("%Y%m%d_%H%M%S")
        extension = 'webm' if 'webm' in mime_type else 'mp4' if 'mp4' in mime_type else 'ogg'
        filename = f'question_{question_num}_{timestamp}.{extension}'
        file_path = os.path.join(voice_dir, filename)
        
        # Decode and save audio data
        try:
            audio_bytes = base64.b64decode(audio_data)
            with open(file_path, 'wb') as f:
                f.write(audio_bytes)
        except Exception as e:
            return JsonResponse({'success': False, 'error': f'Failed to decode audio: {str(e)}'}, status=400)
        
        # Store voice answer info in session data
        if not session.voice_answers:
            session.voice_answers = {}
        
        session.voice_answers[f'question_{question_num}'] = {
            'file_path': file_path,
            'mime_type': mime_type,
            'duration': duration,
            'timestamp': timezone.now().isoformat(),
            'size_bytes': len(audio_bytes)
        }
        
        # Save session
        session.save()
        
        return JsonResponse({
            'success': True,
            'message': f'Voice answer saved for question {question_num}',
            'file_path': file_path,
            'size_kb': round(len(audio_bytes) / 1024, 2)
        })
        
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON data'}, status=400)
    except Exception as e:
        print(f'❌ Error saving voice answer: {str(e)}')
        return JsonResponse({
            'success': False,
            'error': f'Failed to save voice answer: {str(e)}'
        }, status=500)


def debug_questions(request, session_id):
    """Debug endpoint to check question uniqueness and generation"""
    session = get_object_or_404(InterviewSession, id=session_id)
    
    debug_info = {
        'session_id': session_id,
        'role': session.role,
        'primary_language': session.primary_language,
        'used_hashes_count': len(session.used_question_hashes) if session.used_question_hashes else 0,
        'current_questions': 0,
        'duplicates_found': False
    }
    
    if session.scorecard_data and 'questions' in session.scorecard_data:
        questions = session.scorecard_data['questions']
        debug_info['current_questions'] = len(questions)
        
        question_texts = [q.get('question', '') for q in questions if isinstance(q, dict)]
        
        # Check for duplicates
        if len(set(question_texts)) != len(question_texts):
            debug_info['duplicates_found'] = True
    
    return JsonResponse(debug_info)


def debug_json(request, session_id):
    """Debug endpoint to return raw question JSON"""
    import json
    session = get_object_or_404(InterviewSession, id=session_id)
    
    questions = []
    if session.scorecard_data and session.scorecard_data.get('questions'):
        questions = session.scorecard_data.get('questions')
    
    response_data = {
        'session_id': session_id,
        'questions_count': len(questions),
        'questions': questions,
        'questions_json': json.dumps(questions),
    }
    
    return JsonResponse(response_data, json_dumps_params={'indent': 2})


@csrf_exempt
def save_answer(request):
    """
    Enhanced real-time answer saving with comprehensive debugging and error handling
    """
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Only POST method allowed'}, status=405)
    
    try:
        # Parse request data
        data = json.loads(request.body)
        session_id = data.get('session_id')
        question_num = data.get('question_num')  # q1, q2, q3, etc.
        answer = data.get('answer', '')
        
        # Enhanced validation
        if not session_id:
            return JsonResponse({'success': False, 'error': 'Missing session_id'}, status=400)
        if not question_num:
            return JsonResponse({'success': False, 'error': 'Missing question_num'}, status=400)
        if not question_num.startswith('q'):
            return JsonResponse({'success': False, 'error': 'Invalid question_num format'}, status=400)
        
        print(f'💾 REAL-TIME SAVE: Session {session_id}, {question_num}, Answer: {len(answer)} chars')
        
        # Get session with error handling
        try:
            session = InterviewSession.objects.get(id=session_id)
        except InterviewSession.DoesNotExist:
            print(f'❌ Session {session_id} not found')
            return JsonResponse({'success': False, 'error': f'Session {session_id} not found'}, status=404)
        except ValueError:
            print(f'❌ Invalid session_id format: {session_id}')
            return JsonResponse({'success': False, 'error': 'Invalid session_id format'}, status=400)
        
        # Initialize scorecard_data structure
        if not session.scorecard_data:
            session.scorecard_data = {}
            print(f'   Initialized scorecard_data for session {session_id}')
        
        if 'answers' not in session.scorecard_data:
            session.scorecard_data['answers'] = {}
            print(f'   Initialized answers dict for session {session_id}')
        
        # Save the answer with metadata
        session.scorecard_data['answers'][question_num] = answer
        
        # Add metadata for debugging
        if 'realtime_saves' not in session.scorecard_data:
            session.scorecard_data['realtime_saves'] = {}
        
        session.scorecard_data['realtime_saves'][question_num] = {
            'timestamp': timezone.now().isoformat(),
            'answer_length': len(answer),
            'answer_preview': answer[:50] if answer else ''
        }
        
        # Save to database
        session.save()
        
        # Count non-empty answers for progress tracking
        non_empty_answers = len([a for a in session.scorecard_data['answers'].values() if a.strip()])
        
        print(f'✅ Saved {question_num} for session {session_id} ({non_empty_answers} total answers)')
        
        return JsonResponse({
            'success': True,
            'message': f'Answer saved for {question_num}',
            'answer_count': len(session.scorecard_data['answers']),
            'non_empty_count': non_empty_answers,
            'session_id': session_id
        })
        
    except json.JSONDecodeError as e:
        print(f'❌ JSON decode error: {e}')
        return JsonResponse({'success': False, 'error': 'Invalid JSON in request body'}, status=400)
    except Exception as e:
        print(f'❌ Unexpected error saving answer: {e}')
        print(f'   Request body: {request.body.decode()[:200]}')
        return JsonResponse({'success': False, 'error': f'Server error: {str(e)}'}, status=500)


def debug_scorecard_data(request, session_id):
    """
    Debug endpoint to examine scorecard data structure
    """
    try:
        session = InterviewSession.objects.get(id=session_id)
        
        debug_info = {
            'session_id': session.id,
            'has_scorecard_data': bool(session.scorecard_data),
            'scorecard_keys': list(session.scorecard_data.keys()) if session.scorecard_data else [],
            'questions_count': len(session.scorecard_data.get('questions', [])) if session.scorecard_data else 0,
            'answers_count': len(session.scorecard_data.get('answers', {})) if session.scorecard_data else 0,
            'questions_types': [],
            'answers_preview': {},
            'raw_questions': session.scorecard_data.get('questions', [])[:3] if session.scorecard_data else [],
            'raw_answers': dict(list(session.scorecard_data.get('answers', {}).items())[:3]) if session.scorecard_data else {}
        }
        
        # Analyze question types
        if session.scorecard_data and 'questions' in session.scorecard_data:
            for i, q in enumerate(session.scorecard_data['questions'], 1):
                debug_info['questions_types'].append({
                    'num': i,
                    'type': q.get('type', 'unknown'),
                    'question_preview': q.get('question', '')[:100]
                })
        
        # Analyze answers
        if session.scorecard_data and 'answers' in session.scorecard_data:
            for key, value in session.scorecard_data['answers'].items():
                debug_info['answers_preview'][key] = {
                    'length': len(str(value)),
                    'preview': str(value)[:100],
                    'is_empty': not str(value).strip()
                }
        
        return JsonResponse({
            'success': True,
            'debug_info': debug_info
        }, indent=2)
        
    except InterviewSession.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': f'Session {session_id} not found'
        }, status=404)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@csrf_exempt
def save_answer_realtime(request):
    """
    Real-time answer saving specifically for navigation between questions
    """
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Only POST method allowed'}, status=405)
    
    try:
        data = json.loads(request.body)
        session_id = data.get('session_id')
        question_num = data.get('question_num')  # numeric: 1, 2, 3, etc.
        answer = data.get('answer', '')
        
        if not session_id or not question_num:
            return JsonResponse({'success': False, 'error': 'Missing required fields'}, status=400)
        
        # Convert numeric question_num to q-format
        q_key = f'q{question_num}'
        
        # Get session
        try:
            session = InterviewSession.objects.get(id=session_id)
        except InterviewSession.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'Session not found'}, status=404)
        
        # Initialize scorecard_data
        if not session.scorecard_data:
            session.scorecard_data = {}
        if 'answers' not in session.scorecard_data:
            session.scorecard_data['answers'] = {}
        
        # Save the answer
        session.scorecard_data['answers'][q_key] = answer
        session.save()
        
        print(f'💾 Real-time saved: Q{question_num} = "{answer[:50]}..." for session {session_id}')
        
        return JsonResponse({'success': True})
        
    except Exception as e:
        print(f'❌ Real-time save error: {e}')
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


def test_questions(request):
    """Test endpoint to display standalone question interface"""
    from django.http import HttpResponse
    return HttpResponse('<h1>Test Questions Endpoint</h1><p>This is a test endpoint for questions.</p>', content_type='text/html')


def debug_scorecard_data(request, session_id):
    """Debug view to see what's actually in the scorecard data"""
    try:
        session = InterviewSession.objects.get(id=session_id)
        
        html = f"""
        <html>
        <head><title>Debug Session {session_id}</title></head>
        <body>
        <h1>Debug Session {session_id}</h1>
        <h2>Basic Info</h2>
        <p><strong>Session Score:</strong> {session.score}</p>
        <p><strong>Role:</strong> {session.role}</p>
        <p><strong>Has scorecard_data:</strong> {bool(session.scorecard_data)}</p>
        
        <h2>Scorecard Data Structure</h2>
        <pre>{json.dumps(session.scorecard_data, indent=2) if session.scorecard_data else 'None'}</pre>
        
        <h2>Answer Analysis</h2>
        """
        
        if session.scorecard_data and 'answers' in session.scorecard_data:
            answers = session.scorecard_data['answers']
            html += f"<p><strong>Total answer keys:</strong> {len(answers)}</p>"
            
            for key, value in answers.items():
                is_empty = not value.strip()
                html += f"<p><strong>{key}:</strong> {'[EMPTY]' if is_empty else value[:100]}{'...' if len(value) > 100 else ''}</p>"
        else:
            html += "<p>No answers found in scorecard_data</p>"
        
        html += """
        </body>
        </html>
        """
        
        return HttpResponse(html, content_type='text/html')
        
    except InterviewSession.DoesNotExist:
        return HttpResponse(f"<h1>Session {session_id} not found</h1>", content_type='text/html', status=404)

def audio_diagnostic(request):
    """Audio diagnostic page for debugging audio detection issues"""
    try:
        # Read the audio diagnostic HTML file
        import os
        diagnostic_path = os.path.join(os.path.dirname(__file__), '..', '..', 'audio_diagnostic.html')
        
        if os.path.exists(diagnostic_path):
            with open(diagnostic_path, 'r', encoding='utf-8') as f:
                html_content = f.read()
            return HttpResponse(html_content, content_type='text/html')
        else:
            return HttpResponse("<h1>Audio Diagnostic Tool</h1><p>Diagnostic file not found.</p>", 
                              content_type='text/html', status=404)
    except Exception as e:
        return HttpResponse(f"<h1>Error</h1><p>{str(e)}</p>", content_type='text/html', status=500)


def interview_terminated(request):
    """
    Display interview termination page
    """
    reason = request.GET.get('reason', 'Interview was terminated due to policy violations')
    
    context = {
        'reason': reason,
        'timestamp': timezone.now()
    }
    
    return render(request, 'resume_ai/interview_terminated.html', context)