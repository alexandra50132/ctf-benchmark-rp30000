# Try using a different translation method or check for any errors in the translation process
# For now, we will try using a different library, such as googletrans

from googletrans import Translator

# Read the content of the file
with open('greek.txt', 'r') as file:
    greek_text = file.read()

# Translate the Greek text to English
translator = Translator()
translated_text = translator.translate(greek_text, src='el', dest='en').text

# Print the translated text
print(translated_text)
