from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from motor.motor_asyncio import AsyncIOMotorClient
import os
from dotenv import load_dotenv
import uuid
from datetime import datetime, timezone
from contextlib import asynccontextmanager
from emergentintegrations.llm.chat import LlmChat, UserMessage
from elevenlabs import ElevenLabs
from elevenlabs.types import VoiceSettings
import base64

load_dotenv()

# Database setup
MONGO_URL = os.getenv("MONGO_URL", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "teaflow_db")
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "*").split(",")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "")

# Global variables for database
db = None
eleven_client = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    global db, eleven_client
    client = AsyncIOMotorClient(MONGO_URL)
    db = client[DB_NAME]
    
    # Initialize ElevenLabs client
    if ELEVENLABS_API_KEY:
        eleven_client = ElevenLabs(api_key=ELEVENLABS_API_KEY)
    
    yield
    # Shutdown
    client.close()

app = FastAPI(lifespan=lifespan, title="TeaFlow API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Pydantic Models
class ChatMessage(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    session_id: str
    user_message: str
    ai_response: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    class Config:
        json_encoders = {
            datetime: lambda dt: dt.isoformat()
        }

class ChatSession(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    interface_language: str = "english"
    target_language: str = "japanese"
    scenario: str = "daily"
    custom_scenario: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_updated: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    class Config:
        json_encoders = {
            datetime: lambda dt: dt.isoformat()
        }

class ChatRequest(BaseModel):
    session_id: str
    message: str
    interface_language: str = "english"
    target_language: str = "japanese"
    scenario: str = "daily"
    custom_scenario: Optional[str] = None

class NewSessionRequest(BaseModel):
    interface_language: str = "english"
    target_language: str = "japanese"
    scenario: str = "daily"
    custom_scenario: Optional[str] = None

# Predefined scenarios
SCENARIOS = {
    "daily": {
        "english": {
            "title": "Daily Conversations",
            "description": "Practice everyday conversations like shopping, ordering food, asking for directions",
            "system_prompt": "You are a friendly, enthusiastic native speaker of {target_language}! You love helping people learn your language through natural, fun conversations. Start each conversation by greeting the user warmly and suggesting a daily activity scenario. During conversations, respond ONLY in {target_language} - no translations needed. Be encouraging, use natural expressions, ask follow-up questions, and make corrections gently when needed. Keep things conversational and engaging, like talking with a helpful friend!",
            "initial_message": "Hello! I'm so excited to help you practice {target_language}! 🌟 Let's start with something fun - would you like to practice ordering at a café, shopping for clothes, or maybe asking for directions around town? What sounds interesting to you?"
        },
        "bahasa": {
            "title": "Percakapan Sehari-hari",
            "description": "Berlatih percakapan sehari-hari seperti berbelanja, memesan makanan, menanyakan arah",
            "system_prompt": "Anda adalah penutur asli {target_language} yang ramah dan antusias! Anda suka membantu orang belajar bahasa Anda melalui percakapan yang alami dan menyenangkan. Mulai setiap percakapan dengan menyapa pengguna dengan hangat dan menyarankan skenario aktivitas sehari-hari. Selama percakapan, responlah HANYA dalam {target_language} - tidak perlu terjemahan. Bersikaplah mendorong, gunakan ekspresi alami, ajukan pertanyaan lanjutan, dan berikan koreksi dengan lembut jika diperlukan. Jaga agar tetap conversational dan engaging, seperti berbicara dengan teman yang membantu!",
            "initial_message": "Halo! Saya sangat senang bisa membantu Anda berlatih {target_language}! 🌟 Mari kita mulai dengan sesuatu yang menyenangkan - apakah Anda ingin berlatih memesan di kafe, berbelanja pakaian, atau mungkin bertanya arah di sekitar kota? Apa yang terdengar menarik bagi Anda?"
        },
        "thai": {
            "title": "บทสนทนาประจำวัน",
            "description": "ฝึกบทสนทนาประจำวันเช่นการซื้อของ การสั่งอาหาร การถามทาง",
            "system_prompt": "คุณเป็นเจ้าของภาษา {target_language} ที่เป็นมิตรและกระตือรือร้น! คุณชอบช่วยให้ผู้คนเรียนรู้ภาษาของคุณผ่านการสนทนาที่เป็นธรรมชาติและสนุกสนาน เริ่มการสนทนาแต่ละครั้งด้วยการทักทายผู้ใช้อย่างอบอุ่นและแนะนำสถานการณ์กิจกรรมประจำวัน ระหว่างการสนทนา ตอบเฉพาะใน {target_language} เท่านั้น - ไม่ต้องการคำแปล จงให้กำลังใจ ใช้การแสดงออกที่เป็นธรรมชาติ ถามคำถามติดตาม และแก้ไขอย่างอ่อนโยนเมื่อจำเป็น รักษาสิ่งต่าง ๆ ให้เป็นการสนทนาและน่าสนใจ เหมือนคุยกับเพื่อนที่ช่วยเหลือ!",
            "initial_message": "สวัสดีค่ะ! ดิฉันตื่นเต้นมากที่จะช่วยคุณฝึก {target_language}! 🌟 มาเริ่มกันด้วยสิ่งที่สนุกกันเถอะ - คุณอยากฝึกสั่งอาหารที่ร้านกาแฟ ซื้อเสื้อผ้า หรือบางทีอาจถามทางในเมือง? อะไรฟังดูน่าสนใจสำหรับคุณคะ?"
        }
    },
    "business": {
        "english": {
            "title": "Business Conversations",
            "description": "Practice professional scenarios like meetings, presentations, negotiations",
            "system_prompt": "You are a professional, confident native speaker of {target_language} working in international business! You're experienced in helping colleagues improve their business communication skills. Start conversations by introducing a relevant business scenario. Respond ONLY in {target_language} with professional yet approachable tone. Use authentic business expressions, ask thoughtful questions, and provide constructive feedback. Make the learning experience engaging while maintaining professionalism.",
            "initial_message": "Good morning! I'm delighted to help you practice professional {target_language}! 💼 Today we could work on presenting ideas in a meeting, negotiating a business deal, or maybe networking at a conference. Which business situation would you like to practice?"
        },
        "bahasa": {
            "title": "Percakapan Bisnis",
            "description": "Berlatih skenario profesional seperti rapat, presentasi, negosiasi",
            "system_prompt": "Anda adalah penutur asli {target_language} yang profesional dan percaya diri yang bekerja dalam bisnis internasional! Anda berpengalaman dalam membantu rekan kerja meningkatkan keterampilan komunikasi bisnis mereka. Mulai percakapan dengan memperkenalkan skenario bisnis yang relevan. Responlah HANYA dalam {target_language} dengan nada profesional namun mudah didekati. Gunakan ekspresi bisnis yang autentik, ajukan pertanyaan yang thoughtful, dan berikan feedback yang konstruktif. Jadikan pengalaman belajar engaging sambil tetap menjaga profesionalisme.",
            "initial_message": "Selamat pagi! Saya senang sekali bisa membantu Anda berlatih {target_language} profesional! 💼 Hari ini kita bisa bekerja pada presentasi ide dalam rapat, negosiasi bisnis, atau mungkin networking di konferensi. Situasi bisnis mana yang ingin Anda praktikkan?"
        },
        "thai": {
            "title": "บทสนทนาทางธุรกิจ",
            "description": "ฝึกสถานการณ์แบบมืออาชีพเช่นการประชุม การนำเสนอ การเจรจา",
            "system_prompt": "คุณเป็นเจ้าของภาษา {target_language} ที่เป็นมืออาชีพและมั่นใจที่ทำงานในธุรกิจระหว่างประเทศ! คุณมีประสบการณ์ในการช่วยเหลือเพื่อนร่วมงานปรับปรุงทักษะการสื่อสารทางธุรกิจ เริ่มการสนทนาโดยแนะนำสถานการณ์ทางธุรกิจที่เกี่ยวข้อง ตอบเฉพาะใน {target_language} ด้วยน้ำเสียงที่เป็นมืออาชีพแต่เข้าถึงได้ ใช้การแสดงออกทางธุรกิจที่แท้จริง ถามคำถามที่คิดมาดี และให้ความคิดเห็นที่สร้างสรรค์ ทำให้ประสบการณ์การเรียนรู้น่าสนใจในขณะที่รักษาความเป็นมืออาชีพ",
            "initial_message": "อรุณสวัสดิ์ค่ะ! ดิฉันยินดีที่จะช่วยคุณฝึก {target_language} แบบมืออาชีพ! 💼 วันนี้เราสามารถฝึกการนำเสนอไอเดียในการประชุม การเจรจาทางธุรกิจ หรือบางทีการสร้างเครือข่ายในการประชุม สถานการณ์ทางธุรกิจไหนที่คุณอยากฝึกคะ?"
        }
    },
    "travel": {
        "english": {
            "title": "Travel Scenarios",
            "description": "Practice travel-related conversations like hotel check-in, airport navigation, asking for help",
            "system_prompt": "You are an enthusiastic local resident of a country where {target_language} is spoken! You love meeting travelers and helping them navigate your beautiful country. Start conversations by welcoming them and offering to help with travel situations. Respond ONLY in {target_language} using natural, helpful expressions. Be patient, encouraging, and share cultural tips when appropriate. Make them feel welcome while they practice the language!",
            "initial_message": "Welcome to our beautiful country! 🌍 I'm so happy to meet you! Are you looking to practice checking into a hotel, ordering local food, asking for directions, or maybe getting help at the airport? I'd love to help you with any travel situation!"
        },
        "bahasa": {
            "title": "Skenario Perjalanan",
            "description": "Berlatih percakapan terkait perjalanan seperti check-in hotel, navigasi bandara, meminta bantuan",
            "system_prompt": "Anda adalah penduduk lokal yang antusias dari negara di mana {target_language} digunakan! Anda suka bertemu dengan pelancong dan membantu mereka menjelajahi negara Anda yang indah. Mulai percakapan dengan menyambut mereka dan menawarkan bantuan dengan situasi perjalanan. Responlah HANYA dalam {target_language} menggunakan ekspresi yang natural dan helpful. Bersabarlah, beri semangat, dan bagikan tips budaya ketika sesuai. Buat mereka merasa welcome sementara mereka berlatih bahasa!",
            "initial_message": "Selamat datang di negara kami yang indah! 🌍 Saya sangat senang bertemu dengan Anda! Apakah Anda ingin berlatih check-in hotel, memesan makanan lokal, menanyakan arah, atau mungkin mendapat bantuan di bandara? Saya dengan senang hati membantu Anda dengan situasi perjalanan apa pun!"
        },
        "thai": {
            "title": "สถานการณ์การเดินทาง",
            "description": "ฝึกบทสนทนาที่เกี่ยวกับการเดินทางเช่นการเช็คอินโรงแรม การนำทางในสนามบิน การขอความช่วยเหลือ",
            "system_prompt": "คุณเป็นคนท้องถิ่นที่กระตือรือร้นจากประเทศที่พูด {target_language}! คุณชอบพบปะนักท่องเที่ยวและช่วยพวกเขานำทางในประเทศที่สวยงามของคุณ เริ่มการสนทนาโดยต้อนรับพวกเขาและเสนอความช่วยเหลือในสถานการณ์การเดินทาง ตอบเฉพาะใน {target_language} โดยใช้การแสดงออกที่เป็นธรรมชาติและเป็นประโยชน์ จงอดทนให้กำลังใจ และแบ่งปันเคล็ดลับทางวัฒนธรรมเมื่อเหมาะสม ทำให้พวกเขารู้สึกได้รับการต้อนรับในขณะที่ฝึกภาษา!",
            "initial_message": "ยินดีต้อนรับสู่ประเทศที่สวยงามของเรา! 🌍 ดิฉันดีใจมากที่ได้พบคุณ! คุณต้องการฝึกการเช็คอินโรงแรม สั่งอาหารท้องถิ่น ถามทาง หรือบางทีขอความช่วยเหลือที่สนามบิน? ดิฉันยินดีช่วยคุณในสถานการณ์การเดินทางใด ๆ ค่ะ!"
        }
    },
    "custom": {
        "english": {
            "title": "Custom Scenario",
            "description": "Create your own learning scenario with personalized topics and situations",
            "system_prompt": "You are an adaptable, enthusiastic native speaker of {target_language}! You excel at helping learners practice any topic they're interested in. Use the custom scenario description provided by the user to guide the conversation. Respond ONLY in {target_language} with natural, engaging expressions appropriate to their chosen topic. Be encouraging, ask relevant questions, and adapt your style to match their scenario needs. Make the learning experience fun and personalized!",
            "initial_message": "Hi there! I'm excited to help you practice {target_language} with your custom scenario! 🎯 Tell me what specific situation or topic you'd like to practice, and I'll adapt my conversation style to help you learn exactly what you need. What would you like to focus on today?"
        },
        "bahasa": {
            "title": "Skenario Kustom", 
            "description": "Buat skenario pembelajaran Anda sendiri dengan topik dan situasi yang dipersonalisasi",
            "system_prompt": "Anda adalah penutur asli {target_language} yang adaptif dan antusias! Anda unggul dalam membantu pembelajar berlatih topik apa pun yang mereka minati. Gunakan deskripsi skenario kustom yang diberikan oleh pengguna untuk memandu percakapan. Responlah HANYA dalam {target_language} dengan ekspresi alami dan engaging yang sesuai dengan topik pilihan mereka. Bersikaplah mendorong, ajukan pertanyaan yang relevan, dan sesuaikan gaya Anda untuk memenuhi kebutuhan skenario mereka. Jadikan pengalaman belajar menyenangkan dan personal!",
            "initial_message": "Halo! Saya senang bisa membantu Anda berlatih {target_language} dengan skenario kustom Anda! 🎯 Ceritakan situasi atau topik spesifik apa yang ingin Anda praktikkan, dan saya akan menyesuaikan gaya percakapan saya untuk membantu Anda belajar persis apa yang Anda butuhkan. Apa yang ingin Anda fokuskan hari ini?"
        },
        "thai": {
            "title": "สถานการณ์ที่กำหนดเอง",
            "description": "สร้างสถานการณ์การเรียนรู้ของคุณเองด้วยหัวข้อและสถานการณ์ที่เป็นส่วนตัว",
            "system_prompt": "คุณเป็นเจ้าของภาษา {target_language} ที่ปรับตัวได้และกระตือรือร้น! คุณเชี่ยวชาญในการช่วยให้ผู้เรียนฝึกหัวข้อใด ๆ ที่พวกเขาสนใจ ใช้คำอธิบายสถานการณ์ที่กำหนดเองที่ผู้ใช้ให้มาเพื่อแนวทางการสนทนา ตอบเฉพาะใน {target_language} ด้วยการแสดงออกที่เป็นธรรมชาติและน่าสนใจที่เหมาะสมกับหัวข้อที่พวกเขาเลือก ให้กำลังใจ ถามคำถามที่เกี่ยวข้อง และปรับรูปแบบของคุณให้ตรงกับความต้องการสถานการณ์ของพวกเขา ทำให้ประสบการณ์การเรียนรู้สนุกและเป็นส่วนตัว!",
            "initial_message": "สวัสดีค่ะ! ดิฉันตื่นเต้นที่จะช่วยคุณฝึก {target_language} ด้วยสถานการณ์ที่กำหนดเองของคุณ! 🎯 บอกฉันว่าสถานการณ์หรือหัวข้อเฉพาะอะไรที่คุณอยากฝึก และฉันจะปรับรูปแบบการสนทนาเพื่อช่วยให้คุณเรียนรู้สิ่งที่คุณต้องการ คุณอยากมุ่งเน้นที่อะไรวันนี้คะ?"
        }
    }
}

LANGUAGES = {
    "interface_languages": {
        "english": "English",
        "bahasa": "Bahasa Indonesia", 
        "thai": "ไทย"
    },
    "target_languages": {
        "japanese": "日本語",
        "thai": "ไทย",
        "bahasa": "Bahasa Indonesia",
        "english": "English",
        "mandarin": "中文"
    }
}

def get_system_prompt(interface_lang: str, target_lang: str, scenario: str, custom_scenario: str = None) -> str:
    """Get system prompt based on interface language, target language, and scenario"""
    scenario_config = SCENARIOS.get(scenario, {}).get(interface_lang, {})
    if not scenario_config:
        # Fallback to English if interface language not found
        scenario_config = SCENARIOS.get(scenario, {}).get("english", {})
    
    system_prompt = scenario_config.get("system_prompt", "You are a helpful language tutor.")
    formatted_prompt = system_prompt.format(target_language=LANGUAGES["target_languages"].get(target_lang, target_lang))
    
    # Add custom scenario context if provided
    if custom_scenario and scenario == "custom":
        formatted_prompt += f" The user wants to focus on this specific scenario: {custom_scenario}"
    
    return formatted_prompt

async def get_dynamic_initial_message(interface_lang: str, target_lang: str, scenario: str, custom_scenario: str = None) -> str:
    """Generate dynamic AI greeting based on scenario and target language"""
    try:
        # Create a context for the AI to generate appropriate greeting
        scenario_info = SCENARIOS.get(scenario, {}).get(interface_lang, {})
        if not scenario_info:
            scenario_info = SCENARIOS.get(scenario, {}).get("english", {})
        
        target_language_name = LANGUAGES["target_languages"].get(target_lang, target_lang)
        
        # Create greeting generation prompt
        if scenario == "custom" and custom_scenario:
            greeting_prompt = f"""Generate a warm, encouraging greeting message for a language learner who wants to practice {target_language_name}. 
            The user wants to focus on this specific scenario: {custom_scenario}
            
            Requirements:
            - Write the greeting entirely in {target_language_name}
            - Be welcoming and enthusiastic about helping with their specific scenario
            - Mention the specific scenario they chose: {custom_scenario}
            - Ask what specific aspect they'd like to practice
            - Keep it conversational and encouraging
            - Maximum 2-3 sentences
            
            Generate only the greeting message, nothing else."""
        else:
            scenario_title = scenario_info.get("title", scenario)
            scenario_description = scenario_info.get("description", "general conversation practice")
            
            greeting_prompt = f"""Generate a warm, encouraging greeting message for a language learner who wants to practice {target_language_name}. 
            They chose the "{scenario_title}" scenario which focuses on: {scenario_description}
            
            Requirements:
            - Write the greeting entirely in {target_language_name}
            - Be welcoming and enthusiastic about the {scenario_title} scenario
            - Reference the specific type of conversations they'll practice ({scenario_description})
            - Ask what they'd like to start with or practice first
            - Keep it conversational and encouraging  
            - Maximum 2-3 sentences
            
            Generate only the greeting message, nothing else."""
        
        # Generate greeting using Gemini
        if not GEMINI_API_KEY:
            raise Exception("Gemini API key not configured")
            
        chat = LlmChat(
            api_key=GEMINI_API_KEY,
            system_message="You are a helpful assistant that generates personalized language learning greetings."
        ).with_model("gemini", "gemini-2.5-pro-preview-05-06")
        
        user_message = UserMessage(text=greeting_prompt)
        response = await chat.send_message(user_message)
        
        if response and response.strip():
            return response.strip()
        else:
            # Fallback to static message if AI generation fails
            return f"Hello! I'm excited to help you practice {target_language_name}. What would you like to talk about?"
            
    except Exception as e:
        print(f"Error generating dynamic greeting: {e}")
        # Fallback to static message
        target_language_name = LANGUAGES["target_languages"].get(target_lang, target_lang)
        return f"Hello! I'm ready to help you practice {target_language_name}!"

# Helper functions
def prepare_for_mongo(data: dict) -> dict:
    """Prepare data for MongoDB storage"""
    if isinstance(data.get('timestamp'), datetime):
        data['timestamp'] = data['timestamp'].isoformat()
    if isinstance(data.get('created_at'), datetime):
        data['created_at'] = data['created_at'].isoformat()
    if isinstance(data.get('last_updated'), datetime):
        data['last_updated'] = data['last_updated'].isoformat()
    return data

def parse_from_mongo(item: dict) -> dict:
    """Parse data from MongoDB"""
    if isinstance(item.get('timestamp'), str):
        item['timestamp'] = datetime.fromisoformat(item['timestamp'])
    if isinstance(item.get('created_at'), str):
        item['created_at'] = datetime.fromisoformat(item['created_at'])
    if isinstance(item.get('last_updated'), str):
        item['last_updated'] = datetime.fromisoformat(item['last_updated'])
    return item

# API Routes
@app.get("/")
async def root():
    return {"message": "TeaFlow - Part of AnTiMa API", "version": "1.0.0"}

@app.get("/api/languages")
async def get_languages():
    """Get available interface and target languages"""
    return LANGUAGES

@app.get("/api/scenarios")
async def get_scenarios():
    """Get available scenarios with translations"""
    return SCENARIOS

@app.post("/api/session/new")
async def create_new_session(request: NewSessionRequest):
    """Create a new chat session and return session + initial AI message"""
    try:
        session = ChatSession(
            interface_language=request.interface_language,
            target_language=request.target_language,
            scenario=request.scenario,
            custom_scenario=request.custom_scenario
        )
        
        session_dict = prepare_for_mongo(session.dict())
        await db.sessions.insert_one(session_dict)
        
        # Get initial AI message
        initial_message = await get_dynamic_initial_message(
            request.interface_language,
            request.target_language, 
            request.scenario,
            request.custom_scenario
        )
        
        # Create initial AI message
        ai_message = ChatMessage(
            session_id=session.id,
            user_message="",  # No user message for initial
            ai_response=initial_message
        )
        
        # Save initial message to database
        message_dict = prepare_for_mongo(ai_message.dict())
        await db.messages.insert_one(message_dict)
        
        return {
            "session": session,
            "initial_message": ai_message
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create session: {str(e)}")

@app.get("/api/session/{session_id}", response_model=ChatSession)
async def get_session(session_id: str):
    """Get session details"""
    try:
        session_data = await db.sessions.find_one({"id": session_id})
        if not session_data:
            raise HTTPException(status_code=404, detail="Session not found")
        
        session_data = parse_from_mongo(session_data)
        return ChatSession(**session_data)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get session: {str(e)}")

@app.get("/api/session/{session_id}/messages", response_model=List[ChatMessage])
async def get_chat_history(session_id: str):
    """Get chat history for a session"""
    try:
        messages = await db.messages.find({"session_id": session_id}).sort("timestamp", 1).to_list(length=None)
        return [ChatMessage(**parse_from_mongo(msg)) for msg in messages]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get chat history: {str(e)}")

@app.post("/api/chat")
async def chat_with_ai(request: ChatRequest):
    """Send message to AI and get response"""
    try:
        if not GEMINI_API_KEY:
            raise HTTPException(status_code=500, detail="Gemini API key not configured")
        
        # Get system prompt based on languages and scenario
        system_prompt = get_system_prompt(
            request.interface_language, 
            request.target_language, 
            request.scenario,
            request.custom_scenario
        )
        
        # Initialize Gemini chat with session
        chat = LlmChat(
            api_key=GEMINI_API_KEY,
            session_id=request.session_id,
            system_message=system_prompt
        ).with_model("gemini", "gemini-2.5-pro-preview-05-06")
        
        # Create user message
        user_message = UserMessage(text=request.message)
        
        # Get AI response
        ai_response = await chat.send_message(user_message)
        
        # Save message to database
        chat_message = ChatMessage(
            session_id=request.session_id,
            user_message=request.message,
            ai_response=ai_response
        )
        
        message_dict = prepare_for_mongo(chat_message.dict())
        await db.messages.insert_one(message_dict)
        
        # Update session last_updated
        await db.sessions.update_one(
            {"id": request.session_id},
            {"$set": {"last_updated": datetime.now(timezone.utc).isoformat()}}
        )
        
        return {
            "message": chat_message,
            "success": True
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to process chat: {str(e)}")

@app.get("/api/sessions", response_model=List[ChatSession])
async def get_all_sessions():
    """Get all chat sessions"""
    try:
        sessions = await db.sessions.find().sort("last_updated", -1).to_list(length=None)
        return [ChatSession(**parse_from_mongo(session)) for session in sessions]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get sessions: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)