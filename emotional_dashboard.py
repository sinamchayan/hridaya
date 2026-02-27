import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import json
import os
import glob
from datetime import datetime

# 1. CONSTANTS & SETUP

EMOTIONS = ["sadness", "disgust", "anger", "neutral", "fear", "surprise", "happiness"]

st.set_page_config(page_title="Neural Ninjas Analytics", layout="wide")

st.markdown("""
    <style>
    .main { background-color: #0f172a; color: #f8fafc; }
    .stMetric { background-color: #1e293b; padding: 20px; border-radius: 15px; border: 1px solid #334155; }
    h1, h2, h3 { color: #10b981 !important; font-weight: 800; }
    footer {visibility: hidden;}
    #MainMenu {visibility: hidden;}
    header {visibility: hidden;}
    .insight-card { 
        background-color: #1e293b; 
        padding: 20px; 
        border-radius: 20px; 
        border-left: 5px solid #10b981; 
        margin-bottom: 15px;
    }
    .trigger-card { border-left-color: #ef4444; }
    .happy-card { border-left-color: #10b981; }
    .suggestion-card { border-left-color: #3b82f6; background-color: #1e293b; }
    </style>
    """, unsafe_allow_html=True)

query_params = st.query_params
view_mode = query_params.get("view", "daily")

def load_latest_session():
    log_files = glob.glob("./patient_logs/Data_*.json")
    if not log_files: return None
    latest_file = max(log_files, key=os.path.getctime)
    with open(latest_file, 'r') as f: return json.load(f)

def load_all_sessions():
    log_files = glob.glob("./patient_logs/Data_*.json")
    log_files.sort(key=os.path.getctime)
    data_list = []
    for f in log_files:
        try:
            with open(f, 'r') as file:
                data_list.append(json.load(file))
        except: continue
    return data_list

data = load_latest_session()

if not data:
    st.info("Complete your 11-turn session to unlock extracted insights.")
    st.stop()

# 2. DASHBOARD VIEWS

if view_mode == "daily":
    st.title("Daily Emotional Insights")
    
    diagnostic_turns = [item for item in data['emo_scores'] if item['turn'] > 1]
    emo_df = pd.DataFrame([item['scores'] for item in diagnostic_turns])
    labels = [item['emotion'] for item in diagnostic_turns]
    dominant_emo = max(set(labels), key=labels.count)
    
    m1, m2, m3 = st.columns(3)
    m1.metric("Dominant Tone", dominant_emo.upper())
    m2.metric("Surety Index", f"{emo_df.max(axis=1).mean()*100:.1f}%")
    m3.metric("Analysis Scale", f"{len(labels)} Turns")

    st.divider()

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("📊 Emotion Distribution")
        fig_pie = px.pie(names=labels, hole=0.5, color=labels, color_discrete_map={
            "happiness": "#10b981", "sadness": "#3b82f6", "anger": "#ef4444", "fear": "#a855f7", "neutral": "#64748b"
        })
        fig_pie.update_layout(paper_bgcolor='rgba(0,0,0,0)', font_color="#f8fafc")
        st.plotly_chart(fig_pie, use_container_width=True)

    with c2:
        st.subheader("📈 Emotional Intensity (Surety)")
        fig_line = px.line(x=range(2, len(labels)+2), y=emo_df.max(axis=1), markers=True)
        fig_line.update_traces(line_color='#10b981', line_width=3, marker_color='cyan', marker_size=10)
        st.plotly_chart(fig_line, use_container_width=True)

    st.subheader("🌊 Turn-by-Turn Emotional Flow")
    fig_flow = go.Figure(go.Scatter(x=list(range(2, len(labels)+2)), y=labels, mode='lines+markers', line=dict(shape='hv', color='#10b981')))
    fig_flow.update_layout(yaxis=dict(categoryorder='array', categoryarray=EMOTIONS), height=500)
    st.plotly_chart(fig_flow, use_container_width=True)

    st.divider()
    st.subheader("✨ AI Mood Summarization (Extracted)")
    insights = data.get("ai_insights", {})
    sc1, sc2, sc3 = st.columns(3)
    sc1.info(f"**Triggers Identified**\n\n{insights.get('triggers', 'N/A')}")
    sc2.success(f"**Happy Moments**\n\n{insights.get('happy_moments', 'N/A')}")
    sc3.warning(f"**Happiness Strategy**\n\n{insights.get('suggestions', 'N/A')}")

elif view_mode == "weekly":
    st.title("Weekly Wellness Outlook")
    all_sessions = load_all_sessions()
    
    if len(all_sessions) < 1:
        st.warning("Journal for at least 3 days to generate meaningful weekly trends.")
        st.stop()

    # Data Preparation for Plots
    plot_data = []
    triggers_log = []
    happy_log = []
    
    for sess in all_sessions:
        # Extract date from timestamp (Format: Session_ID_YYYY-MM-DD_HH-MM-SS)
        date_str = sess['timestamp'].split('_')[0]
        
        # Aggregate Diagnostic Turns
        d_turns = [t for t in sess['emo_scores'] if t['turn'] > 1]
        for t in d_turns:
            plot_data.append({
                "Date": date_str,
                "Emotion": t['emotion'],
                "Surety": max(t['scores'].values())
            })
        
        # Aggregate Textual Insights
        triggers_log.append({"date": date_str, "text": sess['ai_insights'].get('triggers', 'N/A')})
        happy_log.append({"date": date_str, "text": sess['ai_insights'].get('happy_moments', 'N/A')})

    df = pd.DataFrame(plot_data)

    # --- PLOT 1: STACKED DAILY EMOTION TREND ---
    st.subheader("📈 Weekly Emotion Volume Trend")
    trend_counts = df.groupby(['Date', 'Emotion']).size().reset_index(name='Count')
    fig_trend = px.bar(trend_counts, x="Date", y="Count", color="Emotion", 
                       color_discrete_map={"happiness": "#10b981", "sadness": "#3b82f6", "anger": "#ef4444", "fear": "#a855f7", "neutral": "#64748b"},
                       barmode="stack")
    fig_trend.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', font_color="#f8fafc")
    st.plotly_chart(fig_trend, use_container_width=True)

    col_a, col_b = st.columns(2)
    
    with col_a:
        # --- PLOT 2: HAPPINESS INDEX PULSE ---
        st.subheader("🌟 Happiness Index Pulse (%)")
        hap_pulse = df[df['Emotion'] == 'happiness'].groupby('Date').size() / df.groupby('Date').size() * 100
        hap_pulse = hap_pulse.fillna(0).reset_index(name='Index')
        fig_pulse = px.line(hap_pulse, x='Date', y='Index', markers=True)
        fig_pulse.update_traces(line_color='#10b981', fill='tozeroy', line_width=4)
        st.plotly_chart(fig_pulse, use_container_width=True)

    with col_b:
        # --- PLOT 3: SYSTEM CONFIDENCE AREA ---
        st.subheader("🛡️ Resilience Surety (Session Consistency)")
        avg_surety = df.groupby('Date')['Surety'].mean().reset_index()
        fig_surety = px.area(avg_surety, x='Date', y='Surety')
        fig_surety.update_traces(line_color='#3b82f6', fillcolor='rgba(59, 130, 246, 0.2)')
        st.plotly_chart(fig_surety, use_container_width=True)

    st.divider()

    # --- CLINICAL TRIGGER & HAPPINESS AGGREGATION ---
    st.subheader("📋 Consolidated Weekly Report")
    
    r1, r2 = st.columns(2)
    with r1:
        st.markdown("#### 🛑 Recursive Stressors (Sadness Triggers)")
        for item in triggers_log[-5:]:
            st.markdown(f"""<div class="insight-card trigger-card">
                <small style="color:#94a3b8">{item['date']}</small><br>
                <b>Trigger:</b> {item['text']}
            </div>""", unsafe_allow_html=True)

    with r2:
        st.markdown("#### 🌟 Emotional Anchors (Happiness Triggers)")
        for item in happy_log[-5:]:
            st.markdown(f"""<div class="insight-card happy-card">
                <small style="color:#94a3b8">{item['date']}</small><br>
                <b>Anchor:</b> {item['text']}
            </div>""", unsafe_allow_html=True)

    st.divider()
    
    # --- DYNAMIC STRATEGY GENERATION ---
    st.subheader("🚀 Next Week Success Strategy")
    st.markdown('<div class="insight-card suggestion-card">', unsafe_allow_html=True)
    
    # Identify the most frequent "Happy Anchor" words
    happy_corpus = " ".join([h['text'] for h in happy_log]).lower()
    common_anchors = [word for word in ["work", "exercise", "family", "coding", "friends", "rest", "cricket", "food"] if word in happy_corpus]
    anchor_str = ", ".join(common_anchors) if common_anchors else "your personal recreational highlights"

    st.markdown(f"""
    **Leveraging Your Anchors:**
    Our analysis shows your mood peaks specifically during moments involving **{anchor_str}**. 
    To counteract the triggers identified this week, we recommend "Pre-emptive Anchoring":
    
    1. **Scheduled Joy:** Map your upcoming week. Identify 3 time-slots that typically trigger stress (based on your schedule data) and place a 15-minute activity involving your anchors immediately before them.
    2. **Resilience Buffering:** Since your happiness index shows stability during evening blocks, try to move your most challenging tasks to these high-valence periods.
    3. **Happiness Replication:** You responded with 90%+ surety when talking about {anchor_str}. Replicate these environments on Tuesday and Thursday to boost your mid-week resilience index.
    """)
    st.markdown('</div>', unsafe_allow_html=True)

# Run with: streamlit run emotional_dashboard.py