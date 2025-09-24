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
  
  // Refs
  const messagesEndRef = useRef(null);
  const recognitionRef = useRef(null);
  const synthesisRef = useRef(null);

  // Initialize speech recognition
  useEffect(() => {
    if ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window) {
      const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
      recognitionRef.current = new SpeechRecognition();
      recognitionRef.current.continuous = false;
      recognitionRef.current.interimResults = false;
      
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
        const transcript = event.results[0][0].transcript;
        setInputMessage(transcript);
        setIsListening(false);
      };
      
      recognitionRef.current.onerror = () => {
        setIsListening(false);
      };
      
      recognitionRef.current.onend = () => {
        setIsListening(false);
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
    };
  }, [selectedTargetLanguage]);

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
      
      // Set initial AI message
      const initialMsg = {
        ...data.initial_message,
        isUser: false,
      };
      setMessages([initialMsg]);
      
      // Auto-play initial message if in voice mode
      if (isVoiceMode && synthesisRef.current) {
        const utterance = new SpeechSynthesisUtterance(data.initial_message.ai_response);
        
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
      
      setCurrentPage('chat');
    } catch (error) {
      console.error('Failed to create session:', error);
      alert('Failed to start session. Please try again.');
    } finally {
      setIsLoading(false);
    }
  };

  const sendMessage = async (message) => {
    if (!message.trim() || !currentSession) return;

    const userMessage = {
      id: Date.now().toString(),
      user_message: message,
      ai_response: '',
      timestamp: new Date().toISOString(),
      isUser: true,
    };

    setMessages(prev => [...prev, userMessage]);
    setInputMessage('');
    setIsLoading(true);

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

      setMessages(prev => [...prev.slice(0, -1), userMessage, aiMessage]);

      // Auto-play TTS for AI response (always, not just in voice mode)
      if (synthesisRef.current) {
        const utterance = new SpeechSynthesisUtterance(data.message.ai_response);
        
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
    } catch (error) {
      console.error('Failed to send message:', error);
      setMessages(prev => prev.slice(0, -1)); // Remove the temporary user message
      alert('Failed to send message. Please try again.');
    } finally {
      setIsLoading(false);
    }
  };

  const startListening = () => {
    if (recognitionRef.current && !isListening) {
      setIsListening(true);
      recognitionRef.current.start();
    }
  };

  const stopListening = () => {
    if (recognitionRef.current && isListening) {
      recognitionRef.current.stop();
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    sendMessage(inputMessage);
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
        ai: "AI Tutor"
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
        ai: "Tutor AI"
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
        ai: "ครู AI"
      }
    };
    
    return translations[selectedInterfaceLanguage]?.[key] || defaultText;
  };

  // Home page component
  const HomePage = () => (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 via-indigo-50 to-purple-50">
      <div className="container mx-auto px-4 py-12">
        <div className="text-center mb-12">
          <h1 className="text-5xl font-bold text-gray-800 mb-4">
            {getTranslatedText('welcome', 'Welcome to TeaFlow')}
          </h1>
          <p className="text-xl text-gray-600">
            {getTranslatedText('subtitle', 'Part of AnTiMa - Learn Languages Through AI Conversations')}
          </p>
        </div>

        <div className="max-w-2xl mx-auto bg-white rounded-2xl shadow-xl p-8">
          <div className="space-y-6">
            {/* Interface Language Selection */}
            <div>
              <label className="block text-lg font-semibold text-gray-700 mb-3">
                {getTranslatedText('interfaceLanguage', 'Interface Language')}
              </label>
              <select
                value={selectedInterfaceLanguage}
                onChange={(e) => setSelectedInterfaceLanguage(e.target.value)}
                className="w-full p-4 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-transparent text-lg"
              >
                {Object.entries(languages.interface_languages).map(([key, label]) => (
                  <option key={key} value={key}>{label}</option>
                ))}
              </select>
            </div>

            {/* Target Language Selection */}
            <div>
              <label className="block text-lg font-semibold text-gray-700 mb-3">
                {getTranslatedText('targetLanguage', 'Language to Learn')}
              </label>
              <select
                value={selectedTargetLanguage}
                onChange={(e) => setSelectedTargetLanguage(e.target.value)}
                className="w-full p-4 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-transparent text-lg"
              >
                {Object.entries(languages.target_languages).map(([key, label]) => (
                  <option key={key} value={key}>{label}</option>
                ))}
              </select>
            </div>

            {/* Scenario Selection */}
            <div>
              <label className="block text-lg font-semibold text-gray-700 mb-3">
                {getTranslatedText('scenario', 'Learning Scenario')}
              </label>
              <div className="space-y-3">
                {Object.entries(scenarios).map(([key, scenario]) => {
                  const scenarioInfo = getScenarioInfo(key);
                  return (
                    <label key={key} className="flex items-center p-4 border border-gray-200 rounded-lg hover:bg-gray-50 cursor-pointer">
                      <input
                        type="radio"
                        name="scenario"
                        value={key}
                        checked={selectedScenario === key}
                        onChange={(e) => setSelectedScenario(e.target.value)}
                        className="mr-4 h-5 w-5 text-indigo-600"
                      />
                      <div>
                        <div className="font-semibold text-gray-800">{scenarioInfo.title}</div>
                        <div className="text-gray-600 text-sm">{scenarioInfo.description}</div>
                      </div>
                    </label>
                  );
                })}
              </div>
              
              {/* Custom Scenario Input */}
              {selectedScenario === 'custom' && (
                <div className="mt-4">
                  <label className="block text-lg font-semibold text-gray-700 mb-2">
                    {getTranslatedText('customScenario', 'Custom Scenario Description')}
                  </label>
                  <textarea
                    value={customScenario}
                    onChange={(e) => setCustomScenario(e.target.value)}
                    placeholder={getTranslatedText('customScenarioPlaceholder', "Describe your specific learning scenario...")}
                    className="w-full p-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-transparent resize-none"
                    rows={3}
                    required={selectedScenario === 'custom'}
                  />
                </div>
              )}
            </div>

            <button
              onClick={createNewSession}
              disabled={isLoading || (selectedScenario === 'custom' && !customScenario.trim())}
              className="w-full bg-indigo-600 hover:bg-indigo-700 text-white font-semibold py-4 px-6 rounded-lg transition duration-200 text-lg disabled:opacity-50"
            >
              {isLoading ? '...' : getTranslatedText('startLearning', 'Start Learning')}
            </button>
          </div>
        </div>
      </div>
    </div>
  );

  // Chat page component
  const ChatPage = () => (
    <div className="flex flex-col h-screen bg-gray-50">
      {/* Header */}
      <div className="bg-white shadow-sm border-b px-6 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-4">
            <button
              onClick={() => setCurrentPage('home')}
              className="text-gray-600 hover:text-gray-800 font-medium"
            >
              ← {getTranslatedText('backToHome', 'Back to Home')}
            </button>
            <div className="text-lg font-semibold text-gray-800">
              {languages.target_languages[selectedTargetLanguage]} • {
                selectedScenario === 'custom' 
                  ? `${getScenarioInfo(selectedScenario).title}: ${customScenario.substring(0, 30)}${customScenario.length > 30 ? '...' : ''}`
                  : getScenarioInfo(selectedScenario).title
              }
            </div>
          </div>
          <div className="flex items-center space-x-4">
            <button
              onClick={() => setIsVoiceMode(!isVoiceMode)}
              className={`px-4 py-2 rounded-lg font-medium transition duration-200 ${
                isVoiceMode
                  ? 'bg-green-100 text-green-800 border border-green-300'
                  : 'bg-gray-100 text-gray-600 border border-gray-300'
              }`}
            >
              {isVoiceMode ? '🎤 ' + getTranslatedText('voiceMode', 'Voice Mode') : '💬 ' + getTranslatedText('textMode', 'Text Mode')}
            </button>
          </div>
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-6 py-4">
        <div className="max-w-4xl mx-auto space-y-4">
          {messages.map((message, index) => (
            <div key={index} className={`flex ${message.isUser ? 'justify-end' : 'justify-start'}`}>
              <div className={`max-w-xs lg:max-w-md px-4 py-3 rounded-lg ${
                message.isUser
                  ? 'bg-indigo-600 text-white'
                  : 'bg-white text-gray-800 shadow-sm border border-gray-200'
              }`}>
                <div className="text-sm font-medium mb-1">
                  {message.isUser ? getTranslatedText('you', 'You') : getTranslatedText('ai', 'AI Tutor')}
                </div>
                <div className="whitespace-pre-wrap">
                  {message.isUser ? message.user_message : message.ai_response}
                </div>
              </div>
            </div>
          ))}
          <div ref={messagesEndRef} />
        </div>
      </div>

      {/* Input */}
      <div className="bg-white border-t px-6 py-4">
        <div className="max-w-4xl mx-auto">
          <form onSubmit={handleSubmit} className="flex items-center space-x-4">
            <div className="flex-1 relative">
              <input
                type="text"
                value={inputMessage}
                onChange={(e) => setInputMessage(e.target.value)}
                placeholder={getTranslatedText('typePlaceholder', 'Type your message...')}
                className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
                disabled={isLoading}
              />
              {isVoiceMode && (
                <button
                  type="button"
                  onClick={isListening ? stopListening : startListening}
                  className={`absolute right-3 top-3 p-1 rounded ${
                    isListening ? 'text-red-600' : 'text-gray-400 hover:text-indigo-600'
                  }`}
                >
                  {isListening ? '🔴' : '🎤'}
                </button>
              )}
            </div>
            <button
              type="submit"
              disabled={isLoading || !inputMessage.trim()}
              className="px-6 py-3 bg-indigo-600 hover:bg-indigo-700 text-white font-medium rounded-lg disabled:opacity-50 disabled:cursor-not-allowed transition duration-200"
            >
              {getTranslatedText('send', 'Send')}
            </button>
          </form>
          {isListening && (
            <div className="text-center mt-2 text-gray-600">
              {getTranslatedText('listening', 'Listening...')}
            </div>
          )}
        </div>
      </div>
    </div>
  );

  return (
    <div className="App">
      {currentPage === 'home' ? <HomePage /> : <ChatPage />}
    </div>
  );
}

export default App;