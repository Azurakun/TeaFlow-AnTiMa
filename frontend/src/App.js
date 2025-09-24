import React, { useState, useEffect, useRef } from 'react';
import './App.css';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;

function App() {
  // State management
  const [currentPage, setCurrentPage] = useState('home');
  const [languages, setLanguages] = useState({ interface_languages: {}, target_languages: {} });
  const [scenarios, setScenarios] = useState({});
  const [selectedInterfaceLanguage, setSelectedInterfaceLanguage] = useState('english');
  const [selectedTargetLanguage, setSelectedTargetLanguage] = useState('japanese');
  const [selectedScenario, setSelectedScenario] = useState('daily');
  const [customScenario, setCustomScenario] = useState('');
  const [currentSession, setCurrentSession] = useState(null);
  const [messages, setMessages] = useState([]);
  const [inputMessage, setInputMessage] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isVoiceMode, setIsVoiceMode] = useState(true);  // Default to voice mode
  const [isListening, setIsListening] = useState(false);
  const [isThinking, setIsThinking] = useState(false);
  const [silenceTimer, setSilenceTimer] = useState(null);
  
  // Refs
  const messagesEndRef = useRef(null);
  const recognitionRef = useRef(null);
  const synthesisRef = useRef(null);

  // Initialize speech recognition with silence detection
  useEffect(() => {
    if ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window) {
      const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
      recognitionRef.current = new SpeechRecognition();
      recognitionRef.current.continuous = true;
      recognitionRef.current.interimResults = true;
      
      // Set language based on target language for local alphabet support
      const updateRecognitionLanguage = () => {
        const languageCodes = {
          'japanese': 'ja-JP',
          'thai': 'th-TH', 
          'mandarin': 'zh-CN',
          'english': 'en-US',
          'bahasa': 'id-ID'
        };
        recognitionRef.current.lang = languageCodes[selectedTargetLanguage] || 'en-US';
      };
      
      updateRecognitionLanguage();
      
      recognitionRef.current.onresult = (event) => {
        let finalTranscript = '';
        let interimTranscript = '';

        for (let i = event.resultIndex; i < event.results.length; i++) {
          const transcript = event.results[i][0].transcript;
          if (event.results[i].isFinal) {
            finalTranscript += transcript;
          } else {
            interimTranscript += transcript;
          }
        }

        // Update input with interim results for visual feedback
        if (interimTranscript) {
          setInputMessage(interimTranscript);
          
          // Clear existing silence timer
          if (silenceTimer) {
            clearTimeout(silenceTimer);
          }
          
          // Set new silence timer - auto-stop after 2 seconds of silence
          const newTimer = setTimeout(() => {
            if (recognitionRef.current && isListening) {
              recognitionRef.current.stop();
            }
          }, 2000);
          setSilenceTimer(newTimer);
        }

        // Process final transcript
        if (finalTranscript.trim()) {
          setInputMessage(finalTranscript);
          if (recognitionRef.current && isListening) {
            recognitionRef.current.stop();
          }
          // Auto-send voice message
          sendMessage(finalTranscript);
        }
      };
      
      recognitionRef.current.onerror = () => {
        setIsListening(false);
        if (silenceTimer) {
          clearTimeout(silenceTimer);
          setSilenceTimer(null);
        }
      };
      
      recognitionRef.current.onend = () => {
        setIsListening(false);
        if (silenceTimer) {
          clearTimeout(silenceTimer);
          setSilenceTimer(null);
        }
      };
    }

    // Initialize speech synthesis
    synthesisRef.current = window.speechSynthesis;

    return () => {
      if (recognitionRef.current) {
        recognitionRef.current.stop();
      }
      if (synthesisRef.current) {
        synthesisRef.current.cancel();
      }
      if (silenceTimer) {
        clearTimeout(silenceTimer);
      }
    };
  }, [selectedTargetLanguage, isListening, silenceTimer]);

  // Load languages and scenarios on mount
  useEffect(() => {
    fetchLanguages();
    fetchScenarios();
  }, []);

  // Scroll to bottom of messages
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const fetchLanguages = async () => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/languages`);
      const data = await response.json();
      setLanguages(data);
    } catch (error) {
      console.error('Failed to fetch languages:', error);
    }
  };

  const fetchScenarios = async () => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/scenarios`);
      const data = await response.json();
      setScenarios(data);
    } catch (error) {
      console.error('Failed to fetch scenarios:', error);
    }
  };

  const createNewSession = async () => {
    try {
      setIsLoading(true);
      const response = await fetch(`${BACKEND_URL}/api/session/new`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          interface_language: selectedInterfaceLanguage,
          target_language: selectedTargetLanguage,
          scenario: selectedScenario,
          custom_scenario: selectedScenario === 'custom' ? customScenario : null,
        }),
      });
      
      if (!response.ok) throw new Error('Failed to create session');
      
      const data = await response.json();
      setCurrentSession(data.session);
      
      // Use the AI-generated contextual greeting from backend
      const initialMsg = {
        ...data.initial_message,
        isUser: false,
      };
      setMessages([initialMsg]);
      
      // Auto-play initial message if in voice mode
      if (isVoiceMode && synthesisRef.current) {
        speakText(data.initial_message.ai_response);
      }
      
      setCurrentPage('chat');
    } catch (error) {
      console.error('Failed to create session:', error);
      alert('Failed to start session. Please try again.');
    } finally {
      setIsLoading(false);
    }
  };

  const speakText = (text) => {
    if (synthesisRef.current) {
      const utterance = new SpeechSynthesisUtterance(text);
      
      // Set language-specific voice for TTS
      const voices = synthesisRef.current.getVoices();
      const targetVoice = voices.find(voice => {
        if (selectedTargetLanguage === 'japanese') return voice.lang.includes('ja');
        if (selectedTargetLanguage === 'thai') return voice.lang.includes('th');
        if (selectedTargetLanguage === 'mandarin') return voice.lang.includes('zh');
        if (selectedTargetLanguage === 'bahasa') return voice.lang.includes('id');
        return voice.lang.includes('en');
      });
      
      if (targetVoice) utterance.voice = targetVoice;
      utterance.rate = 0.8;
      synthesisRef.current.speak(utterance);
    }
  };

  const sendMessage = async (message, isRegenerate = false, originalMessageIndex = null) => {
    if (!message.trim() || !currentSession) return;

    if (!isRegenerate) {
      const userMessage = {
        id: Date.now().toString(),
        user_message: message,
        ai_response: '',
        timestamp: new Date().toISOString(),
        isUser: true,
      };

      setMessages(prev => [...prev, userMessage]);
    }
    
    setInputMessage('');
    setIsLoading(true);
    setIsThinking(true);

    try {
      const response = await fetch(`${BACKEND_URL}/api/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          session_id: currentSession.id,
          message: message,
          interface_language: selectedInterfaceLanguage,
          target_language: selectedTargetLanguage,
          scenario: selectedScenario,
          custom_scenario: selectedScenario === 'custom' ? customScenario : null,
        }),
      });

      if (!response.ok) throw new Error('Failed to send message');

      const data = await response.json();
      const aiMessage = {
        ...data.message,
        isUser: false,
      };

      if (isRegenerate && originalMessageIndex !== null) {
        // Replace the AI message at the specific index
        setMessages(prev => {
          const newMessages = [...prev];
          newMessages[originalMessageIndex] = aiMessage;
          return newMessages;
        });
      } else {
        setMessages(prev => [...prev.slice(0, -1), prev[prev.length - 1], aiMessage]);
      }

      // Auto-play TTS for AI response
      speakText(data.message.ai_response);
    } catch (error) {
      console.error('Failed to send message:', error);
      if (!isRegenerate) {
        setMessages(prev => prev.slice(0, -1)); // Remove the temporary user message
      }
      alert('Failed to send message. Please try again.');
    } finally {
      setIsLoading(false);
      setIsThinking(false);
    }
  };

  const regenerateResponse = (messageIndex, userMessage) => {
    sendMessage(userMessage, true, messageIndex);
  };

  const toggleVoiceRecording = () => {
    if (isListening) {
      // Stop recording
      if (recognitionRef.current) {
        recognitionRef.current.stop();
      }
      setIsListening(false);
      if (silenceTimer) {
        clearTimeout(silenceTimer);
        setSilenceTimer(null);
      }
    } else {
      // Start recording
      if (recognitionRef.current && !isLoading && !isThinking) {
        setInputMessage('');
        setIsListening(true);
        recognitionRef.current.start();
      }
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!isVoiceMode) {
      sendMessage(inputMessage);
    }
  };

  const getScenarioInfo = (scenario) => {
    return scenarios[scenario]?.[selectedInterfaceLanguage] || scenarios[scenario]?.english || {};
  };

  const getTranslatedText = (key, defaultText) => {
    const translations = {
      english: {
        welcome: "Welcome to TeaFlow",
        subtitle: "Part of AnTiMa - Learn Languages Through AI Conversations",
        interfaceLanguage: "Interface Language",
        targetLanguage: "Language to Learn",
        scenario: "Learning Scenario",
        customScenario: "Custom Scenario Description",
        customScenarioPlaceholder: "Describe your specific learning scenario (e.g., 'job interview preparation', 'ordering food at restaurants', 'discussing hobbies')",
        startLearning: "Start Learning",
        backToHome: "Back to Home",
        voiceMode: "Voice Mode",
        textMode: "Text Mode",
        listening: "Listening...",
        typePlaceholder: "Type your message...",
        send: "Send",
        you: "You",
        ai: "AI Tutor",
        thinking: "AI is thinking...",
        regenerate: "Regenerate",
        clickToSpeak: "Click to speak",
        clickToStop: "Click to stop",
        release: "Release to send"
      },
      bahasa: {
        welcome: "Selamat Datang di TeaFlow",
        subtitle: "Bagian dari AnTiMa - Belajar Bahasa Melalui Percakapan AI",
        interfaceLanguage: "Bahasa Interface",
        targetLanguage: "Bahasa yang Dipelajari",
        scenario: "Skenario Pembelajaran",
        customScenario: "Deskripsi Skenario Kustom",
        customScenarioPlaceholder: "Jelaskan skenario pembelajaran spesifik Anda (misalnya, 'persiapan wawancara kerja', 'memesan makanan di restoran', 'membahas hobi')",
        startLearning: "Mulai Belajar",
        backToHome: "Kembali ke Beranda",
        voiceMode: "Mode Suara",
        textMode: "Mode Teks",
        listening: "Mendengarkan...",
        typePlaceholder: "Ketik pesan Anda...",
        send: "Kirim",
        you: "Anda",
        ai: "Tutor AI",
        thinking: "AI sedang berpikir...",
        regenerate: "Buat Ulang",
        clickToSpeak: "Klik untuk berbicara",
        clickToStop: "Klik untuk berhenti",
        release: "Lepas untuk kirim"
      },
      thai: {
        welcome: "ยินดีต้อนรับสู่ TeaFlow",
        subtitle: "ส่วนหนึ่งของ AnTiMa - เรียนรู้ภาษาผ่านการสนทนา AI",
        interfaceLanguage: "ภาษาอินเทอร์เฟซ",
        targetLanguage: "ภาษาที่จะเรียนรู้",
        scenario: "สถานการณ์การเรียนรู้",
        customScenario: "คำอธิบายสถานการณ์ที่กำหนดเอง",
        customScenarioPlaceholder: "อธิบายสถานการณ์การเรียนรู้เฉพาะของคุณ (เช่น 'การเตรียมตัวสัมภาษณ์งาน', 'การสั่งอาหารที่ร้านอาหาร', 'การพูดคุยเกี่ยวกับงานอดิเรก')",
        startLearning: "เริ่มเรียนรู้",
        backToHome: "กลับสู่หน้าแรก",
        voiceMode: "โหมดเสียง",
        textMode: "โหมดข้อความ",
        listening: "กำลังฟัง...",
        typePlaceholder: "พิมพ์ข้อความของคุณ...",
        send: "ส่ง",
        you: "คุณ",
        ai: "ครู AI",
        thinking: "AI กำลังคิด...",
        regenerate: "สร้างใหม่",
        clickToSpeak: "คลิกเพื่อพูด",
        clickToStop: "คลิกเพื่อหยุด",
        release: "ปล่อยเพื่อส่ง"
      }
    };
    
    return translations[selectedInterfaceLanguage]?.[key] || defaultText;
  };

  // Home page component
  const HomePage = () => (
    <div className="home-container">
      <div className="home-content">
        {/* Header */}
        <div className="header-section">
          <h1 className="main-title">
            {getTranslatedText('welcome', 'Welcome to TeaFlow')}
          </h1>
          <p className="subtitle">
            {getTranslatedText('subtitle', 'Part of AnTiMa - Learn Languages Through AI Conversations')}
          </p>
        </div>

        {/* Main Form */}
        <div className="form-container">
          <div className="form-content">
            {/* Interface Language Selection */}
            <div className="form-group">
              <label className="form-label">
                {getTranslatedText('interfaceLanguage', 'Interface Language')}
              </label>
              <select
                value={selectedInterfaceLanguage}
                onChange={(e) => setSelectedInterfaceLanguage(e.target.value)}
                className="form-select"
              >
                {Object.entries(languages.interface_languages).map(([key, label]) => (
                  <option key={key} value={key}>{label}</option>
                ))}
              </select>
            </div>

            {/* Target Language Selection */}
            <div className="form-group">
              <label className="form-label">
                {getTranslatedText('targetLanguage', 'Language to Learn')}
              </label>
              <select
                value={selectedTargetLanguage}
                onChange={(e) => setSelectedTargetLanguage(e.target.value)}
                className="form-select"
              >
                {Object.entries(languages.target_languages).map(([key, label]) => (
                  <option key={key} value={key}>{label}</option>
                ))}
              </select>
            </div>

            {/* Scenario Selection */}
            <div className="form-group">
              <label className="form-label">
                {getTranslatedText('scenario', 'Learning Scenario')}
              </label>
              <div className="scenarios-list">
                {Object.entries(scenarios).map(([key, scenario]) => {
                  const scenarioInfo = getScenarioInfo(key);
                  return (
                    <label key={key} className="scenario-option">
                      <input
                        type="radio"
                        name="scenario"
                        value={key}
                        checked={selectedScenario === key}
                        onChange={(e) => setSelectedScenario(e.target.value)}
                        className="scenario-radio"
                      />
                      <div className="scenario-content">
                        <div className="scenario-title">{scenarioInfo.title}</div>
                        <div className="scenario-description">{scenarioInfo.description}</div>
                      </div>
                    </label>
                  );
                })}
              </div>
              
              {/* Custom Scenario Input */}
              {selectedScenario === 'custom' && (
                <div className="custom-scenario">
                  <label className="form-label">
                    {getTranslatedText('customScenario', 'Custom Scenario Description')}
                  </label>
                  <textarea
                    value={customScenario}
                    onChange={(e) => setCustomScenario(e.target.value)}
                    placeholder={getTranslatedText('customScenarioPlaceholder', "Describe your specific learning scenario...")}
                    className="form-textarea"
                    rows={3}
                    required={selectedScenario === 'custom'}
                  />
                </div>
              )}
            </div>

            {/* Start Button */}
            <button
              onClick={createNewSession}
              disabled={isLoading || (selectedScenario === 'custom' && !customScenario.trim())}
              className="start-button"
            >
              {isLoading ? (
                <div className="loading-content">
                  <div className="loading-spinner"></div>
                  Loading...
                </div>
              ) : (
                getTranslatedText('startLearning', 'Start Learning')
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );

  // Chat page component
  const ChatPage = () => (
    <div className="chat-container">
      {/* Header */}
      <div className="chat-header">
        <div className="chat-header-content">
          <div className="chat-nav">
            <button onClick={() => setCurrentPage('home')} className="back-button">
              ← {getTranslatedText('backToHome', 'Back to Home')}
            </button>
            <div className="chat-info">
              <span className="language-info">{languages.target_languages[selectedTargetLanguage]}</span>
              <span className="separator"> • </span>
              <span className="scenario-info">
                {selectedScenario === 'custom' 
                  ? `${getScenarioInfo(selectedScenario).title}: ${customScenario.substring(0, 30)}${customScenario.length > 30 ? '...' : ''}`
                  : getScenarioInfo(selectedScenario).title
                }
              </span>
            </div>
          </div>
          <div>
            <button
              onClick={() => setIsVoiceMode(!isVoiceMode)}
              className={`mode-button ${isVoiceMode ? 'voice-mode' : 'text-mode'}`}
            >
              {isVoiceMode ? '🎤 ' + getTranslatedText('voiceMode', 'Voice Mode') : '💬 ' + getTranslatedText('textMode', 'Text Mode')}
            </button>
          </div>
        </div>
      </div>

      {/* Messages */}
      <div className="messages-container">
        <div className="messages-content">
          {messages.map((message, index) => (
            <div key={index} className={`message-wrapper ${message.isUser ? 'user-message' : 'ai-message'}`}>
              <div className={`message ${message.isUser ? 'user' : 'ai'}`}>
                <div className="message-sender">
                  {message.isUser ? getTranslatedText('you', 'You') : getTranslatedText('ai', 'AI Tutor')}
                </div>
                <div className="message-text">
                  {message.isUser ? message.user_message : message.ai_response}
                </div>
                {/* Regenerate button for AI messages */}
                {!message.isUser && (
                  <button
                    onClick={() => regenerateResponse(index, messages[index-1]?.user_message)}
                    disabled={isThinking}
                    className="regenerate-button"
                  >
                    🔄 {getTranslatedText('regenerate', 'Regenerate')}
                  </button>
                )}
              </div>
            </div>
          ))}
          
          {/* Thinking indicator */}
          {isThinking && (
            <div className="message-wrapper ai-message">
              <div className="message ai">
                <div className="message-sender">
                  {getTranslatedText('ai', 'AI Tutor')}
                </div>
                <div className="thinking-indicator">
                  <div className="thinking-dots">
                    <span></span>
                    <span></span>
                    <span></span>
                  </div>
                  <span className="thinking-text">{getTranslatedText('thinking', 'AI is thinking...')}</span>
                </div>
              </div>
            </div>
          )}
          
          <div ref={messagesEndRef} />
        </div>
      </div>

      {/* Input Area - Text Mode */}
      {!isVoiceMode && (
        <div className="input-area">
          <div className="input-content">
            <form onSubmit={handleSubmit} className="input-form">
              <input
                type="text"
                value={inputMessage}
                onChange={(e) => setInputMessage(e.target.value)}
                placeholder={getTranslatedText('typePlaceholder', 'Type your message...')}
                className="text-input"
                disabled={isLoading}
              />
              <button
                type="submit"
                disabled={isLoading || !inputMessage.trim()}
                className="send-button"
              >
                {getTranslatedText('send', 'Send')}
              </button>
            </form>
          </div>
        </div>
      )}

      {/* Input Area - Voice Mode */}
      {isVoiceMode && (
        <div className="voice-input-area">
          <div className="voice-input-content">
            <button
              onClick={toggleVoiceRecording}
              disabled={isLoading || isThinking}
              className={`voice-button ${isListening ? 'listening' : ''}`}
            >
              {isListening ? '🔴' : '🎤'}
            </button>
            <div className="voice-status">
              {isListening ? (
                <div className="listening-text">
                  {getTranslatedText('listening', 'Listening...')}
                  <div className="voice-instruction-sub">
                    {getTranslatedText('clickToStop', 'Click to stop')}
                  </div>
                </div>
              ) : (
                <div className="voice-instruction">
                  {getTranslatedText('clickToSpeak', 'Click to speak')}
                </div>
              )}
            </div>
            {/* Show interim speech results */}
            {isListening && inputMessage && (
              <div className="interim-speech">
                "{inputMessage}"
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );

  return (
    <div className="App">
      {currentPage === 'home' ? <HomePage /> : <ChatPage />}
    </div>
  );
}

export default App;