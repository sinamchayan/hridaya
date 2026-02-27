import os
import json
import joblib
import torch
import librosa
import numpy as np
import tempfile
import re
import chromadb
import traceback
import warnings
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from transformers import pipeline
from google import genai
from google.genai import types
from typing import List, Dict, Optional
from datetime import datetime

# Filter warnings
warnings.filterwarnings("ignore", category=FutureWarning, module="librosa")

# 1. SETUP & CONFIGURATION

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

API_KEY = "AIzaSyB_jnbJYuu1efQOOX2eYUeSHIfuWWKEHeY"
MODEL_NAME = "models/gemma-3-27b-it" 

EMOTIONS = ["neutral", "anger", "disgust", "fear", "happiness", "sadness", "surprise"]
POSITIVE_VALENCE = ["happiness", "surprise", "neutral"]
NEGATIVE_VALENCE = ["anger", "disgust", "fear", "sadness"]

try:
    chroma_client = chromadb.PersistentClient(path="./rag_db")
    collection = chroma_client.get_collection(name="wellness_interventions")
    print("✅ RAG Database Connected.")
except:
    collection = None

print("🧠 Initializing Neural Ninjas Intelligence...")
try:
    roberta = pipeline("text-classification", model="./production_emotion_model", top_k=None)
    audio_brain = joblib.load("./audio_emotion_model.pkl")
    print("✅ Local AI Models Loaded.")
except Exception as e:
    print(f"⚠️ Local AI Load Failed: {e}")
    roberta = None
    audio_brain = None

sessions = {}

# 2. CORE UTILITIES

async def generate_clinical_summary(client, history, schedule):
    """Generates structured extracted insights for the dashboard."""
    history_str = "\n".join([f"U: {h['u']} | B: {h['b']}" for h in history])
    prompt = f"""You are a Clinical Data Analyst. 
    Analyze the following therapy session history and user schedule.
    
    SCHEDULE: {schedule}
    HISTORY: {history_str}
    
    TASK: Provide a JSON object with three keys:
    1. 'triggers': Points that caused negative emotions/stress.
    2. 'happy_moments': Specific highlights or achievements that boosted the user's mood.
    3. 'suggestions': One actionable wellness tip for tomorrow based on this data.
    
    Constraint: Keep each value under 25 words. Return ONLY the raw JSON."""
    
    try:
        res = client.models.generate_content(model=MODEL_NAME, contents=prompt, config=types.GenerateContentConfig(response_mime_type="application/json"))
        return json.loads(res.text)
    except:
        return {
            "triggers": "General stressors detected in session.",
            "happy_moments": "Positive reflections noted in conversation.",
            "suggestions": "Maintain your current routine and practice mindful breathing."
        }

def save_conversation_log(session_id, history, schedule, emo_scores, summary_obj):
    log_dir = "./patient_logs"
    if not os.path.exists(log_dir): os.makedirs(log_dir, exist_ok=True)
    timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
    
    # JSON Log for Dashboard 
    json_filename = f"{log_dir}/Data_{session_id}_{timestamp}.json"
    with open(json_filename, "w", encoding="utf-8") as f:
        data = {
            "session_id": session_id,
            "timestamp": timestamp,
            "schedule": schedule,
            "emo_scores": emo_scores,
            "ai_insights": summary_obj,
            "summary_text": history[-1]['b'] if history else ""
        }
        json.dump(data, f)
    return json_filename

def extract_audio_features(file_path):
    try:
        y, sr = librosa.load(file_path, sr=16000)
        if len(y) < 2048:
            y = np.pad(y, (0, 2048 - len(y)), mode='constant')
        mfccs = np.mean(librosa.feature.mfcc(y=y, sr=sr, n_mfcc=40).T, axis=0)
        stft = np.abs(librosa.stft(y))
        chroma = np.mean(librosa.feature.chroma_stft(S=stft, sr=sr).T, axis=0)
        mel = np.mean(librosa.feature.melspectrogram(y=y, sr=sr).T, axis=0)
        return np.hstack((mfccs, chroma, mel))
    except: return None

# 3. MAIN CHAT ENDPOINT

@app.post("/chat")
async def chat_endpoint(
    session_id: str = Form(...),
    text: Optional[str] = Form(None),
    audio: Optional[UploadFile] = File(None),
    is_extra_phase: bool = Form(False)
):
    if session_id not in sessions:
        sessions[session_id] = {"history": [], "turns": 1, "extra_turns": 0, "schedule": "", "emo_scores": []}
    
    sess = sessions[session_id]
    client = genai.Client(api_key=API_KEY)
    
    if (not is_extra_phase and sess["turns"] > 11) or (is_extra_phase and sess["extra_turns"] >= 5):
         return {"response": "Session is concluded.", "concluded": True}

    raw_text = text if text else ""
    history_str = "\n".join([f"U: {h['u']} | B: {h['b']}" for h in sess["history"][-2:]])

    # --- TURN 1: SCHEDULE COLLECTION ---
    if sess["turns"] == 1 and not is_extra_phase:
        sess["schedule"] = raw_text
        sess["turns"] += 1
        prompt = f"The user shared this schedule: {raw_text}. Briefly acknowledge and ask first about what was the best part of the day even if there was none, any moment that made the user happy (Turn 2/11). Max 40 words. DO NOT explain your instructions, JUST output the response."
        response = client.models.generate_content(model=MODEL_NAME, contents=prompt)
        ai_reply = response.text.strip()
        sess["history"].append({"u": raw_text, "b": ai_reply, "e": "neutral"})
        sess["emo_scores"].append({"turn": 1, "scores": {e: 0.0 for e in EMOTIONS}, "emotion": "neutral"})
        return {"response": ai_reply, "emotion": "neutral", "current_turn": 2, "is_final": False, "transcribed_text": raw_text}

    # --- TURNS 2-11: MULTIMODAL FUSION ---
    res_prompt = f"Resolve context for '{raw_text}' using HISTORY: {history_str} and SCHEDULE: {sess['schedule']}. Return JSON with 'resolved_text' and scores for {EMOTIONS} CONSTRAINT : Maintain the user's tone and emotions, do not exaggerate anything just resolve pronouns such as 'this', 'that', 'such'."
    try:
        res = client.models.generate_content(model=MODEL_NAME, contents=res_prompt, config=types.GenerateContentConfig(response_mime_type="application/json"))
        gemma_data = json.loads(res.text)
        processed_text = gemma_data.get("resolved_text", raw_text)
        gemma_scores = gemma_data.get("scores", {e: 0.1 for e in EMOTIONS})
    except:
        processed_text = raw_text
        gemma_scores = {e: 0.1 for e in EMOTIONS}

    roberta_scores = {e: 0.0 for e in EMOTIONS}
    if roberta:
        r_res = roberta(processed_text)[0]
        roberta_scores = {r['label']: r['score'] for r in r_res}
    
    top_rob = max(roberta_scores, key=roberta_scores.get)
    top_gem = max(gemma_scores, key=gemma_scores.get)
    is_conflict = (top_rob in POSITIVE_VALENCE and top_gem in NEGATIVE_VALENCE)
    tw_rob, tw_gem = (0.10, 0.90) if is_conflict else (0.70, 0.30)
    fused_text_scores = {e: (roberta_scores.get(e, 0.0) * tw_rob) + (gemma_scores.get(e, 0.0) * tw_gem) for e in EMOTIONS}

    final_scores = fused_text_scores
    if audio and audio_brain:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp:
            tmp.write(await audio.read())
            tmp_path = tmp.name
        features = extract_audio_features(tmp_path)
        if features is not None:
            probs = audio_brain.predict_proba(features.reshape(1, -1))[0]
            audio_raw_scores = {emo: float(p) for emo, p in zip(audio_brain.classes_, probs)}
            final_scores = {e: (fused_text_scores[e] * 0.3) + (audio_raw_scores[e] * 0.7) for e in EMOTIONS}
        os.remove(tmp_path)

    detected_emotion = max(final_scores, key=final_scores.get)
    sess["emo_scores"].append({"turn": sess["turns"], "scores": final_scores, "emotion": detected_emotion})
    
    if is_extra_phase: sess["extra_turns"] += 1
    else: sess["turns"] += 1
    
    current_count = sess["extra_turns"] if is_extra_phase else sess["turns"]
    is_final_turn = (not is_extra_phase and current_count == 11) or (is_extra_phase and current_count == 5)

    phase_instruction = "ask open-ended questions about what was good about the user's day" if current_count <= 6 else "ask something bad or challenging"
    
    final_prompt = f"""User Input: "{processed_text}"
    Detected Emotion: {detected_emotion.upper()}
    Schedule: {sess['schedule']}
    
    Task: Respond with professional clinical empathy. Address any hidden sarcasm or pain detected. Questions should only be answerable in a descriptive manner.
    One open-ended question only (not answerable in yes or no). You have 10 questions numbered from 2 i.e,(2-11). 
    Ask ONLY the question appropriate for current Turn {current_count}. 
    
    IF IS_FINAL_TURN=True:
    DO NOT ask a question. Provide a short 2-sentence emotional summary, one short wellness exercise, and a goal for tomorrow.

    CONSTRAINT: Do NOT ask repetetive questions. Ask one question at a time. Respond ONLY with the dialogue. DO NOT explain your instructions. Do not include the number count in response. 
    IS_FINAL_TURN: {is_final_turn} | Current turn: {current_count}"""

    response = client.models.generate_content(model=MODEL_NAME, contents=final_prompt)
    ai_reply = response.text.strip()
    
    sess["history"].append({"u": processed_text, "b": ai_reply, "e": detected_emotion})
    
    if is_final_turn:
        # ASYNC extraction of summary fields for Streamlit
        summary_obj = await generate_clinical_summary(client, sess["history"], sess["schedule"])
        save_conversation_log(session_id, sess["history"], sess["schedule"], sess["emo_scores"], summary_obj)

    return {
        "response": ai_reply, 
        "emotion": detected_emotion, 
        "current_turn": current_count, 
        "is_final": is_final_turn,
        "analytics": sess["emo_scores"],
        "transcribed_text": processed_text
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)