import React, { useState, useEffect, useRef } from 'react';
import { Mic, Send, Brain, BarChart3, MessageSquare, History, Sparkles, Activity, ShieldCheck, Lock, TrendingUp, Calendar } from 'lucide-react';

const App = () => {
  const [messages, setMessages] = useState([{
    role: 'assistant',
    text: "Hello! To start, could you share your schedule from today? It helps me understand your day better (e.g., 8-9 Breakfast, 9-5 Work).",
    emotion: 'neutral'
  }]);
  const [inputText, setInputText] = useState('');
  const [isRecording, setIsRecording] = useState(false);
  const [currentEmotion, setCurrentEmotion] = useState('neutral');
  const [turn, setTurn] = useState(1);
  const [isFinal, setIsFinal] = useState(false);
  const [isExtraPhase, setIsExtraPhase] = useState(false);
  const [activeView, setActiveView] = useState('chat'); // 'chat', 'daily', 'weekly'
  const [sessionConcluded, setSessionConcluded] = useState(false);
  const [sessionId] = useState(`sess_${Date.now()}`);

  const scrollRef = useRef(null);
  const recognition = useRef(null);
  const mediaRecorderRef = useRef(null);
  const transcriptRef = useRef('');

  useEffect(() => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SpeechRecognition) {
      recognition.current = new SpeechRecognition();
      recognition.current.continuous = true;
      recognition.current.onresult = (e) => {
        let transcript = '';
        for (let i = 0; i < e.results.length; i++) { transcript += e.results[i][0].transcript; }
        setInputText(transcript);
        transcriptRef.current = transcript;
      };
    }
  }, []);

  useEffect(() => { scrollRef.current?.scrollIntoView({ behavior: 'smooth' }); }, [messages]);

  const handleSend = async (textOverride, audioBlob = null) => {
    const textToSend = transcriptRef.current || textOverride || "";
    if (!textToSend && !audioBlob) return;

    setInputText('');
    transcriptRef.current = '';
    setMessages(prev => [...prev, { role: 'user', text: textToSend || "Voice journaling entry..." }]);

    const formData = new FormData();
    formData.append('session_id', sessionId);
    formData.append('text', textToSend);
    if (audioBlob) formData.append('audio', audioBlob, 'speech.wav');
    formData.append('is_extra_phase', isExtraPhase ? 'true' : 'false');

    try {
      const res = await fetch('http://127.0.0.1:8000/chat', { method: 'POST', body: formData });
      const data = await res.json();

      setMessages(prev => {
        const updated = [...prev];
        const lastIndex = updated.length - 1;
        if (data.transcribed_text) updated[lastIndex].text = data.transcribed_text;
        return [...updated, { role: 'assistant', text: data.response, emotion: data.emotion }];
      });
      setCurrentEmotion(data.emotion);
      setTurn(data.current_turn);
      setIsFinal(data.is_final);
      if (data.concluded) setSessionConcluded(true);
    } catch (err) {
      console.error("API error", err);
      setMessages(prev => [...prev, { role: 'assistant', text: "Connection error. Ensure backend is at http://127.0.0.1:8000", emotion: 'fear' }]);
    }
  };

  const toggleRecording = async () => {
    if (isRecording) {
      if (recognition.current) recognition.current.stop();
      if (mediaRecorderRef.current) mediaRecorderRef.current.stop();
      setIsRecording(false);
    } else {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        mediaRecorderRef.current = new MediaRecorder(stream);
        const chunks = [];
        mediaRecorderRef.current.ondataavailable = (e) => chunks.push(e.data);
        mediaRecorderRef.current.onstop = () => handleSend("", new Blob(chunks, { type: 'audio/wav' }));
        mediaRecorderRef.current.start();
        if (recognition.current) recognition.current.start();
        setIsRecording(true);
      } catch (e) { alert("Microphone access denied."); }
    }
  };

  const isUnlocked = isFinal || sessionConcluded || isExtraPhase;

  return (
    <div className="flex h-screen bg-slate-950 text-slate-200 overflow-hidden font-sans">
      {/* SIDEBAR */}
      <div className="w-72 bg-slate-900 border-r border-slate-800 flex flex-col p-6 z-20">
        <div className="flex items-center gap-3 mb-10">
          <div className="bg-emerald-500 p-2 rounded-xl shadow-lg shadow-emerald-500/20"><Brain className="text-slate-900 w-6 h-6" /></div>
          <h1 className="font-bold text-xl text-white">NeuralNinjas</h1>
        </div>

        <nav className="space-y-2 flex-grow">
          <button
            onClick={() => setActiveView('chat')}
            className={`w-full flex items-center gap-3 p-4 rounded-2xl transition-all ${activeView === 'chat' ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20' : 'text-slate-500 hover:bg-slate-800'}`}
          >
            <MessageSquare size={18} /> Daily Session
          </button>

          <button
            onClick={() => setActiveView('daily')}
            className={`w-full flex items-center gap-3 p-4 rounded-2xl transition-all ${activeView === 'daily' ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20' : 'text-slate-500 hover:bg-slate-800'}`}
          >
            <Activity size={18} /> Daily Insights
          </button>

          <button
            onClick={() => setActiveView('weekly')}
            className={`w-full flex items-center gap-3 p-4 rounded-2xl transition-all ${activeView === 'weekly' ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20' : 'text-slate-500 hover:bg-slate-800'}`}
          >
            <Calendar size={18} /> Weekly Analysis
          </button>
        </nav>

        <div className="bg-slate-950/50 p-5 rounded-3xl border border-slate-800 text-[10px] text-slate-500 uppercase tracking-widest leading-relaxed">
          <div className="flex items-center gap-2 text-emerald-500/70 mb-3 font-black"><ShieldCheck size={14} /> Clinical Guard</div>
          Session: {turn} / 11
        </div>
      </div>

      {/* MAIN CONTENT AREA */}
      <div className="flex-grow flex flex-col relative bg-slate-950">
        {activeView === 'chat' ? (
          <>
            <header className="h-20 border-b border-slate-800/50 flex items-center justify-between px-10 backdrop-blur-xl bg-slate-950/30">
              <div className={`px-4 py-1.5 rounded-full border text-[10px] font-black uppercase tracking-widest bg-emerald-500/10 text-emerald-400 border-emerald-500/20`}>{currentEmotion}</div>
              <div className="text-[11px] font-black text-slate-600 uppercase tracking-widest">{turn === 1 ? 'Phase: Schedule' : 'Phase: Diagnostic'} <span className="text-emerald-500 ml-2">{turn} / 11</span></div>
            </header>

            <div className="flex-grow overflow-y-auto p-10 space-y-10 scroll-smooth">
              {messages.map((m, i) => (
                <div key={i} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'} animate-in fade-in slide-in-from-bottom-4 duration-500`}>
                  <div className={`max-w-[65%] p-7 rounded-[2.5rem] shadow-xl border ${m.role === 'user' ? 'bg-emerald-600 border-emerald-500 text-white rounded-tr-none' : 'bg-slate-900 border-slate-800 text-slate-200 rounded-tl-none'}`}>{m.text}</div>
                </div>
              ))}
              {isFinal && !sessionConcluded && (
                <div className="flex flex-col items-center gap-6 p-10 bg-emerald-500/5 rounded-[3.5rem] border border-emerald-500/20 border-dashed animate-in zoom-in">
                  <Sparkles className="text-emerald-500" size={40} />
                  <h3 className="text-xl font-bold text-white">Insights Generated</h3>
                  <div className="flex gap-4">
                    <button onClick={() => { setIsExtraPhase(true); setIsFinal(false); setTurn(0); }} className="px-8 py-4 bg-emerald-500 text-slate-950 rounded-full font-black text-xs uppercase tracking-widest hover:scale-105 transition-all">Talk More</button>
                    <button onClick={() => setActiveView('daily')} className="px-8 py-4 bg-slate-800 text-white border border-slate-700 rounded-full font-black text-xs uppercase tracking-widest hover:bg-slate-700">View Daily Hub</button>
                  </div>
                </div>
              )}
              <div ref={scrollRef} />
            </div>

            <div className="p-10">
              <div className={`max-w-4xl mx-auto flex gap-4 bg-slate-900/80 backdrop-blur-2xl p-4 rounded-[3.5rem] border transition-all duration-500 ${sessionConcluded || (isFinal && !isExtraPhase) ? 'opacity-10 pointer-events-none' : 'border-slate-800 shadow-2xl'}`}>
                <button onClick={toggleRecording} className={`p-5 rounded-full transition-all ${isRecording ? 'bg-red-500 animate-pulse' : 'bg-slate-800 text-slate-400 hover:text-emerald-400'}`}><Mic size={24} /></button>
                <input type="text" value={inputText} onChange={(e) => { setInputText(e.target.value); transcriptRef.current = e.target.value; }} onKeyPress={(e) => e.key === 'Enter' && handleSend(inputText)} placeholder={isRecording ? "Listening..." : "How was your day?"} className="flex-grow bg-transparent focus:outline-none text-lg text-slate-100" />
                <button onClick={() => handleSend(inputText)} className="bg-emerald-500 text-slate-950 p-5 rounded-full shadow-lg"><Send size={24} /></button>
              </div>
            </div>
          </>
        ) : (
          /* EMBEDDED STREAMLIT DASHBOARD */
          <div className="flex flex-col h-full bg-slate-950 relative">
            {!isUnlocked ? (
              <div className="absolute inset-0 z-10 flex items-center justify-center p-12 backdrop-blur-md bg-slate-950/60 animate-in fade-in duration-500">
                <div className="max-w-md w-full bg-slate-900 p-12 rounded-[3.5rem] border border-slate-800 text-center shadow-2xl">
                  <Lock className="text-emerald-500 mx-auto mb-8" size={32} />
                  <h2 className="text-2xl font-bold text-white mb-4">Analytics Locked</h2>
                  <p className="text-slate-400 mb-10 leading-relaxed italic">Finish your session to generate insights.</p>
                  <button onClick={() => setActiveView('chat')} className="w-full py-4 bg-emerald-500 text-slate-950 rounded-full font-black text-xs uppercase tracking-widest hover:scale-105 transition-all">Go to Session</button>
                </div>
              </div>
            ) : (
              <div className="flex-grow w-full h-full animate-in fade-in duration-700">
                <iframe
                  src={`http://127.0.0.1:8501/?embed=true&view=${activeView}`}
                  className="w-full h-full border-none"
                  title="Neural Ninjas Hub"
                />
              </div>
            )}
            <button
              onClick={() => setActiveView('chat')}
              className="absolute bottom-6 right-6 p-4 bg-slate-900/80 backdrop-blur-md border border-slate-800 rounded-full text-slate-400 hover:text-emerald-400 transition-all shadow-xl z-20"
            >
              <MessageSquare size={24} />
            </button>
          </div>
        )}
      </div>
    </div>
  );
};

export default App;