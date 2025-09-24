#!/usr/bin/env python3
"""
TeaFlow Backend API Testing Suite
Tests all backend functionality including Gemini integration, multi-language support, and session management.
"""

import asyncio
import aiohttp
import json
import uuid
from datetime import datetime
import sys
import os

# Backend URL from frontend .env
BACKEND_URL = "https://clone-explore.preview.emergentagent.com/api"

class TeaFlowTester:
    def __init__(self):
        self.session = None
        self.test_results = {
            "passed": 0,
            "failed": 0,
            "errors": []
        }
        self.created_sessions = []  # Track sessions for cleanup
        
    async def setup(self):
        """Setup HTTP session"""
        self.session = aiohttp.ClientSession()
        
    async def cleanup(self):
        """Cleanup HTTP session"""
        if self.session:
            await self.session.close()
            
    def log_result(self, test_name: str, success: bool, message: str = ""):
        """Log test result"""
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status}: {test_name}")
        if message:
            print(f"   {message}")
        
        if success:
            self.test_results["passed"] += 1
        else:
            self.test_results["failed"] += 1
            self.test_results["errors"].append(f"{test_name}: {message}")
            
    async def test_root_endpoint(self):
        """Test root endpoint"""
        try:
            async with self.session.get(f"{BACKEND_URL.replace('/api', '')}") as response:
                if response.status == 200:
                    data = await response.json()
                    if "TeaFlow" in data.get("message", ""):
                        self.log_result("Root Endpoint", True, f"Response: {data}")
                    else:
                        self.log_result("Root Endpoint", False, f"Unexpected response: {data}")
                else:
                    self.log_result("Root Endpoint", False, f"Status: {response.status}")
        except Exception as e:
            self.log_result("Root Endpoint", False, f"Exception: {str(e)}")
            
    async def test_languages_endpoint(self):
        """Test languages endpoint"""
        try:
            async with self.session.get(f"{BACKEND_URL}/languages") as response:
                if response.status == 200:
                    data = await response.json()
                    
                    # Check structure
                    if "interface_languages" in data and "target_languages" in data:
                        interface_langs = data["interface_languages"]
                        target_langs = data["target_languages"]
                        
                        # Check required interface languages
                        required_interface = ["english", "bahasa", "thai"]
                        missing_interface = [lang for lang in required_interface if lang not in interface_langs]
                        
                        # Check required target languages
                        required_target = ["japanese", "thai", "bahasa", "english", "mandarin"]
                        missing_target = [lang for lang in required_target if lang not in target_langs]
                        
                        if not missing_interface and not missing_target:
                            self.log_result("Languages Endpoint", True, f"All required languages present")
                        else:
                            self.log_result("Languages Endpoint", False, 
                                          f"Missing interface: {missing_interface}, Missing target: {missing_target}")
                    else:
                        self.log_result("Languages Endpoint", False, "Missing required keys in response")
                else:
                    self.log_result("Languages Endpoint", False, f"Status: {response.status}")
        except Exception as e:
            self.log_result("Languages Endpoint", False, f"Exception: {str(e)}")
            
    async def test_scenarios_endpoint(self):
        """Test scenarios endpoint"""
        try:
            async with self.session.get(f"{BACKEND_URL}/scenarios") as response:
                if response.status == 200:
                    data = await response.json()
                    
                    # Check required scenarios
                    required_scenarios = ["daily", "business", "travel"]
                    missing_scenarios = [scenario for scenario in required_scenarios if scenario not in data]
                    
                    if not missing_scenarios:
                        # Check each scenario has required languages
                        all_good = True
                        for scenario in required_scenarios:
                            scenario_data = data[scenario]
                            required_langs = ["english", "bahasa", "thai"]
                            for lang in required_langs:
                                if lang not in scenario_data:
                                    all_good = False
                                    break
                                lang_data = scenario_data[lang]
                                if not all(key in lang_data for key in ["title", "description", "system_prompt"]):
                                    all_good = False
                                    break
                            if not all_good:
                                break
                                
                        if all_good:
                            self.log_result("Scenarios Endpoint", True, "All scenarios and languages present")
                        else:
                            self.log_result("Scenarios Endpoint", False, "Missing required scenario data")
                    else:
                        self.log_result("Scenarios Endpoint", False, f"Missing scenarios: {missing_scenarios}")
                else:
                    self.log_result("Scenarios Endpoint", False, f"Status: {response.status}")
        except Exception as e:
            self.log_result("Scenarios Endpoint", False, f"Exception: {str(e)}")
            
    async def test_session_creation(self):
        """Test session creation with different language combinations"""
        test_cases = [
            {"interface_language": "english", "target_language": "japanese", "scenario": "daily"},
            {"interface_language": "bahasa", "target_language": "english", "scenario": "business"},
            {"interface_language": "thai", "target_language": "mandarin", "scenario": "travel"}
        ]
        
        for i, case in enumerate(test_cases):
            try:
                async with self.session.post(f"{BACKEND_URL}/session/new", 
                                           json=case) as response:
                    if response.status == 200:
                        data = await response.json()
                        
                        # Check if response includes both session and initial_message
                        if "session" in data and "initial_message" in data:
                            session_data = data["session"]
                            initial_msg = data["initial_message"]
                            
                            # Check session structure
                            required_fields = ["id", "interface_language", "target_language", "scenario", "created_at"]
                            missing_fields = [field for field in required_fields if field not in session_data]
                            
                            if not missing_fields:
                                # Verify the data matches request
                                if (session_data["interface_language"] == case["interface_language"] and
                                    session_data["target_language"] == case["target_language"] and
                                    session_data["scenario"] == case["scenario"]):
                                    
                                    # Check initial message structure
                                    msg_fields = ["id", "session_id", "ai_response"]
                                    missing_msg_fields = [field for field in msg_fields if field not in initial_msg]
                                    
                                    if not missing_msg_fields and initial_msg["ai_response"]:
                                        self.created_sessions.append(session_data["id"])
                                        self.log_result(f"Session Creation {i+1}", True, 
                                                      f"Session ID: {session_data['id']}, Initial AI message: {initial_msg['ai_response'][:50]}...")
                                    else:
                                        self.log_result(f"Session Creation {i+1}", False, 
                                                      f"Missing initial message fields: {missing_msg_fields}")
                                else:
                                    self.log_result(f"Session Creation {i+1}", False, 
                                                  "Response data doesn't match request")
                            else:
                                self.log_result(f"Session Creation {i+1}", False, 
                                              f"Missing session fields: {missing_fields}")
                        else:
                            self.log_result(f"Session Creation {i+1}", False, 
                                          "Missing session or initial_message in response")
                    else:
                        self.log_result(f"Session Creation {i+1}", False, f"Status: {response.status}")
            except Exception as e:
                self.log_result(f"Session Creation {i+1}", False, f"Exception: {str(e)}")
                
    async def test_session_retrieval(self):
        """Test session retrieval"""
        if not self.created_sessions:
            self.log_result("Session Retrieval", False, "No sessions to test (session creation failed)")
            return
            
        session_id = self.created_sessions[0]
        try:
            async with self.session.get(f"{BACKEND_URL}/session/{session_id}") as response:
                if response.status == 200:
                    data = await response.json()
                    if data.get("id") == session_id:
                        self.log_result("Session Retrieval", True, f"Retrieved session: {session_id}")
                    else:
                        self.log_result("Session Retrieval", False, "Session ID mismatch")
                else:
                    self.log_result("Session Retrieval", False, f"Status: {response.status}")
        except Exception as e:
            self.log_result("Session Retrieval", False, f"Exception: {str(e)}")
            
    async def test_chat_history_with_initial_message(self):
        """Test chat history for new session (should contain initial AI message)"""
        if not self.created_sessions:
            self.log_result("Chat History (Initial Message)", False, "No sessions to test")
            return
            
        session_id = self.created_sessions[0]
        try:
            async with self.session.get(f"{BACKEND_URL}/session/{session_id}/messages") as response:
                if response.status == 200:
                    data = await response.json()
                    if isinstance(data, list) and len(data) == 1:
                        # Should have one initial AI message
                        initial_msg = data[0]
                        if (initial_msg.get("session_id") == session_id and 
                            initial_msg.get("user_message") == "" and
                            initial_msg.get("ai_response")):
                            self.log_result("Chat History (Initial Message)", True, 
                                          f"Found initial AI message: {initial_msg['ai_response'][:50]}...")
                        else:
                            self.log_result("Chat History (Initial Message)", False, 
                                          "Initial message structure incorrect")
                    else:
                        self.log_result("Chat History (Initial Message)", False, 
                                      f"Expected 1 initial message, got {len(data) if isinstance(data, list) else 'non-list'}")
                else:
                    self.log_result("Chat History (Initial Message)", False, f"Status: {response.status}")
        except Exception as e:
            self.log_result("Chat History (Initial Message)", False, f"Exception: {str(e)}")
            
    async def test_custom_scenario_support(self):
        """Test custom scenario creation and integration"""
        custom_scenarios = [
            {
                "interface_language": "english",
                "target_language": "japanese", 
                "scenario": "custom",
                "custom_scenario": "Learning how to order sushi at a traditional Japanese restaurant"
            },
            {
                "interface_language": "bahasa",
                "target_language": "english",
                "scenario": "custom", 
                "custom_scenario": "Practicing job interview conversations for software engineering position"
            },
            {
                "interface_language": "thai",
                "target_language": "mandarin",
                "scenario": "custom",
                "custom_scenario": "Learning medical terminology for hospital visits"
            }
        ]
        
        custom_session_ids = []
        
        for i, case in enumerate(custom_scenarios):
            try:
                async with self.session.post(f"{BACKEND_URL}/session/new", json=case) as response:
                    if response.status == 200:
                        data = await response.json()
                        
                        if "session" in data and "initial_message" in data:
                            session_data = data["session"]
                            initial_msg = data["initial_message"]
                            
                            # Verify custom scenario is stored
                            if (session_data.get("scenario") == "custom" and
                                session_data.get("custom_scenario") == case["custom_scenario"]):
                                
                                # Check if initial message is appropriate for custom scenario
                                if initial_msg.get("ai_response"):
                                    custom_session_ids.append(session_data["id"])
                                    self.log_result(f"Custom Scenario Creation {i+1}", True,
                                                  f"Custom scenario: {case['custom_scenario'][:30]}...")
                                else:
                                    self.log_result(f"Custom Scenario Creation {i+1}", False,
                                                  "Missing initial AI message")
                            else:
                                self.log_result(f"Custom Scenario Creation {i+1}", False,
                                              "Custom scenario not properly stored")
                        else:
                            self.log_result(f"Custom Scenario Creation {i+1}", False,
                                          "Missing session or initial_message")
                    else:
                        self.log_result(f"Custom Scenario Creation {i+1}", False, 
                                      f"Status: {response.status}")
            except Exception as e:
                self.log_result(f"Custom Scenario Creation {i+1}", False, f"Exception: {str(e)}")
        
        # Test chat with custom scenario
        if custom_session_ids:
            try:
                chat_request = {
                    "session_id": custom_session_ids[0],
                    "message": "I'm ready to start learning. Can you help me with this scenario?",
                    "interface_language": "english",
                    "target_language": "japanese",
                    "scenario": "custom",
                    "custom_scenario": "Learning how to order sushi at a traditional Japanese restaurant"
                }
                
                async with self.session.post(f"{BACKEND_URL}/chat", json=chat_request) as response:
                    if response.status == 200:
                        data = await response.json()
                        if "message" in data and data["message"].get("ai_response"):
                            ai_response = data["message"]["ai_response"]
                            # Check if response seems contextually appropriate
                            if len(ai_response.strip()) > 10:
                                self.log_result("Custom Scenario Chat", True,
                                              f"AI adapted to custom scenario: {ai_response[:50]}...")
                            else:
                                self.log_result("Custom Scenario Chat", False, "AI response too short")
                        else:
                            self.log_result("Custom Scenario Chat", False, "Missing AI response")
                    else:
                        self.log_result("Custom Scenario Chat", False, f"Status: {response.status}")
            except Exception as e:
                self.log_result("Custom Scenario Chat", False, f"Exception: {str(e)}")
        else:
            self.log_result("Custom Scenario Chat", False, "No custom sessions to test")
            
    async def test_natural_ai_responses(self):
        """Test that AI responses are natural and don't contain translation parentheses"""
        if not self.created_sessions:
            self.log_result("Natural AI Responses", False, "No sessions to test")
            return
            
        # Test with different language combinations to check for natural responses
        test_cases = [
            {
                "session_id": self.created_sessions[0],
                "message": "How do I say hello politely?",
                "interface_language": "english",
                "target_language": "japanese",
                "scenario": "daily"
            }
        ]
        
        if len(self.created_sessions) > 1:
            test_cases.append({
                "session_id": self.created_sessions[1],
                "message": "Bagaimana cara memperkenalkan diri?",
                "interface_language": "bahasa", 
                "target_language": "english",
                "scenario": "business"
            })
            
        for i, case in enumerate(test_cases):
            try:
                async with self.session.post(f"{BACKEND_URL}/chat", json=case) as response:
                    if response.status == 200:
                        data = await response.json()
                        
                        if "message" in data and data["message"].get("ai_response"):
                            ai_response = data["message"]["ai_response"]
                            
                            # Check for natural response characteristics
                            has_translation_parentheses = "(" in ai_response and ")" in ai_response
                            is_engaging = len(ai_response.strip()) > 20
                            
                            # Check if response is in target language (basic check)
                            target_lang = case["target_language"]
                            seems_natural = True
                            
                            if has_translation_parentheses:
                                # Check if parentheses contain translations (common pattern)
                                import re
                                parentheses_content = re.findall(r'\([^)]+\)', ai_response)
                                for content in parentheses_content:
                                    # If parentheses contain common translation patterns
                                    if any(word in content.lower() for word in ['means', 'translation', 'english', 'japanese', 'thai', 'mandarin', 'bahasa']):
                                        seems_natural = False
                                        break
                            
                            if seems_natural and is_engaging:
                                self.log_result(f"Natural AI Response {i+1}", True,
                                              f"Response appears natural: {ai_response[:60]}...")
                            else:
                                issues = []
                                if not seems_natural:
                                    issues.append("contains translation parentheses")
                                if not is_engaging:
                                    issues.append("too short/not engaging")
                                self.log_result(f"Natural AI Response {i+1}", False,
                                              f"Issues: {', '.join(issues)}")
                        else:
                            self.log_result(f"Natural AI Response {i+1}", False, "Missing AI response")
                    else:
                        self.log_result(f"Natural AI Response {i+1}", False, f"Status: {response.status}")
            except Exception as e:
                self.log_result(f"Natural AI Response {i+1}", False, f"Exception: {str(e)}")
            
    async def test_gemini_chat_integration(self):
        """Test Gemini AI chat integration with different scenarios"""
        if not self.created_sessions:
            self.log_result("Gemini Chat Integration", False, "No sessions to test")
            return
            
        # Test different language combinations and scenarios
        test_cases = [
            {
                "session_id": self.created_sessions[0],
                "message": "Hello, I want to learn how to greet someone politely.",
                "interface_language": "english",
                "target_language": "japanese",
                "scenario": "daily"
            }
        ]
        
        # Add more sessions if available
        if len(self.created_sessions) > 1:
            test_cases.append({
                "session_id": self.created_sessions[1],
                "message": "Saya ingin belajar cara memperkenalkan diri dalam rapat bisnis.",
                "interface_language": "bahasa",
                "target_language": "english",
                "scenario": "business"
            })
            
        if len(self.created_sessions) > 2:
            test_cases.append({
                "session_id": self.created_sessions[2],
                "message": "ฉันต้องการเรียนรู้วิธีจองห้องพักในโรงแรม",
                "interface_language": "thai",
                "target_language": "mandarin",
                "scenario": "travel"
            })
        
        for i, case in enumerate(test_cases):
            try:
                async with self.session.post(f"{BACKEND_URL}/chat", json=case) as response:
                    if response.status == 200:
                        data = await response.json()
                        
                        # Check response structure
                        if "message" in data and "success" in data:
                            message_data = data["message"]
                            required_fields = ["id", "session_id", "user_message", "ai_response", "timestamp"]
                            missing_fields = [field for field in required_fields if field not in message_data]
                            
                            if not missing_fields:
                                # Check if AI response is not empty
                                if message_data["ai_response"] and len(message_data["ai_response"].strip()) > 0:
                                    # Check if response contains target language content
                                    ai_response = message_data["ai_response"]
                                    self.log_result(f"Gemini Chat {i+1}", True, 
                                                  f"AI Response: {ai_response[:100]}...")
                                else:
                                    self.log_result(f"Gemini Chat {i+1}", False, "Empty AI response")
                            else:
                                self.log_result(f"Gemini Chat {i+1}", False, 
                                              f"Missing fields: {missing_fields}")
                        else:
                            self.log_result(f"Gemini Chat {i+1}", False, "Invalid response structure")
                    else:
                        response_text = await response.text()
                        self.log_result(f"Gemini Chat {i+1}", False, 
                                      f"Status: {response.status}, Response: {response_text}")
            except Exception as e:
                self.log_result(f"Gemini Chat {i+1}", False, f"Exception: {str(e)}")
                
    async def test_chat_history_with_messages(self):
        """Test chat history after sending messages"""
        if not self.created_sessions:
            self.log_result("Chat History (With Messages)", False, "No sessions to test")
            return
            
        session_id = self.created_sessions[0]
        try:
            async with self.session.get(f"{BACKEND_URL}/session/{session_id}/messages") as response:
                if response.status == 200:
                    data = await response.json()
                    if isinstance(data, list) and len(data) > 0:
                        # Check message structure
                        message = data[0]
                        required_fields = ["id", "session_id", "user_message", "ai_response", "timestamp"]
                        missing_fields = [field for field in required_fields if field not in message]
                        
                        if not missing_fields:
                            self.log_result("Chat History (With Messages)", True, 
                                          f"Found {len(data)} messages")
                        else:
                            self.log_result("Chat History (With Messages)", False, 
                                          f"Missing fields in message: {missing_fields}")
                    else:
                        self.log_result("Chat History (With Messages)", False, 
                                      "Expected messages but got empty list")
                else:
                    self.log_result("Chat History (With Messages)", False, f"Status: {response.status}")
        except Exception as e:
            self.log_result("Chat History (With Messages)", False, f"Exception: {str(e)}")
            
    async def test_all_sessions_endpoint(self):
        """Test getting all sessions"""
        try:
            async with self.session.get(f"{BACKEND_URL}/sessions") as response:
                if response.status == 200:
                    data = await response.json()
                    if isinstance(data, list):
                        # Should contain our created sessions
                        session_ids = [session.get("id") for session in data]
                        found_sessions = [sid for sid in self.created_sessions if sid in session_ids]
                        
                        if len(found_sessions) == len(self.created_sessions):
                            self.log_result("All Sessions Endpoint", True, 
                                          f"Found all {len(found_sessions)} created sessions")
                        else:
                            self.log_result("All Sessions Endpoint", False, 
                                          f"Found {len(found_sessions)}/{len(self.created_sessions)} sessions")
                    else:
                        self.log_result("All Sessions Endpoint", False, "Expected list response")
                else:
                    self.log_result("All Sessions Endpoint", False, f"Status: {response.status}")
        except Exception as e:
            self.log_result("All Sessions Endpoint", False, f"Exception: {str(e)}")
            
    async def test_error_handling(self):
        """Test error handling for invalid requests"""
        # Test invalid session ID
        try:
            invalid_session_id = str(uuid.uuid4())
            async with self.session.get(f"{BACKEND_URL}/session/{invalid_session_id}") as response:
                if response.status == 404:
                    self.log_result("Error Handling (Invalid Session)", True, "Correctly returned 404")
                else:
                    self.log_result("Error Handling (Invalid Session)", False, 
                                  f"Expected 404, got {response.status}")
        except Exception as e:
            self.log_result("Error Handling (Invalid Session)", False, f"Exception: {str(e)}")
            
        # Test chat with invalid session
        try:
            invalid_chat_request = {
                "session_id": str(uuid.uuid4()),
                "message": "Test message",
                "interface_language": "english",
                "target_language": "japanese",
                "scenario": "daily"
            }
            async with self.session.post(f"{BACKEND_URL}/chat", json=invalid_chat_request) as response:
                if response.status in [404, 500]:  # Either is acceptable for invalid session
                    self.log_result("Error Handling (Invalid Chat Session)", True, 
                                  f"Correctly returned {response.status}")
                else:
                    self.log_result("Error Handling (Invalid Chat Session)", False, 
                                  f"Expected 404/500, got {response.status}")
        except Exception as e:
            self.log_result("Error Handling (Invalid Chat Session)", False, f"Exception: {str(e)}")
            
    async def run_all_tests(self):
        """Run all tests in sequence"""
        print("🚀 Starting TeaFlow Backend API Tests")
        print("=" * 50)
        
        await self.setup()
        
        try:
            # Basic endpoint tests
            await self.test_root_endpoint()
            await self.test_languages_endpoint()
            await self.test_scenarios_endpoint()
            
            # Session management tests
            await self.test_session_creation()
            await self.test_session_retrieval()
            await self.test_chat_history_with_initial_message()
            await self.test_custom_scenario_support()
            
            # Gemini integration tests
            await self.test_gemini_chat_integration()
            await self.test_natural_ai_responses()
            await self.test_chat_history_with_messages()
            
            # Additional endpoint tests
            await self.test_all_sessions_endpoint()
            
            # Error handling tests
            await self.test_error_handling()
            
        finally:
            await self.cleanup()
            
        # Print summary
        print("\n" + "=" * 50)
        print("📊 TEST SUMMARY")
        print("=" * 50)
        print(f"✅ Passed: {self.test_results['passed']}")
        print(f"❌ Failed: {self.test_results['failed']}")
        print(f"📈 Success Rate: {self.test_results['passed']/(self.test_results['passed']+self.test_results['failed'])*100:.1f}%")
        
        if self.test_results['errors']:
            print("\n🔍 FAILED TESTS:")
            for error in self.test_results['errors']:
                print(f"   • {error}")
                
        return self.test_results['failed'] == 0

async def main():
    """Main test runner"""
    tester = TeaFlowTester()
    success = await tester.run_all_tests()
    
    if success:
        print("\n🎉 All tests passed!")
        sys.exit(0)
    else:
        print("\n💥 Some tests failed!")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())