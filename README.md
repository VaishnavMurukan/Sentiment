# Sentiment Analysis Dashboard

A powerful web application to analyze the sentiment of social media content using **React** (frontend) and **Python/FastAPI** (backend).

## Features

- **User Analysis**: Enter a username to analyze all posts by that user
- **Hashtag/Interest Analysis**: Analyze sentiment of posts containing a specific topic or interest
- **Post Analysis**: Analyze a single post by its ID
- **Visual Insights**:
  - Sentiment distribution charts (pie/doughnut/bar)
  - Comment sentiment analysis using BERT via Groq AI
  - Overall sentiment card with tone assessment
  - BLIP image captioning for media context
  - AI-powered recommendations and insights
- **Post Management**: Three-dot menu to copy post ID or delete posts

## Architecture

```
sentiment-analysis-dashboard/
├── server/
│   ├── app.py              # Python FastAPI backend
│   └── requirements.txt    # Python dependencies
├── client/
│   ├── public/
│   │   └── index.html
│   └── src/
│       ├── index.js
│       ├── index.css
│       └── App.js          # React dashboard
├── blip_service/
│   ├── app.py              # BLIP image captioning service
│   └── requirements.txt
├── .env                    # Environment variables (create this)
├── .env.example            # Example environment file
└── README.md
```

## Prerequisites

- **Python 3.9+** (for backend and BLIP service)
- **Node.js v14+** (for React frontend)
- Your social media API running on `http://localhost:8000`
- Groq API key for AI analysis

## Installation

### 1. Backend Setup (Python)

```bash
# Navigate to server directory
cd server

# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Frontend Setup (React)

```bash
# Navigate to client directory
cd client

# Install dependencies
npm install
```

### 3. BLIP Service Setup (Optional - for image analysis)

```bash
# Navigate to blip_service directory
cd blip_service

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 4. Environment Variables

Create a `.env` file in the **server** directory:

```env
GROQ_API_KEY=your_groq_api_key_here
```

## Running the Application

### 1. Start the Python Backend (Port 4000)

```bash
cd server
python app.py
```

Or with uvicorn directly:
```bash
cd server
uvicorn app:app --host 0.0.0.0 --port 4000 --reload
```

### 2. Start the React Frontend (Port 3002)

```bash
cd client
set PORT=3002  # On Windows
npm start
```

### 3. Start BLIP Service (Optional, Port 5000)

```bash
cd blip_service
python app.py
```

### 4. Access the Dashboard

Open your browser and navigate to: `http://localhost:3002`

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/health` | GET | Health check |
| `/api/check-connection` | GET | Check connection to social media API |
| `/api/analyze/user/{username}` | GET | Analyze all posts by a user |
| `/api/analyze/hashtag/{tag}` | GET | Analyze posts with a hashtag/interest |
| `/api/analyze/post/{postId}` | GET | Analyze a specific post |
| `/api/analyze/text` | POST | Analyze custom text |

## Tech Stack

### Frontend
- React.js
- Chart.js (react-chartjs-2)
- Axios for API calls
- CSS3 with custom styling

### Backend
- Python 3.9+
- FastAPI framework
- Groq API (LLaMA 3.3 70B model)
- httpx for async HTTP requests
- Pydantic for data validation

### AI/ML
- Groq API for sentiment analysis
- BLIP (Bootstrapping Language-Image Pre-training) for image captioning

## How It Works

1. **Text Sentiment Analysis**: Comments are analyzed using Groq's LLaMA model for sentiment classification (positive/negative/neutral) with star ratings (1-5).

2. **Image Context**: Media and GIFs are captioned using BLIP and displayed for visual context (not used for sentiment scoring).

3. **AI Insights**: Groq provides detailed analysis with engagement quality scores and recommendations.

## License

MIT
