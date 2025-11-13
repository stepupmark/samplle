import re
from click import prompt
import openai
import json
import random
import hashlib
from typing import List, Dict
import os
def check_openai_api_setup():
    """
    Checks if OpenAI API key is set and tests a simple API call.
    Returns a tuple (is_key_set, api_test_success, error_message)
    """
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return (False, False, "OPENAI_API_KEY environment variable is not set.")
    
    try:
        from openai import OpenAI
        client = OpenAI(api_key=api_key)
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": "Say hello."}]
        )
        msg = response.choices[0].message.content
        return (True, True, f"API call succeeded. Response: {msg}")
    except Exception as e:
        return (True, False, f"API call failed: {e}")

def extract_programming_languages(resume_content: str) -> List[str]:
    """
    Extract programming languages from resume content using both pattern matching and AI
    """
    if not resume_content:
        return []
    
    # Common programming languages to look for
    programming_languages = {
        'python': ['python', 'py', 'django', 'flask', 'pandas', 'numpy', 'tensorflow', 'pytorch'],
        'java': ['java', 'spring', 'hibernate', 'maven', 'gradle', 'android'],
        'javascript': ['javascript', 'js', 'node.js', 'nodejs', 'react', 'angular', 'vue', 'express'],
        'c++': ['c++', 'cpp', 'c plus plus'],
        'c': ['c programming', ' c ', 'embedded c'],
        'c#': ['c#', 'csharp', 'c sharp', '.net', 'asp.net'],
        'php': ['php', 'laravel', 'symfony', 'wordpress'],
        'ruby': ['ruby', 'rails', 'ruby on rails'],
        'go': ['golang', ' go ', 'go programming'],
        'rust': ['rust', 'rust programming'],
        'swift': ['swift', 'ios', 'xcode'],
        'kotlin': ['kotlin', 'android'],
        'scala': ['scala', 'akka', 'play framework'],
        'r': [' r ', 'r programming', 'rstudio', 'shiny'],
        'matlab': ['matlab', 'simulink'],
        'sql': ['sql', 'mysql', 'postgresql', 'sqlite', 'oracle', 'mongodb'],
        'html': ['html', 'html5', 'css', 'css3'],
        'typescript': ['typescript', 'ts']
    }
    
    detected_languages = []
    content_lower = resume_content.lower()
    
    # Pattern-based detection
    for language, keywords in programming_languages.items():
        for keyword in keywords:
            if keyword in content_lower:
                if language not in detected_languages:
                    detected_languages.append(language)
                break
    
    # Use AI for more sophisticated detection if we have few languages detected
    if len(detected_languages) < 2:
        try:
            ai_languages = extract_languages_with_ai(resume_content)
            for lang in ai_languages:
                if lang.lower() not in [l.lower() for l in detected_languages]:
                    detected_languages.append(lang.lower())
        except Exception as e:
            print(f"AI language extraction failed: {e}")
    
    return detected_languages[:5]  # Limit to top 5 languages

def extract_languages_with_ai(resume_content: str) -> List[str]:
    """
    Use OpenAI to extract programming languages from resume
    """
    prompt = f"""
    Analyze the following resume content and extract all programming languages mentioned.
    Return ONLY a JSON array of programming language names (lowercase, standard names).
    Focus on actual programming languages, not frameworks or tools.
    Examples: ["python", "java", "javascript", "c++", "c#"]
    
    Resume content:
    {resume_content[:2000]}
    """
    
    from openai import OpenAI
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    
    response = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[{"role": "user", "content": prompt}]
    )
    
    raw_content = response.choices[0].message.content
    json_match = re.search(r'\[(.*?)\]', raw_content, re.DOTALL)
    
    if json_match:
        try:
            languages = json.loads(json_match.group(0))
            return [lang.strip().lower() for lang in languages if isinstance(lang, str)]
        except json.JSONDecodeError:
            pass
    
    return []

def extract_skills_and_determine_type(resume_content: str) -> Dict:
    """
    Extract skills from resume and determine if it's technical or non-technical
    """
    if not resume_content:
        return {'is_technical': False, 'skills': [], 'domain': 'general', 'experience': 0, 'seniority_level': 'entry'}
    
    try:
        prompt = f"""
        Analyze the following resume content and extract detailed information:
        
        1. TECHNICAL vs NON-TECHNICAL: Determine role type
        2. SKILLS: Extract 8-10 most relevant skills/competencies
        3. DOMAIN: Identify primary field/industry
        4. EXPERIENCE: Total years of professional experience (integer)
        5. SENIORITY: Determine level (entry/junior/mid/senior/lead/principal)
        6. PROGRAMMING LANGUAGES: If technical, list programming languages
        7. TECHNOLOGIES: If technical, list frameworks/tools/technologies
        
        Return ONLY a JSON object:
        {{
            "is_technical": true/false,
            "skills": ["skill1", "skill2", "skill3", "skill4", "skill5", "skill6", "skill7", "skill8"],
            "domain": "software_development" | "data_science" | "devops" | "cybersecurity" | "web_development" | "mobile_development" | "marketing" | "sales" | "hr" | "management" | "finance" | "design" | "operations" | "consulting",
            "experience": 5,
            "seniority_level": "entry" | "junior" | "mid" | "senior" | "lead" | "principal",
            "programming_languages": ["python", "java", "javascript"] (if technical, empty array if not),
            "technologies": ["react", "aws", "docker"] (if technical, empty array if not)
        }}

        Resume content:
        {resume_content[:3000]}
        """
        
        # Use OpenAI client properly
        from openai import OpenAI
        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3
        )
        
        raw_content = response.choices[0].message.content
        # Clean and extract JSON
        cleaned = re.sub(r'```json\s*|\s*```', '', raw_content)
        json_match = re.search(r'\{.*\}', cleaned, re.DOTALL)
        
        if json_match:
            try:
                result = json.loads(json_match.group(0))
                
                # Validate and clean the result
                analysis = {
                    'is_technical': result.get('is_technical', False),
                    'skills': result.get('skills', [])[:10],  # Limit to 10 skills
                    'domain': result.get('domain', 'general'),
                    'experience': max(0, result.get('experience', 0)),
                    'seniority_level': result.get('seniority_level', 'entry'),
                    'programming_languages': result.get('programming_languages', [])[:5],
                    'technologies': result.get('technologies', [])[:8]
                }
                
                # Ensure skills are strings and not empty
                analysis['skills'] = [str(skill).strip() for skill in analysis['skills'] if str(skill).strip()]
                if len(analysis['skills']) < 3:
                    # Add some default skills based on domain
                    if analysis['is_technical']:
                        analysis['skills'].extend(['Problem Solving', 'Software Development', 'Technical Analysis'])
                    else:
                        analysis['skills'].extend(['Communication', 'Project Management', 'Team Collaboration'])
                
                # Ensure we have at least 5 skills
                while len(analysis['skills']) < 5:
                    analysis['skills'].append(f"Professional Skill {len(analysis['skills']) + 1}")
                
                print(f"DEBUG: Extracted analysis: {analysis}")
                return analysis
                
            except json.JSONDecodeError as e:
                print(f"JSON decode error: {e}")
                pass
                
    except Exception as e:
        print(f"Skill extraction failed: {e}")
    
    # Enhanced fallback based on basic keyword detection
    content_lower = resume_content.lower()
    # Refined technical keywords to reduce false positives
    technical_keywords = [
        'python', 'java', 'javascript', 'programming', 'software developer', 'software engineer',
        'backend developer', 'frontend developer', 'full stack', 'api development', 'database administrator',
        'devops', 'cloud engineer', 'data scientist', 'machine learning', 'web developer', 'mobile developer',
        'embedded systems', 'system architect', 'network engineer', 'c++', 'c#', 'golang', 'typescript',
        'react', 'angular', 'vue', 'django', 'flask', 'spring', 'nodejs', 'git', 'docker', 'kubernetes'
    ]
    is_technical = any(keyword in content_lower for keyword in technical_keywords)

    # Add role/domain-based check for technical classification
    technical_roles = [
        'developer', 'engineer', 'programmer', 'software', 'data scientist', 'devops', 'cloud', 'architect',
        'network', 'database', 'system', 'web', 'mobile', 'embedded', 'ai', 'ml', 'full stack', 'backend', 'frontend'
    ]
    technical_domains = [
        'software', 'it', 'information technology', 'computer science', 'engineering', 'data science', 'cloud', 'ai', 'ml'
    ]
    role_lower = str(locals().get('role', ''))
    domain_lower = str(locals().get('domain', ''))
    role_lower = role_lower.lower()
    domain_lower = domain_lower.lower()
    if any(r in role_lower for r in technical_roles) or any(d in domain_lower for d in technical_domains):
        is_technical = True

    if is_technical:
        return {
            'is_technical': True, 
            'skills': ['Programming', 'Software Development', 'Problem Solving', 'Technical Analysis', 'Code Review'], 
            'domain': 'software_development', 
            'experience': 2, 
            'seniority_level': 'junior',
            'programming_languages': ['python'],
            'technologies': ['git']
        }
    else:
        return {
            'is_technical': False, 
            'skills': ['Communication', 'Project Management', 'Team Collaboration', 'Strategic Thinking', 'Leadership'], 
            'domain': 'general', 
            'experience': 1, 
            'seniority_level': 'entry',
            'programming_languages': [],
            'technologies': []
        }

def generate_interview_questions(resume_analysis: Dict, role: str, difficulty: int = 1, session_id: int = None) -> List[Dict]:
    """
    Generate 10 interview questions using OpenAI ONLY. No fallback questions.
    Each session gets fresh, unique questions from OpenAI.
    Optimized with timeout and error handling.
    """
    import time
    start_time = time.time()
    
    # Check OpenAI availability first
    api_key = os.getenv("OPENAI_API_KEY")
    use_openai = bool(api_key and api_key.strip())
    
    if not use_openai:
        print("❌ ERROR: No OpenAI API key configured. Cannot generate questions without OpenAI.")
        return []
    
    # OpenAI client will be initialized with API key when needed (new v1.x format)
    print(f"🚀 Starting OpenAI question generation for session {session_id}...")
    
    is_technical = resume_analysis.get('is_technical', False)
    skills = resume_analysis.get('skills', [])
    domain = resume_analysis.get('domain', 'general')
    experience = resume_analysis.get('experience', 0)
    seniority_level = resume_analysis.get('seniority_level', 'entry')
    programming_languages = resume_analysis.get('programming_languages', [])
    technologies = resume_analysis.get('technologies', [])
    
    # Define difficulty levels for experience-based targeting
    if seniority_level in ['entry', 'junior'] or experience <= 2:
        difficulty_level = "beginner to intermediate"
        complexity = "basic concepts and fundamental"
    elif seniority_level in ['mid'] or experience <= 5:
        difficulty_level = "intermediate to advanced"
        complexity = "practical implementation and problem-solving"
    else:
        difficulty_level = "advanced to expert"
        complexity = "complex scenarios, optimization, and architecture"
    
    # Different question distributions for technical vs non-technical roles
    if is_technical:
        # Technical roles: 2 MCQ, 2 typing, 3 voice, 3 pseudocode = 10 total
        question_types = [
            ('mcq', 2),
            ('typing', 2),
            ('voice', 3),
            ('mcq_pseudocode', 3)
        ]
        print(f"DEBUG: Using TECHNICAL question format for {role} in {domain}")
    else:
        # Non-technical roles: 5 MCQ, 3 voice, 2 typing = 10 total (no pseudocode)
        question_types = [
            ('mcq', 5),
            ('voice', 3),
            ('typing', 2)
        ]
        print(f"DEBUG: Using NON-TECHNICAL question format for {role} in {domain}")
    all_questions = []
    openai_error_count = 0
    
    for qtype, count in question_types:
        # Enhanced prompts for better question generation
        context_info = f"""
CANDIDATE PROFILE:
- Role: {role}
- Domain: {domain}
- Experience: {experience} years ({seniority_level} level)
- Technical Skills: {', '.join(skills[:5])}
- Programming Languages: {', '.join(programming_languages[:3]) if programming_languages else 'N/A'}
- Technologies: {', '.join(technologies[:5]) if technologies else 'N/A'}
"""
        
        if qtype == 'mcq':
            if is_technical:
                prompt = f"""
{context_info}

Generate {count} multiple choice questions for this TECHNICAL candidate profile.
Focus on {complexity} technical knowledge testing {', '.join(skills[:3])}.
Questions should be relevant to a {seniority_level} {role} with {experience} years experience.

REQUIREMENTS:
- Test practical, technical job-relevant knowledge
- Match the candidate's technical experience level
- Focus on their key technical skills and domain

Return ONLY a JSON array. Each object must have:
- "type": "mcq"
- "question": "Clear, specific, technical role-relevant question"
- "options": ["Actual meaningful option 1", "Actual meaningful option 2", "Actual meaningful option 3", "Actual meaningful option 4"] (exactly 4 realistic options)
- "correct": "The correct option (must match one option exactly)"

Example format:
[{{"type": "mcq", "question": "In {domain}, what is the primary benefit of using version control systems?", "options": ["Code backup only", "Team collaboration and history tracking", "Bug tracking", "Performance monitoring"], "correct": "Team collaboration and history tracking"}}]
"""
            else:
                prompt = f"""
{context_info}

Generate {count} multiple choice questions for this NON-TECHNICAL candidate profile.
Focus on {complexity} business/professional knowledge testing {', '.join(skills[:3])}.
Questions should be relevant to a {seniority_level} {role} with {experience} years experience.

REQUIREMENTS:
- Test practical business/professional knowledge relevant to {domain}
- Match the candidate's experience level in {role}
- Focus on soft skills, industry knowledge, and role-specific competencies
- NO technical/programming questions

Return ONLY a JSON array. Each object must have:
- "type": "mcq"
- "question": "Clear, specific, business/professional role-relevant question"
- "options": ["Actual meaningful option 1", "Actual meaningful option 2", "Actual meaningful option 3", "Actual meaningful option 4"] (exactly 4 realistic options)
- "correct": "The correct option (must match one option exactly)"

Example format:
[{{"type": "mcq", "question": "In {domain}, what is the most effective way to measure campaign success?", "options": ["Total impressions only", "ROI and conversion rates", "Number of clicks", "Brand awareness surveys"], "correct": "ROI and conversion rates"}}]
"""
        elif qtype == 'mcq_pseudocode':
            lang_focus = programming_languages[0] if programming_languages else "Python"
            prompt = f"""
{context_info}

Generate {count} code output/result questions for this candidate.
Focus on {complexity} programming concepts in {lang_focus}.
Target {seniority_level} level problems ({experience} years experience).

QUESTION FORMAT REQUIREMENTS:
- Show a SHORT code snippet (2-5 lines max)
- Ask "What will this code output?" or "What is the result of this code?"
- Provide 4 different possible outputs as options
- Include realistic outputs, errors, or edge cases

TECHNICAL REQUIREMENTS:
- Use {lang_focus} syntax
- Include practical programming concepts like loops, functions, data structures
- Make code snippets clear and executable
- Ensure only ONE correct output

Return ONLY a JSON array. Each object must have:
- "type": "mcq_pseudocode"  
- "question": "What will this {lang_focus} code output?\\n\\n[CODE SNIPPET]"
- "options": ["Output 1", "Output 2", "Output 3", "Output 4"] (4 realistic possible outputs)
- "correct": "The exact correct output"

EXAMPLES:
[
  {{"type": "mcq_pseudocode", "question": "What will this {lang_focus} code output?\\n\\nfor i in range(3):\\n    print(i * 2)", "options": ["0 2 4", "0\\n2\\n4", "2 4 6", "Error"], "correct": "0\\n2\\n4"}},
  {{"type": "mcq_pseudocode", "question": "What will this {lang_focus} code output?\\n\\nlist1 = [1, 2, 3]\\nlist1.append(4)\\nprint(len(list1))", "options": ["3", "4", "Error", "[1, 2, 3, 4]"], "correct": "4"}},
  {{"type": "mcq_pseudocode", "question": "What will this {lang_focus} code output?\\n\\ndef func(x):\\n    return x + 1\\nprint(func(5))", "options": ["5", "6", "x + 1", "Error"], "correct": "6"}}
]
"""
        elif qtype == 'typing':
            if is_technical:
                prompt = f"""
{context_info}

Generate {count} written response questions for this TECHNICAL candidate profile.
Focus on {complexity} technical scenarios requiring {', '.join(skills[:3])}.
Questions should test their ability to explain technical concepts and approaches at a {seniority_level} level.

REQUIREMENTS:
- Test technical communication and explanation skills
- Relevant to {role} technical responsibilities
- Match {seniority_level} technical expectations

Return ONLY a JSON array. Each object must have:
- "type": "typing"
- "question": "Detailed technical question requiring written explanation"

Example format:
[{{"type": "typing", "question": "As a {seniority_level} {role}, explain how you would approach designing a scalable technical solution for {domain}. Include key technical considerations and trade-offs."}}]
"""
            else:
                prompt = f"""
{context_info}

Generate {count} written response questions for this NON-TECHNICAL candidate profile.
Focus on {complexity} business/professional scenarios requiring {', '.join(skills[:3])}.
Questions should test their ability to explain business concepts, strategies, and approaches at a {seniority_level} level.

REQUIREMENTS:
- Test business communication and strategic thinking skills
- Relevant to {role} professional responsibilities in {domain}
- Match {seniority_level} business expectations
- Focus on industry knowledge, problem-solving, and strategic thinking

Return ONLY a JSON array. Each object must have:
- "type": "typing"
- "question": "Detailed business/professional question requiring written explanation"

Example format:
[{{"type": "typing", "question": "As a {seniority_level} {role}, describe your approach to developing a comprehensive {domain} strategy. What key factors would you consider and how would you measure success?"}}]
"""
        else:  # voice
            if is_technical:
                prompt = f"""
{context_info}

Generate {count} verbal response questions for this TECHNICAL candidate profile.
Focus on {complexity} technical communication scenarios testing {', '.join(skills[:3])}.
Questions should encourage discussion of technical experiences and problem-solving approaches.

REQUIREMENTS:
- Test technical verbal communication skills
- Relevant to {role} and {domain}
- Appropriate for {seniority_level} technical candidate
- Focus on technical challenges, solutions, and experiences

Return ONLY a JSON array. Each object must have:
- "type": "voice"
- "question": "Technical question suitable for verbal response"

Example format:
[{{"type": "voice", "question": "Tell me about a challenging technical {domain} project you worked on. How did you overcome the technical obstacles and what was the outcome?"}}]
"""
            else:
                prompt = f"""
{context_info}

Generate {count} verbal response questions for this NON-TECHNICAL candidate profile.
Focus on {complexity} business/professional communication scenarios testing {', '.join(skills[:3])}.
Questions should encourage discussion of professional experiences, leadership, and strategic thinking.

REQUIREMENTS:
- Test professional verbal communication skills
- Relevant to {role} and {domain}
- Appropriate for {seniority_level} business candidate
- Focus on leadership, teamwork, problem-solving, and business achievements

Return ONLY a JSON array. Each object must have:
- "type": "voice"
- "question": "Professional question suitable for verbal response"

Example format:
[{{"type": "voice", "question": "Describe a time when you had to lead a {domain} initiative or campaign. What challenges did you face and how did you ensure its success?"}}]
"""
        
        try:
            # Add randomization instructions to the prompt
            randomized_prompt = prompt + f"""

CRITICAL: Generate UNIQUE questions that are different from typical interview questions. 
Use creative scenarios, specific examples, and varied question structures.
Session variation ID: {session_id if session_id else random.randint(1000, 9999)}
Add uniqueness by focusing on different aspects of the skills and using fresh examples.
"""
            
            try:
                # Add timeout and better error handling
                print(f"🔄 Generating {count} {qtype} questions via OpenAI...")
                from openai import OpenAI
                client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
                
                response = client.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=[{"role": "user", "content": randomized_prompt}],
                    temperature=0.8  # Increased temperature for more variation
                )
                print(f"✅ OpenAI response received for {qtype} questions")
            except Exception as openai_error:
                print(f"❌ OpenAI API error for {qtype}: {openai_error}")
                openai_error_count += 1
                if openai_error_count >= 3:
                    print("💥 Too many OpenAI errors. Stopping question generation.")
                    break
                continue
            raw_content = response.choices[0].message.content.strip()
            # Clean the response
            sanitized = re.sub(r'[\x00-\x1F\x7F]', '', raw_content)
            # Remove markdown code blocks if present
            sanitized = re.sub(r'```json\s*|\s*```', '', sanitized)
            
            json_match = re.search(r'(\[.*\])', sanitized, re.DOTALL)
            if json_match:
                questions = json.loads(json_match.group(1))
                for q in questions:
                    # Ensure type is set correctly
                    q['type'] = qtype
                    
                    # Validate and fix MCQ and MCQ pseudocode questions
                    if qtype in ['mcq', 'mcq_pseudocode']:
                        # Ensure options exist and are valid
                        if 'options' not in q or not isinstance(q['options'], list) or len(q['options']) < 2:
                            if qtype == 'mcq':
                                q['options'] = ['True', 'False', 'Depends on implementation', 'Not applicable']
                            else:  # mcq_pseudocode
                                q['options'] = ['Prints result', 'Returns value', 'Throws error', 'No output']
                        
                        # Ensure exactly 4 options
                        if len(q['options']) > 4:
                            q['options'] = q['options'][:4]
                        elif len(q['options']) < 4:
                            while len(q['options']) < 4:
                                q['options'].append(f"Option {len(q['options']) + 1}")
                        
                        # Ensure correct answer exists and matches an option
                        if 'correct' not in q or q['correct'] not in q['options']:
                            q['correct'] = q['options'][0]
                    
                    # Validate question exists
                    if 'question' not in q or not q['question'].strip():
                        q['question'] = f"Sample {qtype.replace('_', ' ')} question for {role}"
                
                all_questions.extend(questions)
                print(f"✅ Added {len(questions)} {qtype} questions to pool")
            else:
                openai_error_count += 1
                print(f"❌ OpenAI question generation error for {qtype}: No JSON found.")
                if openai_error_count >= 3:
                    print("💥 Too many OpenAI errors. Cannot generate questions without OpenAI.")
                    break
        except Exception as e:
            openai_error_count += 1
            print(f"❌ OpenAI question generation error for {qtype}: {e}")
            if openai_error_count >= 3:
                print("💥 Too many OpenAI errors. Cannot generate questions without OpenAI.")
                break
        
        # Check total time limit (max 60 seconds)
        if time.time() - start_time > 60:
            print("⏰ Time limit exceeded for OpenAI question generation")
            break
    
    # Return only OpenAI-generated questions (no fallbacks)
    if not all_questions:
        print("❌ No OpenAI questions generated. Returning empty array.")
        return []
    
    # Shuffle and return questions
    random.shuffle(all_questions)
    final_questions = all_questions[:10] if len(all_questions) >= 10 else all_questions
    
    elapsed = time.time() - start_time
    print(f"🎯 Generated {len(final_questions)} OpenAI questions in {elapsed:.1f} seconds")
    # Final validation for MCQ and MCQ pseudocode
    for q in final_questions:
        valid_default = ['True', 'False', 'Maybe', 'Not applicable']
        if q.get('type') == 'mcq':
            # MCQ: always 4 options
            if 'options' not in q or not isinstance(q['options'], list) or len(q['options']) < 2:
                q['options'] = valid_default
            else:
                q['options'] = [str(opt) for opt in q['options'] if isinstance(opt, str) and opt.strip()]
                if len(q['options']) < 2:
                    q['options'] = valid_default
                if len(q['options']) > 4:
                    q['options'] = q['options'][:4]
                while len(q['options']) < 4:
                    q['options'].append(valid_default[len(q['options'])])
            if 'correct' not in q or q['correct'] not in q['options']:
                q['correct'] = q['options'][0]
        elif q.get('type') == 'mcq_pseudocode':
            # MCQ pseudocode: always 4 options, fallback to code-like defaults if missing
            if 'options' not in q or not isinstance(q['options'], list) or len(q['options']) < 2:
                q['options'] = [
                    'class Car: def __init__(self, make, model):',
                    'def Car(make, model):',
                    'class Car(): pass',
                    'Car = {"make": ..., "model": ...}'
                ]
            else:
                q['options'] = [str(opt) for opt in q['options'] if isinstance(opt, str) and opt.strip()]
                if len(q['options']) < 2:
                    q['options'] = [
                        'class Car: def __init__(self, make, model):',
                        'def Car(make, model):',
                        'class Car(): pass',
                        'Car = {"make": ..., "model": ...}'
                    ]
                if len(q['options']) > 4:
                    q['options'] = q['options'][:4]
                while len(q['options']) < 4:
                    q['options'].append(valid_default[len(q['options'])])
            if 'correct' not in q or q['correct'] not in q['options']:
                q['correct'] = q['options'][0]
    # Debug: print all questions and their options
    for idx, q in enumerate(final_questions):
        if q.get('type') in ['mcq', 'mcq_pseudocode']:
            print(f"DEBUG: Q{idx+1} ({q.get('type')}): {q.get('question')} | options: {q.get('options')}")
        else:
            print(f"DEBUG: Q{idx+1} ({q.get('type')}): {q.get('question')}")
    return final_questions

def generate_fast_interview_questions(resume_analysis: Dict, role: str, session_id: int = None) -> List[Dict]:
    """
    FAST OpenAI question generation - single API call for all questions.
    Optimized for speed with 15-second timeout.
    """
    import time
    start_time = time.time()
    
    # Check OpenAI availability first
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not api_key.strip():
        print("❌ ERROR: No OpenAI API key configured.")
        return []
    
    # OpenAI client will be initialized with the API key when needed
    # Remove the old v0.x API key setting that conflicts with new client
    
    # Extract key info
    skills = resume_analysis.get('skills', [])
    domain = resume_analysis.get('domain', 'general')
    experience = resume_analysis.get('experience', 0)
    is_technical = resume_analysis.get('is_technical', False)
    programming_languages = resume_analysis.get('programming_languages', [])
    
    # Debug logging
    print(f"DEBUG: Question generation for role '{role}' - is_technical: {is_technical}")
    print(f"DEBUG: Domain: {domain}, Skills: {skills[:3]}")
    
    # Create single comprehensive prompt with different distributions for technical vs non-technical
    if is_technical:
        question_distribution = """- 2 Multiple Choice Questions (type: "mcq")
- 3 Voice/Verbal Questions (type: "voice")  
- 2 Typing/Written Questions (type: "typing")
- 3 Coding/Pseudocode Questions (type: "mcq_pseudocode")"""
        print("DEBUG: Using TECHNICAL question distribution")
    else:
        question_distribution = """- 5 Multiple Choice Questions (type: "mcq")
- 3 Voice/Verbal Questions (type: "voice")  
- 2 Typing/Written Questions (type: "typing")"""
        print("DEBUG: Using NON-TECHNICAL question distribution (NO pseudocode)")
    
    prompt = f"""
Generate exactly 10 interview questions for a {role} position. 

CANDIDATE PROFILE:
- Role: {role}
- Domain: {domain}  
- Experience: {experience} years
- Key Skills: {', '.join(skills[:5])}
- Technical Role: {'Yes' if is_technical else 'No'}
- Programming Languages: {', '.join(programming_languages[:3]) if programming_languages else 'N/A'}

QUESTION DISTRIBUTION:
{question_distribution}

REQUIREMENTS:
- Make questions relevant to the specific role and experience level
- For MCQ questions: provide exactly 4 options and specify correct answer
- For voice questions: ask open-ended questions suitable for verbal response
- For typing questions: ask for detailed written explanations
- IMPORTANT: {'Generate ONLY the question types listed above. NO coding/pseudocode questions for non-technical roles.' if not is_technical else 'Include coding/pseudocode questions only as specified above.'}
- Return ONLY valid JSON array, no extra text

EXAMPLE FORMAT:
[
  {{"type": "mcq", "question": "What is...", "options": ["A", "B", "C", "D"], "correct": "A"}},
  {{"type": "voice", "question": "Describe your approach to..."}},
  {{"type": "typing", "question": "Explain in detail how you would..."}},
  {{"type": "mcq_pseudocode", "question": "What will this Python code output?\\n\\nfor i in range(2):\\n    print(i + 1)", "options": ["0 1", "1 2", "1\\n2", "2 3"], "correct": "1\\n2"}}
]

Session ID: {session_id or random.randint(1000,9999)} (for uniqueness)
"""

    try:
        print(f"🚀 Fast generating 10 questions via OpenAI for {role}...")
        print(f"DEBUG: OpenAI API key present: {bool(api_key and api_key.strip())}")
        
        # Use OpenAI client properly
        from openai import OpenAI
        client = OpenAI(api_key=api_key)
        
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.8,
            max_tokens=2000  # Limit response size
        )
        
        raw_content = response.choices[0].message.content.strip()
        print(f"DEBUG: OpenAI raw response (first 200 chars): {raw_content[:200]}...")
        
        # Clean and parse JSON
        sanitized = re.sub(r'[\x00-\x1F\x7F]', '', raw_content)
        sanitized = re.sub(r'```json\s*|\s*```', '', sanitized)
        print(f"DEBUG: Sanitized response (first 200 chars): {sanitized[:200]}...")
        
        json_match = re.search(r'(\[.*\])', sanitized, re.DOTALL)
        
        if json_match:
            print(f"DEBUG: JSON match found, length: {len(json_match.group(1))}")
            questions = json.loads(json_match.group(1))
            print(f"DEBUG: Parsed {len(questions)} questions successfully")
            
            # Validate and fix questions
            for q in questions:
                if q.get('type') in ['mcq', 'mcq_pseudocode']:
                    if 'options' not in q or len(q.get('options', [])) < 4:
                        if q.get('type') == 'mcq':
                            q['options'] = ['True', 'False', 'Depends on context', 'Not applicable']
                        else:  # mcq_pseudocode
                            q['options'] = ['Prints output', 'Returns value', 'Throws error', 'No result']
                    if 'correct' not in q or q['correct'] not in q['options']:
                        q['correct'] = q['options'][0]
            
            elapsed = time.time() - start_time
            print(f"✅ Fast generated {len(questions)} questions in {elapsed:.1f}s")
            
            return questions[:10]  # Ensure max 10 questions
        else:
            print("❌ No valid JSON found in OpenAI response")
            print(f"DEBUG: Full sanitized response: {sanitized}")
            return []
            
    except Exception as e:
        elapsed = time.time() - start_time
        print(f"❌ Fast OpenAI generation failed after {elapsed:.1f}s: {e}")
        import traceback
        traceback.print_exc()
        return []

def generate_openai_questions(skills: List[str], domain: str, role: str, is_technical: bool, difficulty: int) -> List[Dict]:
    """
    Generate ALL questions using OpenAI only based on resume analysis
    """
    skills_text = ', '.join(skills[:8])  # Use top 8 skills
    
    # Create context-aware prompt (this function appears incomplete - missing prompt definition)
    prompt = f"Generate interview questions for {role} position with skills: {skills_text}"
    
    try:
        from openai import OpenAI
        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.8
        )
        raw_content = response.choices[0].message.content.strip()
        print(f'DEBUG: OpenAI raw response: {raw_content[:200]}...')
        # Sanitize response: remove control characters that break JSON
        sanitized = re.sub(r'[\x00-\x1F\x7F]', '', raw_content)
        # Extract JSON from sanitized response
        json_match = re.search(r'(\[.*\])', sanitized, re.DOTALL)
        if json_match:
            try:
                questions = json.loads(json_match.group(1))
                # Filter out repeated and irrelevant questions
                seen = set()
                unique_questions = []
                def mentions_skill_or_role(qtext):
                    qtext = qtext.lower()
                    skill_found = any(skill.lower() in qtext for skill in skills)
                    role_found = role.lower() in qtext
                    return skill_found and role_found
                for q in questions:
                    qtext = q.get('question', '').strip().lower()
                    # Remove similar questions (by first 40 chars)
                    sim_key = qtext[:40]
                    if qtext and sim_key not in seen and mentions_skill_or_role(qtext):
                        unique_questions.append(q)
                        seen.add(sim_key)
                if isinstance(unique_questions, list) and len(unique_questions) >= 8:  # At least 8 questions
                    print(f'DEBUG: Successfully generated {len(unique_questions)} unique and relevant questions')
                    return unique_questions[:10]  # Limit to 10
                else:
                    print(f'DEBUG: Invalid questions format or count: {len(unique_questions) if isinstance(unique_questions, list) else "not a list"}')
            except json.JSONDecodeError as e:
                print(f'DEBUG: JSON parse error: {e}')
        else:
            print('DEBUG: No JSON array found in OpenAI response')
    except Exception as e:
        print(f'DEBUG: OpenAI question generation error: {e}')
    # Fallback if OpenAI fails - generate basic questions
    return generate_fallback_questions(skills, domain, role, is_technical)

def generate_fallback_questions(skills: List[str], domain: str, role: str, is_technical: bool) -> List[Dict]:
    # Basic fallback: return generic questions based on technical vs non-technical
    fallback_questions = []
    
    if is_technical:
        # Technical fallback: 2 MCQ, 2 typing, 3 voice, 3 pseudocode
        question_distribution = [
            ('mcq', 2), ('typing', 2), ('voice', 3), ('mcq_pseudocode', 3)
        ]
    else:
        # Non-technical fallback: 5 MCQ, 3 voice, 2 typing
        question_distribution = [
            ('mcq', 5), ('voice', 3), ('typing', 2)
        ]
    
    # Predefined question variations to ensure uniqueness
    mcq_templates = [
        "What is the most important skill for a {role} in {domain}?",
        "Which quality is essential for success as a {role}?",
        "What characteristic defines an effective {role} in {domain}?",
        "Which competency is crucial for {role} professionals?",
        "What attribute is valued most in {domain} {role} positions?"
    ]
    
    pseudocode_templates = [
        {
            "code": "for i in range(3):\n    print(i)",
            "question": "What will this Python code output?",
            "options": ["0 1 2", "1 2 3", "0\n1\n2", "Error"],
            "correct": "0\n1\n2"
        },
        {
            "code": "x = 5\ny = x + 2\nprint(y)",
            "question": "What will this Python code output?", 
            "options": ["5", "7", "2", "Error"],
            "correct": "7"
        },
        {
            "code": "list1 = [1, 2, 3]\nlist1.append(4)\nprint(len(list1))",
            "question": "What will this Python code output?",
            "options": ["3", "4", "[1,2,3,4]", "Error"],
            "correct": "4"
        },
        {
            "code": "def add_one(x):\n    return x + 1\nprint(add_one(5))",
            "question": "What will this Python code output?",
            "options": ["5", "6", "x + 1", "Error"],
            "correct": "6"
        },
        {
            "code": "numbers = [1, 2, 3, 4, 5]\nprint(numbers[2])",
            "question": "What will this Python code output?",
            "options": ["1", "2", "3", "Error"],
            "correct": "3"
        },
        {
            "code": "text = 'Hello'\nprint(text.upper())",
            "question": "What will this Python code output?",
            "options": ["hello", "HELLO", "Hello", "Error"],
            "correct": "HELLO"
        },
        {
            "code": "a = 10\nb = 3\nprint(a // b)",
            "question": "What will this Python code output?",
            "options": ["3", "3.33", "4", "Error"],
            "correct": "3"
        },
        {
            "code": "fruits = ['apple', 'banana']\nfruits.extend(['orange'])\nprint(len(fruits))",
            "question": "What will this Python code output?",
            "options": ["2", "3", "4", "Error"],
            "correct": "3"
        }
    ]
    
    typing_templates = [
        "Describe your experience in {domain}. What makes you suitable for a {role} position?",
        "What interests you about working as a {role} in {domain}? Share your relevant background.",
        "Explain why you chose {domain} and how your skills align with the {role} role.",
        "What motivates you to pursue a career as a {role}? Describe your relevant experience."
    ]
    
    voice_templates = [
        "Tell me about your background and why you're interested in {domain}.",
        "Share your experience that led you to pursue a {role} career.",
        "Describe what excites you about working in {domain} as a {role}.",
        "Walk me through your journey toward becoming a {role}."
    ]
    
    for qtype, count in question_distribution:
        for i in range(count):
            if qtype == 'mcq':
                template = mcq_templates[i % len(mcq_templates)]
                fallback_questions.append({
                    'type': 'mcq',
                    'difficulty': 'easy',
                    'question': f"[Fallback {i+1}] " + template.format(role=role, domain=domain),
                    'options': skills[:4] if len(skills) >= 4 else ['Communication', 'Problem Solving', 'Teamwork', 'Leadership'],
                    'correct': skills[0] if skills else 'Communication'
                })
            elif qtype == 'mcq_pseudocode':
                template = pseudocode_templates[i % len(pseudocode_templates)]
                fallback_questions.append({
                    'type': 'mcq_pseudocode',
                    'difficulty': 'easy',
                    'question': f"{template['question']}\n\n{template['code']}",
                    'options': template['options'],
                    'correct': template['correct']
                })
            elif qtype == 'typing':
                template = typing_templates[i % len(typing_templates)]
                fallback_questions.append({
                    'type': 'typing',
                    'difficulty': 'easy',
                    'question': f"[Response {i+1}] " + template.format(role=role, domain=domain)
                })
            elif qtype == 'voice':
                template = voice_templates[i % len(voice_templates)]
                fallback_questions.append({
                    'type': 'voice',
                    'difficulty': 'easy',
                    'question': f"[Voice {i+1}] " + template.format(role=role, domain=domain)
                })
    
    return fallback_questions


def generate_fallback_questions_comprehensive(resume_analysis: Dict, role: str, difficulty: int = 1) -> List[Dict]:
    """
    Generate comprehensive fallback questions when OpenAI is not available
    """
    is_technical = resume_analysis.get('is_technical', False)
    skills = resume_analysis.get('skills', ['Communication', 'Problem Solving', 'Teamwork', 'Leadership'])
    domain = resume_analysis.get('domain', 'general')
    programming_languages = resume_analysis.get('programming_languages', [])
    
    questions = []
    
    if is_technical:
        # Technical role: 2 MCQ, 2 typing, 3 voice, 3 pseudocode
        
        # 2 MCQ questions
        questions.extend([
            {
                'type': 'mcq',
                'question': f'What is the most important skill for a {role}?',
                'options': skills[:4] if len(skills) >= 4 else ['Technical expertise', 'Problem solving', 'Communication', 'Teamwork'],
                'correct': skills[0] if skills else 'Technical expertise'
            },
            {
                'type': 'mcq', 
                'question': f'Which technology is commonly used in {domain}?',
                'options': programming_languages[:4] if len(programming_languages) >= 4 else ['Python', 'JavaScript', 'Java', 'C++'],
                'correct': programming_languages[0] if programming_languages else 'Python'
            }
        ])
        
        # 3 MCQ Pseudocode questions
        questions.extend([
            {
                'type': 'mcq_pseudocode',
                'question': 'What is the output of this code?\n\nprint("Hello World")',
                'options': ['Hello World', 'Error', 'None', 'print("Hello World")'],
                'correct': 'Hello World'
            },
            {
                'type': 'mcq_pseudocode',
                'question': 'What is the output?\n\nx = 5\ny = 3\nprint(x + y)',
                'options': ['8', '53', 'Error', 'None'],
                'correct': '8'
            },
            {
                'type': 'mcq_pseudocode',
                'question': 'What does this code do?\n\nfor i in range(3):\n    print(i)',
                'options': ['Prints 0, 1, 2', 'Prints 1, 2, 3', 'Error', 'Infinite loop'],
                'correct': 'Prints 0, 1, 2'
            }
        ])
        
        # 2 Typing questions
        questions.extend([
            {
                'type': 'typing',
                'question': f'Describe your experience with {domain} development. What technologies have you worked with?'
            },
            {
                'type': 'typing',
                'question': f'Explain a challenging technical problem you solved as a {role}. What was your approach?'
            }
        ])
        
        # 3 Voice questions
        questions.extend([
            {
                'type': 'voice',
                'question': f'Tell me about your background in {domain} and why you want to work as a {role}.'
            },
            {
                'type': 'voice',
                'question': 'Describe a project you\'re proud of and your role in its success.'
            },
            {
                'type': 'voice',
                'question': 'What are your career goals and how does this position fit into them?'
            }
        ])
        
    else:
        # Non-technical role: 5 MCQ, 3 voice, 2 typing
        
        # 5 MCQ questions
        questions.extend([
            {
                'type': 'mcq',
                'question': f'What is the most important quality for a {role}?',
                'options': ['Communication', 'Leadership', 'Organization', 'Creativity'],
                'correct': 'Communication'
            },
            {
                'type': 'mcq',
                'question': f'In {domain}, what is typically the biggest challenge?',
                'options': ['Time management', 'Resource allocation', 'Team coordination', 'Quality control'],
                'correct': 'Time management'
            },
            {
                'type': 'mcq',
                'question': 'What is the best approach to handle conflicts in a team?',
                'options': ['Open communication', 'Avoid confrontation', 'Manager intervention', 'Formal procedures'],
                'correct': 'Open communication'
            },
            {
                'type': 'mcq',
                'question': f'Which skill is most valuable for {domain} professionals?',
                'options': skills[:4] if len(skills) >= 4 else ['Analytical thinking', 'Customer focus', 'Adaptability', 'Initiative'],
                'correct': skills[0] if skills else 'Analytical thinking'
            },
            {
                'type': 'mcq',
                'question': 'How do you prioritize tasks when everything seems urgent?',
                'options': ['By deadline', 'By importance', 'By complexity', 'By stakeholder'],
                'correct': 'By importance'
            }
        ])
        
        # 2 Typing questions
        questions.extend([
            {
                'type': 'typing',
                'question': f'Describe your experience in {domain}. What makes you a good fit for the {role} position?'
            },
            {
                'type': 'typing',
                'question': f'What strategies would you use to succeed as a {role} in our organization?'
            }
        ])
        
        # 3 Voice questions
        questions.extend([
            {
                'type': 'voice',
                'question': f'Tell me about yourself and why you\'re interested in the {role} position.'
            },
            {
                'type': 'voice',
                'question': 'Describe a challenging situation you faced at work and how you handled it.'
            },
            {
                'type': 'voice',
                'question': 'Where do you see yourself in 5 years and how does this role help you get there?'
            }
        ])
    
    print(f"DEBUG: Generated {len(questions)} fallback questions for {role} ({domain})")
    return questions


def get_adaptive_questions(session, total_questions=10):
    """
    Generate FRESH questions using OpenAI ONLY. Each session gets unique questions.
    No fallback questions, no reusing previous questions.
    """
    print(f'DEBUG: get_adaptive_questions called for session {session.id}')
    
    # Analyze the resume to determine the type and extract skills
    try:
        resume_analysis = extract_skills_and_determine_type(session.resume.content)
        print(f'DEBUG: Resume analysis successful: {resume_analysis}')
    except Exception as e:
        print(f'DEBUG: Resume analysis failed: {e}')
        resume_analysis = {'domain': 'general', 'skills': [], 'is_technical': False, 'experience': 0}
    
    # Set primary language/domain for session tracking
    session.primary_language = resume_analysis['domain']
    session.save()
    
    # Always generate fresh questions - no reuse of previous questions
    print(f'DEBUG: Generating FRESH questions for new session {session.id}')
    
    # Add timestamp-based seed for maximum randomization
    import time
    random_seed = int(time.time() * 1000) % 10000  # Use current time for randomization
    
    # Generate questions using FAST OpenAI method (single API call)
    print(f'DEBUG: About to call generate_fast_interview_questions with role: {session.role}')
    questions = generate_fast_interview_questions(
        resume_analysis, 
        session.role, 
        session.id + random_seed  # Add randomization to session_id
    )
    print(f'DEBUG: generate_fast_interview_questions returned: {type(questions)}')
    
    if not isinstance(questions, list):
        print(f'DEBUG: Questions is not a list, converting: {type(questions)}')
        questions = []
    print(f'DEBUG: Generated {len(questions)} questions of types: {[q.get("type") for q in questions] if questions else []}')

    # Return only OpenAI questions - no filtering, no fallback, no reuse prevention
    if not questions:
        print(f'ERROR: OpenAI failed to generate questions for session {session.id}')
        return []
    
    # Shuffle questions for variety
    import random
    random.shuffle(questions)
    final_questions = questions[:total_questions]

    # If not enough questions, do NOT add fallback; treat as error
    if len(final_questions) < total_questions:
        print(f'ERROR: OpenAI did not generate enough questions ({len(final_questions)} of {total_questions}). Returning empty list to trigger error.')
        return []

    print(f'DEBUG: Returning {len(final_questions)} OpenAI questions')
    # Debug: Show question types distribution
    type_counts = {}
    for q in final_questions:
        qtype = q.get('type', 'unknown')
        type_counts[qtype] = type_counts.get(qtype, 0) + 1
    print(f'DEBUG: Question type distribution: {type_counts}')

    return final_questions