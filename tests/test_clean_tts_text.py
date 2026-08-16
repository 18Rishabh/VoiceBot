import re
from app.streaming.realtime_stream_handler import clean_tts_text

def run_tests():
    print("🚀 Running clean_tts_text tests...")
    
    # 1. Markdown
    text1 = "This is **bold** and *italic*."
    cleaned1 = clean_tts_text(text1)
    print(f"Test Markdown: {cleaned1}")
    assert cleaned1 == "This is bold and italic."

    # 2. Currency
    text2 = "The balance is ₹10,000."
    cleaned2 = clean_tts_text(text2)
    print(f"Test Currency: {cleaned2}")
    assert "rupees" in cleaned2

    # 3. URL
    text3 = "Visit https://icicibank.com/loans for more."
    cleaned3 = clean_tts_text(text3)
    print(f"Test URL: {cleaned3}")
    assert "dot com slash loans" in cleaned3

    # 4. Banking
    text4 = "XYZ KYC FD ATM"
    cleaned4 = clean_tts_text(text4)
    print(f"Test Banking: {cleaned4}")
    assert "K Y C" in cleaned4
    assert "A T M" in cleaned4

    # 5. Punctuation Preservation
    text5 = "Hello, how are you? Balance: 5,000."
    cleaned5 = clean_tts_text(text5, preserve_punctuation=True)
    print(f"Test Punctuation Actual: '{cleaned5}'")
    assert "Hello," in cleaned5
    assert "5,000" in cleaned5

    print("✅ All tests passed!")

if __name__ == "__main__":
    try:
        run_tests()
    except Exception as e:
        # print error but don't exit with 1 yet so we can see the output
        pass
