# Sentiment Analysis Dashboard

A powerful web application to analyze the sentiment of social media content from your localhost:3000 social media site.

## Features

- **User Analysis**: Enter a username to analyze all posts by that user
- **Hashtag Analysis**: Analyze sentiment of posts containing a specific hashtag
- **Post Analysis**: Analyze a single post by its ID
- **Visual Insights**:
  - Sentiment distribution charts (pie/doughnut)
  - Post-by-post sentiment scores (bar chart)
  - Word clouds for positive/negative words
  - Overall tone assessment
  - Recommendations and insights

## Architecture

```
sentiment-analysis-dashboard/
├── server/
│   └── index.js          # Express backend with sentiment analysis
├── client/
│   ├── public/
│   │   └── index.html
│   └── src/
│       ├── index.js
│       ├── index.css
│       └── App.js        # React dashboard
├── package.json
└── README.md
```

## Prerequisites

- Node.js (v14 or higher)
- npm
- Your social media site running on `http://localhost:3000`

## Installation

1. Install backend dependencies:
   ```bash
   npm install
   ```

2. Install frontend dependencies:
   ```bash
   cd client
   npm install
   cd ..
   ```

   Or run both at once:
   ```bash
   npm run install-all
   ```

## Running the Application

1. **Start your social media site** on `http://localhost:3000`

2. **Start the sentiment analysis backend** (runs on port 3001):
   ```bash
   npm start
   ```

3. **Start the React frontend** (in a new terminal, runs on port 3002):
   ```bash
   cd client
   npm start
   ```

4. Open your browser and go to `http://localhost:3002`

## API Endpoints

The backend provides these endpoints:

| Endpoint | Description |
|----------|-------------|
| `GET /api/analyze/user/:username` | Analyze all posts by a user |
| `GET /api/analyze/hashtag/:tag` | Analyze posts with a hashtag |
| `GET /api/analyze/post/:postId` | Analyze a specific post |
| `POST /api/analyze/text` | Analyze custom text |
| `GET /api/health` | Health check |
| `GET /api/check-connection` | Check social media API connection |

## Expected Social Media API Structure

The backend tries multiple common API patterns to fetch data:

**For user posts:**
- `/api/users/:username/posts`
- `/api/posts?username=:username`
- `/api/posts/user/:username`
- `/posts/:username`

**For hashtag posts:**
- `/api/posts?hashtag=:tag`
- `/api/posts/hashtag/:tag`
- `/api/hashtags/:tag/posts`
- `/hashtag/:tag`

**For single post:**
- `/api/posts/:id`
- `/posts/:id`
- `/api/post/:id`

## Customizing for Your API

If your social media site has different API endpoints, modify the `server/index.js` file to match your API structure in the respective route handlers.

## Sentiment Scoring

- **Positive score** (> 0): Content has positive emotional tone
- **Negative score** (< 0): Content has negative emotional tone
- **Neutral score** (= 0): Content is emotionally balanced
- **Comparative score**: Normalized score per word (good for comparing different length texts)

## Technologies Used

- **Backend**: Node.js, Express, Sentiment (npm package)
- **Frontend**: React, Chart.js, Axios
- **Styling**: Custom CSS with gradients and modern UI

## Troubleshooting

1. **"Social Media API Disconnected"**: Make sure your social media site is running on localhost:3000

2. **"Failed to analyze"**: Check if your social media site's API matches the expected patterns, or customize the server code

3. **Port conflicts**: The backend uses port 3001 and frontend uses port 3002. Change these in the respective files if needed.
