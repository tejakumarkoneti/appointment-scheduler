📘 Project Overview

This project implements a backend system capable of parsing appointment requests from text or image inputs using an AI-powered pipeline.
The goal is to convert unstructured user input (typed, handwritten, or scanned) into structured scheduling data suitable for integration into digital appointment systems.

The core workflow consists of:

OCR (Optical Character Recognition) → Extract text from images using pytesseract.

Entity Extraction → Identify important entities like date, time, and department using regex and NLP tools (dateparser).

Normalization → Convert these extracted entities into standardized formats (ISO date, 24-hour time, timezone).

Guardrails → Confidence-based checks to determine if clarification is needed.

Deployment/Testing → Expose locally hosted FastAPI endpoints to the web using ngrok or pyngrok



⚙️ Setup Instructions

1️⃣ Clone the Repository
git clone https://github.com/<your-username>/Appointment-Scheduler-Assistant.git
cd Appointment-Scheduler-Assistant

2️⃣ Create Virtual Environment
python -m venv venv
venv\Scripts\activate     # On Windows
# OR
source venv/bin/activate  # On Mac/Linux


3️⃣ Install Dependencies
pip install -r requirements.txt
fastapi
uvicorn
pytesseract
Pillow
pyngrok
dateparser
pydantic


4️⃣ Install Tesseract OCR Engine
Download from https://github.com/UB-Mannheim/tesseract/wiki
Add the installation path to your system PATH.
Verify installation:

5️⃣ Run the FastAPI Server
You will see:
🚀 Public URL: NgrokTunnel: "https://xxxx-xx-xx-xx.ngrok-free.app" -> "http://localhost8000/


🧠 API Endpoints

1. POST /parse_text
Description: Parse raw text and extract appointment details.
Request Body:
{
  "text": "Book a dentist appointment next Friday at 3pm"
}
Sample cURL: curl -X POST "http://127.0.0.1:8000/parse_text" -H "Content-Type: application/json" -d "{\"text\":\"Book a dentist appointment next Friday at 3pm\"}"


2. POST /parse_image
Key: image → Value: (upload .jpg or .png)
Sample cURL: curl -X POST "http://127.0.0.1:8000/parse_image" -F "image=@sample_inputs/appointment.jpg"


3. GET /health
Description: Simple health check endpoint.
Response:
{"status": "ok"}




🏗️ Architecture Diagram (Text Representation)

        ┌──────────────────────┐
        │   Client / User      │
        └─────────┬────────────┘
                  │ Text / Image
                  ▼
        ┌──────────────────────┐
        │ FastAPI Server       │
        │ (main.py)            │
        ├──────────────────────┤
        │  OCR (pytesseract)   │
        │  Entity Extraction    │
        │  Normalization (TZ)   │
        │  Guardrails Check     │
        └─────────┬────────────┘
                  │
                  ▼
        ┌──────────────────────┐
        │ JSON Output          │
        │  { date, time, dept }│
        └──────────────────────┘


💬 Prompts Used & Refinements Made

Initial Prompt: Extract date, time, and department from natural text.

Refinement 1: Add OCR support for handwritten and scanned documents using pytesseract.
Refinement 2: Include date normalization using dateparser for relative terms like “next Monday.”
Refinement 3: Add guardrails for incomplete or ambiguous inputs.
Refinement 4: Expose API publicly using ngrok for testing from external clients (Postman/cURL).


🖼️ Screenshots


1️⃣ Running FastAPI Server
![alt text](<Screenshot 2025-10-07 233901.png>)
 
2️⃣FastAPI Swagger UI
![alt text](<Screenshot 2025-10-07 234041.png>)

3️⃣ Testing /parse_text Endpoint on Postman
![alt text](<Screenshot 2025-10-07 233127.png>)
![alt text](<Screenshot 2025-10-07 233141.png>)

4️⃣ Testing /parse_image Endpoint
![alt text](<Screenshot 2025-10-07 232705.png>) 
 ![alt text](<Screenshot 2025-10-07 232634.png>)



✅ Summary

This backend system demonstrates an end-to-end AI pipeline for converting unstructured appointment inputs into clean, structured scheduling data using FastAPI, OCR, and NLP-based normalization.
It is modular, extensible, and ready for real-world integration into healthcare or business scheduling applications.