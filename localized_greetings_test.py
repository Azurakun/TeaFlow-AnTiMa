#!/usr/bin/env python3
"""
Test localized greetings functionality specifically
"""

import asyncio
import aiohttp
import json

BACKEND_URL = "https://clone-explore.preview.emergentagent.com/api"

async def test_localized_greetings():
    """Test that AI greets users in their target language"""
    
    test_cases = [
        {
            "interface_language": "english",
            "target_language": "japanese", 
            "scenario": "daily",
            "expected_greeting_contains": ["こんにちは", "日本語"]
        },
        {
            "interface_language": "english",
            "target_language": "thai",
            "scenario": "daily", 
            "expected_greeting_contains": ["สวัสดี", "ไทย"]
        },
        {
            "interface_language": "english",
            "target_language": "mandarin",
            "scenario": "daily",
            "expected_greeting_contains": ["你好", "中文"]
        },
        {
            "interface_language": "bahasa",
            "target_language": "english",
            "scenario": "daily",
            "expected_greeting_contains": ["Hello", "English"]
        }
    ]
    
    async with aiohttp.ClientSession() as session:
        print("🌍 Testing Localized Greetings")
        print("=" * 40)
        
        for i, case in enumerate(test_cases):
            try:
                # Create new session
                async with session.post(f"{BACKEND_URL}/session/new", json=case) as response:
                    if response.status == 200:
                        data = await response.json()
                        
                        if "initial_message" in data:
                            initial_msg = data["initial_message"]["ai_response"]
                            print(f"\n✅ Test {i+1}: {case['interface_language']} → {case['target_language']}")
                            print(f"Initial greeting: {initial_msg[:100]}...")
                            
                            # Check if greeting contains expected elements
                            contains_expected = any(expected in initial_msg for expected in case["expected_greeting_contains"])
                            
                            if contains_expected:
                                print(f"✅ Contains expected greeting elements")
                            else:
                                print(f"❌ Missing expected greeting elements: {case['expected_greeting_contains']}")
                        else:
                            print(f"❌ Test {i+1}: No initial message found")
                    else:
                        print(f"❌ Test {i+1}: HTTP {response.status}")
                        
            except Exception as e:
                print(f"❌ Test {i+1}: Exception - {str(e)}")

if __name__ == "__main__":
    asyncio.run(test_localized_greetings())