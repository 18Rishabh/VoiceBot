def handle_greeting(text: str):
    text = text.lower()

    greetings = [
        "hi",
        "hello",
        "hey",
        "good morning",
        "good afternoon",
        "good evening"
    ]

    import random
    greeting_responses = [
        "Hello! Welcome to our banking assistant. How may I help you?",
        "Hi there! How can I assist you today?",
        "Hello! What banking service do you need today?"
    ]

  
    for g in greetings:
        if g in text:
            return random.choice(greeting_responses)

    return None