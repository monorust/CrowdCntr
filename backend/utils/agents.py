import httpx
import os
from typing import List, Dict
from collections import Counter
import json

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://ollama:11434")
MODEL_NAME = os.getenv("OLLAMA_MODEL", "phi3:mini")

# Limit concurrent Ollama requests to prevent overwhelming the model
_ollama_semaphore = None

def get_ollama_semaphore():
    global _ollama_semaphore
    if _ollama_semaphore is None:
        import asyncio
        _ollama_semaphore = asyncio.Semaphore(2)  # Max 2 concurrent requests
    return _ollama_semaphore

async def call_ollama(prompt: str, timeout: float = 90.0) -> str:
    """
    Call Ollama API with a prompt.
    First call may take longer as model loads into memory.
    Uses semaphore to limit concurrent requests.
    """
    sem = get_ollama_semaphore()
    async with sem:  # Limit concurrent requests
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                print(f"[Ollama] Calling {OLLAMA_URL} with model {MODEL_NAME}")
                response = await client.post(
                    f"{OLLAMA_URL}/api/generate",
                    json={
                        "model": MODEL_NAME,
                        "prompt": prompt,
                        "stream": False,
                        "options": {
                            "temperature": 0.7,
                            "num_predict": 150
                        }
                    }
                )
                print(f"[Ollama] Response status: {response.status_code}")
                
                if response.status_code != 200:
                    error_text = response.text
                    print(f"[Ollama] Error response: {error_text}")
                    raise Exception(f"Ollama returned status {response.status_code}: {error_text}")
                
                result = response.json()
                response_text = result.get("response", "")
                print(f"[Ollama] Response received: {len(response_text)} chars")
                return response_text
        except httpx.ConnectError as e:
            print(f"[Ollama] Connection error: {e}")
            raise Exception(f"Cannot connect to Ollama at {OLLAMA_URL}. Is Ollama running?")
        except httpx.TimeoutException as e:
            print(f"[Ollama] Timeout after {timeout}s")
            raise Exception(f"Ollama request timed out after {timeout}s")
        except Exception as e:
            print(f"[Ollama] Error: {type(e).__name__}: {str(e)}")
            raise

class PacerAgent:
    async def analyze(self, reactions: List[Dict]) -> str:
        reaction_counts = Counter(r['type'] for r in reactions)
        total = sum(reaction_counts.values())
        
        if total == 0:
            return "No reactions yet. Audience may be focused or waiting for interaction."
        
        prompt = f"""Analyze these audience reactions:
Speed Up: {reaction_counts.get('speed_up', 0)}
Slow Down: {reaction_counts.get('slow_down', 0)}
Show Code: {reaction_counts.get('show_code', 0)}
I'm Lost: {reaction_counts.get('lost', 0)}

Provide ONE clear suggestion for the presenter in simple English. Around 180 characters long. No special characters or punctuation except periods. Be direct."""
        
        try:
            response = await call_ollama(prompt)
            print(f"PacerAgent received response: {response[:100]}...")
            # Clean response: remove special characters, limit length
            cleaned = ''.join(c for c in response if c.isalnum() or c in ' .')
            cleaned = cleaned.strip()[:180]
            return cleaned if cleaned else "Continue at your current pace"
        except Exception as e:
            print(f"PacerAgent error: {type(e).__name__}: {str(e)}")
            # Fallback logic with single suggestion based on reaction counts
            speed_up = reaction_counts.get('speed_up', 0)
            slow_down = reaction_counts.get('slow_down', 0)
            lost = reaction_counts.get('lost', 0)
            show_code = reaction_counts.get('show_code', 0)
            
            # Find dominant reaction
            max_count = max(speed_up, slow_down, lost, show_code)
            
            if max_count == 0:
                return "Engagement is steady. Continue at current pace."
            elif speed_up == max_count and speed_up > 2:
                return "Many want you to speed up. Move through material faster."
            elif slow_down == max_count and slow_down > 2:
                return "Several asking to slow down. Take more time explaining."
            elif lost == max_count and lost > 2:
                return "Some are lost. Review the last concept before moving forward."
            elif show_code == max_count and show_code > 2:
                return "Multiple requests for code examples. Show implementation."
            else:
                return "Mixed reactions detected. Check in with your audience."

class QuestionAgent:
    async def cluster(self, questions: List[str]) -> List[str]:
        if len(questions) == 0:
            return []
        
        if len(questions) <= 3:
            return questions[:3]
        
        try:
            prompt = f"""Cluster these questions and identify the top 3 most common themes.
Return only 3 representative questions in simple English, one per line. No special characters.

{chr(10).join(f"{q}" for q in questions)}"""
            
            response = await call_ollama(prompt)
            print(f"QuestionAgent received response: {response[:100]}...")
            
            # Clean and extract questions
            lines = [line.strip('- ').strip() for line in response.split('\n') if line.strip()]
            cleaned_questions = []
            
            for line in lines[:3]:
                # Remove special characters except spaces and basic punctuation
                cleaned = ''.join(c for c in line if c.isalnum() or c in ' .?')
                cleaned = cleaned.strip()
                if cleaned:
                    cleaned_questions.append(cleaned)
            
            return cleaned_questions[:3] if cleaned_questions else questions[:3]
        except Exception as e:
            print(f"QuestionAgent error: {type(e).__name__}: {str(e)}")
            # Return first 3 questions, cleaned
            return [
                ''.join(c for c in q if c.isalnum() or c in ' .?').strip()
                for q in questions[:3]
            ]

class EmotionAgent:
    """
    Analyzes emotions from audience questions in two phases:
    1. Per-question analysis: Analyze each question individually for emotions
    2. Global analysis: Generate summary from aggregated percentages
    """
    
    async def analyze_question(self, question: str) -> Dict[str, int]:
        """
        Analyze a single question and return emotion percentages.
        
        Args:
            question: The question text to analyze
            
        Returns:
            Dictionary with emotion percentages (interested, confused, frustrated, excited)
            Each value is 0-100, totaling 100
        """
        try:
            prompt = f"""Analyze this question and determine the emotion percentages.
Return ONLY 4 numbers separated by commas (interested, confused, frustrated, excited).
Numbers must be 0-100 and should total 100.

Question: "{question}"

Example response: 40,30,20,10
Response:"""
            
            response = await call_ollama(prompt, timeout=30.0)
            print(f"[EmotionAgent] Analyzing: {question[:50]}...")
            
            # Parse response - expect format: "40,30,20,10"
            numbers = [int(n.strip()) for n in response.strip().split(',') if n.strip().isdigit()]
            
            if len(numbers) >= 4:
                # Normalize to ensure they sum to 100
                total = sum(numbers[:4])
                if total > 0:
                    normalized = [int((n / total) * 100) for n in numbers[:4]]
                    # Ensure exactly 100 by adjusting the first value
                    diff = 100 - sum(normalized)
                    normalized[0] += diff
                    
                    return {
                        "interested": normalized[0],
                        "confused": normalized[1],
                        "frustrated": normalized[2],
                        "excited": normalized[3]
                    }
        except Exception as e:
            print(f"[EmotionAgent] Error analyzing question: {type(e).__name__}: {str(e)}")
        
        # Fallback: Use keyword-based analysis
        return self._fallback_analyze_question(question)
    
    def _fallback_analyze_question(self, question: str) -> Dict[str, int]:
        """
        Fallback emotion analysis using keyword matching.
        Used when AI analysis fails.
        """
        q_lower = question.lower()
        
        # Initialize scores
        scores = {
            "interested": 0,
            "confused": 0,
            "frustrated": 0,
            "excited": 0
        }
        
        # Interested keywords
        if any(word in q_lower for word in ['how', 'what', 'why', 'can you', 'could you', 'explain', 'tell me']):
            scores["interested"] = 60
        
        # Confused keywords
        if any(word in q_lower for word in ['confused', 'lost', "don't understand", "don't get", 'unclear', 'what do you mean', "didn't understand"]):
            scores["confused"] = 70
        
        # Frustrated keywords
        if any(word in q_lower for word in ['slow', 'fast', 'again', 'repeat', 'too quick', 'too slow', 'wait']):
            scores["frustrated"] = 65
        
        # Excited keywords
        if any(word in q_lower for word in ['great', 'cool', 'awesome', 'amazing', 'love', 'excellent', 'perfect', 'thanks']):
            scores["excited"] = 75
        
        # If no keywords matched, default to interested
        if sum(scores.values()) == 0:
            scores["interested"] = 100
        else:
            # Normalize to 100
            total = sum(scores.values())
            scores = {k: int((v / total) * 100) for k, v in scores.items()}
            
            # Ensure exactly 100
            diff = 100 - sum(scores.values())
            scores["interested"] += diff
        
        return scores
    
    async def generate_summary(self, aggregated_percentages: Dict[str, int]) -> str:
        """
        Generate a summary based on aggregated emotion percentages.
        
        Args:
            aggregated_percentages: Dictionary with emotion percentages
            
        Returns:
            Human-readable summary of the audience emotional state
        """
        try:
            prompt = f"""Based on these aggregated audience emotion percentages, provide a brief insight for the presenter.

Interested: {aggregated_percentages['interested']}%
Confused: {aggregated_percentages['confused']}%
Frustrated: {aggregated_percentages['frustrated']}%
Excited: {aggregated_percentages['excited']}%

Provide ONE clear insight in simple English. Maximum 100 characters. No special characters except periods.
Example: "Audience is highly engaged but showing some confusion"
Response:"""
            
            response = await call_ollama(prompt, timeout=30.0)
            print(f"[EmotionAgent] Generated summary: {response[:100]}...")
            
            # Clean response
            cleaned = ''.join(c for c in response if c.isalnum() or c in ' .')
            cleaned = cleaned.strip()[:100]
            
            return cleaned if cleaned else self._fallback_summary(aggregated_percentages)
            
        except Exception as e:
            print(f"[EmotionAgent] Error generating summary: {type(e).__name__}: {str(e)}")
            return self._fallback_summary(aggregated_percentages)
    
    def _fallback_summary(self, percentages: Dict[str, int]) -> str:
        """Generate summary without AI based on dominant emotion"""
        dominant = max(percentages, key=percentages.get)
        value = percentages[dominant]
        
        summaries = {
            "interested": f"Audience is curious and engaged ({value}% interested)",
            "confused": f"Some confusion detected in questions ({value}% confused)",
            "frustrated": f"Audience showing signs of frustration ({value}% frustrated)",
            "excited": f"High enthusiasm and excitement ({value}% excited)"
        }
        
        return summaries.get(dominant, "Analyzing audience emotions")
    
    async def update_incremental(self, question: str, current_emotions: Dict) -> Dict:
        """
        Update emotion percentages incrementally based on a single new question.
        Uses a weighted average: 90% current state + 10% new question analysis.
        """
        try:
            prompt = f"""Analyze this single question and return emotion percentages:
Interested, Confused, Frustrated, Excited

Question: {question}

Return format: 40,30,10,20|Simple phrase analysis in plain English
Example: 60,20,10,10|Highly interested question"""
            
            response = await call_ollama(prompt)
            print(f"EmotionAgent incremental response: {response[:100]}...")
            
            if '|' in response:
                numbers_part, summary = response.split('|', 1)
                numbers = [int(n.strip()) for n in numbers_part.split(',') if n.strip().isdigit()]
                
                if len(numbers) >= 4:
                    # Apply weighted average: 90% current + 10% new
                    new_interested = int(current_emotions["interested"] * 0.9 + numbers[0] * 0.1)
                    new_confused = int(current_emotions["confused"] * 0.9 + numbers[1] * 0.1)
                    new_frustrated = int(current_emotions["frustrated"] * 0.9 + numbers[2] * 0.1)
                    new_excited = int(current_emotions["excited"] * 0.9 + numbers[3] * 0.1)
                    
                    # Normalize to ensure sum is 100
                    total = new_interested + new_confused + new_frustrated + new_excited
                    if total > 0:
                        new_interested = int((new_interested / total) * 100)
                        new_confused = int((new_confused / total) * 100)
                        new_frustrated = int((new_frustrated / total) * 100)
                        new_excited = 100 - new_interested - new_confused - new_frustrated
                    
                    # Generate summary based on dominant emotion
                    percentages = {
                        "interested": new_interested,
                        "confused": new_confused,
                        "frustrated": new_frustrated,
                        "excited": new_excited
                    }
                    
                    dominant = max(percentages, key=percentages.get)
                    summaries = {
                        "interested": "Audience is curious and engaged",
                        "confused": "Some confusion detected in questions",
                        "frustrated": "Audience showing signs of frustration",
                        "excited": "High enthusiasm and excitement"
                    }
                    
                    return {
                        **percentages,
                        "summary": summaries[dominant]
                    }
        except Exception as e:
            print(f"EmotionAgent incremental error: {type(e).__name__}: {str(e)}")
            pass
        
        # Fallback: use keyword-based analysis
        question_lower = question.lower()
        
        # Determine emotion scores for this question (0-100)
        interested_score = 0
        confused_score = 0
        frustrated_score = 0
        excited_score = 0
        
        if any(word in question_lower for word in ['how', 'what', 'why', 'can you', 'could you', 'explain']):
            interested_score = 70
        if any(word in question_lower for word in ['confused', 'lost', 'understand', "don't get", "didn't understand"]):
            confused_score = 70
        if any(word in question_lower for word in ['slow', 'fast', 'again', 'repeat', 'wait']):
            frustrated_score = 70
        if any(word in question_lower for word in ['great', 'cool', 'awesome', 'amazing', 'love', 'excellent']):
            excited_score = 70
        
        # If no keywords matched, assume interested
        if interested_score + confused_score + frustrated_score + excited_score == 0:
            interested_score = 60
        
        # Normalize scores
        total_score = interested_score + confused_score + frustrated_score + excited_score
        if total_score > 0:
            interested_score = int((interested_score / total_score) * 100)
            confused_score = int((confused_score / total_score) * 100)
            frustrated_score = int((frustrated_score / total_score) * 100)
            excited_score = 100 - interested_score - confused_score - frustrated_score
        
        # Apply weighted average: 90% current + 10% new
        new_interested = int(current_emotions["interested"] * 0.9 + interested_score * 0.1)
        new_confused = int(current_emotions["confused"] * 0.9 + confused_score * 0.1)
        new_frustrated = int(current_emotions["frustrated"] * 0.9 + frustrated_score * 0.1)
        new_excited = int(current_emotions["excited"] * 0.9 + excited_score * 0.1)
        
        # Normalize to ensure sum is 100
        total = new_interested + new_confused + new_frustrated + new_excited
        if total > 0:
            new_interested = int((new_interested / total) * 100)
            new_confused = int((new_confused / total) * 100)
            new_frustrated = int((new_frustrated / total) * 100)
            new_excited = 100 - new_interested - new_confused - new_frustrated
        
        # Generate summary based on dominant emotion
        percentages = {
            "interested": new_interested,
            "confused": new_confused,
            "frustrated": new_frustrated,
            "excited": new_excited
        }
        
        dominant = max(percentages, key=percentages.get)
        summaries = {
            "interested": "Audience is curious and engaged",
            "confused": "Some confusion detected in questions",
            "frustrated": "Audience showing signs of frustration",
            "excited": "High enthusiasm and excitement"
        }
        
        return {
            **percentages,
            "summary": summaries[dominant]
        }
