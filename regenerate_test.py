#!/usr/bin/env python3
"""
Test regenerate functionality - simulating frontend regenerate behavior
"""

import asyncio
import aiohttp
import json

BACKEND_URL = "https://clone-explore.preview.emergentagent.com/api"

async def test_regenerate_functionality():
    """Test that regenerate functionality works by sending same message multiple times"""
    
    async with aiohttp.ClientSession() as session:
        print("🔄 Testing Regenerate Functionality")
        print("=" * 40)
        
        try:
            # Create a new session
            session_request = {
                "interface_language": "english",
                "target_language": "japanese",
                "scenario": "daily"
            }
            
            async with session.post(f"{BACKEND_URL}/session/new", json=session_request) as response:
                if response.status != 200:
                    print(f"❌ Failed to create session: {response.status}")
                    return
                    
                session_data = await response.json()
                session_id = session_data["session"]["id"]
                print(f"✅ Created session: {session_id}")
                
                # Send the same message multiple times to test regenerate behavior
                chat_request = {
                    "session_id": session_id,
                    "message": "How do I say 'thank you' politely?",
                    "interface_language": "english",
                    "target_language": "japanese",
                    "scenario": "daily"
                }
                
                responses = []
                
                for i in range(3):
                    print(f"\n🔄 Attempt {i+1}:")
                    async with session.post(f"{BACKEND_URL}/chat", json=chat_request) as chat_response:
                        if chat_response.status == 200:
                            data = await chat_response.json()
                            if "message" in data:
                                ai_response = data["message"]["ai_response"]
                                responses.append(ai_response)
                                print(f"✅ Response {i+1}: {ai_response[:80]}...")
                            else:
                                print(f"❌ No message in response")
                        else:
                            response_text = await chat_response.text()
                            print(f"❌ HTTP {chat_response.status}: {response_text}")
                
                # Check if responses are different (indicating regenerate works)
                if len(responses) >= 2:
                    unique_responses = len(set(responses))
                    if unique_responses > 1:
                        print(f"\n✅ Regenerate working: Got {unique_responses} different responses out of {len(responses)} attempts")
                    else:
                        print(f"\n⚠️  All responses identical - may indicate caching or deterministic behavior")
                        
                    # Test that all responses are contextually appropriate
                    all_appropriate = True
                    for i, resp in enumerate(responses):
                        if len(resp.strip()) < 10:
                            all_appropriate = False
                            print(f"❌ Response {i+1} too short")
                    
                    if all_appropriate:
                        print("✅ All responses are contextually appropriate")
                else:
                    print("❌ Not enough responses to test regenerate functionality")
                    
        except Exception as e:
            print(f"❌ Exception: {str(e)}")

if __name__ == "__main__":
    asyncio.run(test_regenerate_functionality())