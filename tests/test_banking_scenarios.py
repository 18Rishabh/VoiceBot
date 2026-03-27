import asyncio
import re
from app.agent.orchestrator import run_agent_stream
from app.streaming.realtime_stream_handler import clean_tts_text

async def simulate_tts_pipeline(query):
    print(f"\n--- Testing Query: {query} ---")
    
    tts_buffer = ""
    segment_count = 0
    full_response = ""
    
    # Simulate the loop in process_llm_tts
    async for chunk in run_agent_stream(query):
        if isinstance(chunk, dict):
            if chunk.get("type") == "intent":
                print(f"Speculative Intent: {chunk.get('value')} | Filler: {chunk.get('filler')}")
            continue
            
        token = chunk
        full_response += token
        tts_buffer += token
        
        # Sliding window extraction (V2.1 logic)
        while True:
            match = re.search(r'([^.!?]{10,}[.!?])(\s+|$)', tts_buffer)
            if not match:
                break
            
            sentence = match.group(1)
            # Don't split if it looks like an enumeration (e.g. "1. ")
            if re.search(r'\b\d+\.\s*$', sentence):
                break
                
            tts_buffer = tts_buffer[match.end():]
            clean_segment = clean_tts_text(sentence, preserve_punctuation=True)
            if clean_segment.strip():
                segment_count += 1
                print(f"Segment [{segment_count}]: {clean_segment}")

        # Emergency Fallback
        if len(tts_buffer) > 400:
            split_idx = tts_buffer.rfind(", ")
            if split_idx == -1 or split_idx < 100:
                split_idx = tts_buffer.rfind(" ")
            
            if split_idx > 100:
                segment = tts_buffer[:split_idx+1]
                tts_buffer = tts_buffer[split_idx+1:]
                clean_segment = clean_tts_text(segment, preserve_punctuation=True)
                segment_count += 1
                print(f"Fallback Segment [{segment_count}]: {clean_segment}")

    # Final flush
    if tts_buffer.strip():
        clean_segment = clean_tts_text(tts_buffer, preserve_punctuation=True)
        if clean_segment.strip():
            segment_count += 1
            print(f"Final Segment [{segment_count}]: {clean_segment}")

    print(f"Total Segments: {segment_count}")
    print(f"Full Response Length: {len(full_response)} chars")
    return full_response

async def run_scenarios():
    queries = [
        "What is my current account balance?",
        "Show me my last three transactions.",
        "What are the interest rates for Fixed Deposits at ICICI Bank?",
        "Can you calculate the EMI for a 10 lakh loan for 5 years at 10.5% interest?",
        "Am I eligible for a personal loan?",
        "Where is the nearest ICICI Bank ATM in Downtown?",
        "How can I apply for a home loan?",
        "Tell me the benefits of an online personal loan."
    ]
    
    for q in queries:
        try:
            await simulate_tts_pipeline(q)
        except Exception as e:
            print(f"Error testing {q}: {e}")

if __name__ == "__main__":
    asyncio.run(run_scenarios())
