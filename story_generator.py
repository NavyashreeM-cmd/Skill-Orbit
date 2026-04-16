import google.generativeai as genai
import re

# Configure Gemini API
genai.configure(api_key="AIzaSyCxXyv4YfLCMMVsf1HVXXEZBCVb7s6otsc")

def generate_story(title):
    model = genai.GenerativeModel("gemini-2.0-flash")

    # Prompt with specific word limits and simple language
    prompt = (
        f"Explain the concept '{title}' for school students in simple language.\n\n"
        f"Please provide:\n"
        f"1. Definition (in less than 100 words)\n"
        f"2. A short story (less than 300 words) that uses easy examples like students, kids, or animals.\n"
        f"3. A moral (less than 20 words) that clearly tells the lesson from the story.\n\n"
        f"Format your response like this:\n"
        f"Definition: ...\n"
        f"Story: ...\n"
        f"Moral: ..."
    )

    # Generate content
    response = model.generate_content(prompt)
    text = response.text.strip()

    # Extract sections using regex
    definition_match = re.search(r"Definition:\s*(.*?)(?=\nStory:|\nMoral:|\Z)", text, re.DOTALL)
    story_match = re.search(r"Story:\s*(.*?)(?=\nMoral:|\Z)", text, re.DOTALL)
    moral_match = re.search(r"Moral:\s*(.*)", text, re.DOTALL)

    # Clean extracted text
    definition = definition_match.group(1).strip() if definition_match else "Definition not found."
    story = story_match.group(1).strip() if story_match else "Story not found."
    moral = moral_match.group(1).strip() if moral_match else "Moral not found."

    # Enforce word limits (as a backup, if Gemini gives too much)
    definition = limit_words(definition, 100)
    story = limit_words(story, 300)
    moral = limit_words(moral, 20)

    return story, definition, moral

def limit_words(text, max_words):
    """
    Limits a text to a maximum number of words.
    """
    words = text.split()
    if len(words) > max_words:
        return ' '.join(words[:max_words]) + '...'
    return text