import google.generativeai as genai

# Replace with your actual key
genai.configure(api_key="AIzaSyXXX...")

try:
    model = genai.GenerativeModel('gemini-pro')
    response = model.generate_content("Give a motivational message to a student scoring 33 in Maths.")
    print(response.text)
except Exception as e:
    print(f"[Gemini AI Error] {e}")
