
# BriefReady – Project Brief Review

BriefReady is an AI-powered project brief analysis tool that transforms vague project requests into structured, actionable requirements.

It helps teams understand what has been confirmed, what has been excluded, what remains unclear, and what information is missing before development begins.

## Features

- AI-powered project request analysis
- Requirement classification:
  - Confirmed
  - Confirmed Excluded
  - Unclear
  - Missing
- Evidence traceability to original request text
- Click-to-highlight evidence
- Conflicting requirement detection
- Risk and dependency identification
- Prioritized client clarification questions
- Proposed Definition of Done generation
- Email, phone number and UPI ID masking before AI analysis

## Technology Stack

### Frontend
- HTML
- CSS
- JavaScript

### Backend
- Python
- Flask
- Flask-CORS
- Pydantic

### AI Integration
- Google Gemini API
- google-genai SDK

### Deployment
- Render
- GitHub

## Architecture

The frontend sends project requests to the Flask backend through API endpoints.

The backend processes the request, integrates with the Gemini API, validates structured results, and returns the analysis to the frontend.

## Project Structure

```text
BriefReady/
├── backend/
│   ├── app.py
│   ├── gemini_service.py
│   ├── schemas.py
│   ├── verifier.py
│   ├── clause_guard.py
│   ├── risk_engine.py
│   ├── question_engine.py
│   └── requirements.txt
├── frontend/
│   ├── index.html
│   ├── css/
│   │   └── style.css
│   └── js/
│       ├── api.js
│       └── app.js
└── README.md
```

## Local Setup

### 1. Clone the repository

```bash
git clone https://github.com/shambenadictruban-hub/BriefReady.git
cd BriefReady
```

### 2. Install backend dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 3. Configure environment variables

Create a `.env` file inside the backend folder:

```env
GEMINI_API_KEY=your_api_key_here
```

Never upload your actual API key to GitHub.

### 4. Run the backend

```bash
python app.py
```

### 5. Open the frontend

Open `frontend/index.html` using a local development server.

## Current Limitations

- AI analysis depends on external Gemini API availability.
- Generated Definition of Done criteria require user review and approval.
- The current application focuses on text-based project requests.

## Future Improvements – Round 3

1. Project History and Version Comparison
2. Multi-Document Requirement Analysis
3. Interactive Brief Approval and Export

## Team

**Project:** BriefReady – Project Brief Review

**Hackathon:** CodeAstra India

## License

Developed as part of CodeAstra India.
