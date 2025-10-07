import pytesseract
from PIL import Image
import os

# Path to Tesseract executable (update if installed elsewhere)
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
os.environ["TESSDATA_PREFIX"] = r"C:\Program Files\Tesseract-OCR\tessdata"

# Path to your image file (update with your image path)
img_path = r"C:\Users\Teja\Pictures\Screenshots\Screenshot 2025-10-05 120107.png"
img = Image.open(img_path)

# Perform OCR
text = pytesseract.image_to_string(img)
print("OCR Output:\n", text)
