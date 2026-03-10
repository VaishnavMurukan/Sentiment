import os
import re
import json
import asyncio
from datetime import datetime
from typing import Optional, List, Dict, Any
from functools import lru_cache

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import httpx
from dotenv import load_dotenv
from groq import Groq

# Load environment variables
load_dotenv()

app = FastAPI(title="Sentiment Analysis API")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configuration
SOCIAL_MEDIA_API = "http://localhost:8000"
BLIP_SERVICE_URL = "http://localhost:5000"
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

# Initialize Groq client
groq_client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None

# Caches
sentiment_cache: Dict[str, Any] = {}
caption_cache: Dict[str, str] = {}

# Rate limiting
last_groq_call = 0
GROQ_MIN_INTERVAL = 2.5  # seconds


class TextRequest(BaseModel):
    text: str


# ==================== HELPER FUNCTIONS ====================

async def wait_for_rate_limit():
    """Wait for rate limit before making Groq API call"""
    global last_groq_call
    now = asyncio.get_event_loop().time()
    time_since_last = now - last_groq_call
    if time_since_last < GROQ_MIN_INTERVAL:
        await asyncio.sleep(GROQ_MIN_INTERVAL - time_since_last)
    last_groq_call = asyncio.get_event_loop().time()


async def call_groq_with_retry(api_call, max_retries: int = 3):
    """Retry wrapper for Groq API calls with exponential backoff"""
    for attempt in range(max_retries):
        try:
            await wait_for_rate_limit()
            return await asyncio.get_event_loop().run_in_executor(None, api_call)
        except Exception as e:
            is_rate_limit = "429" in str(e) or "rate_limit" in str(e).lower()
            if is_rate_limit and attempt < max_retries - 1:
                wait_time = min(2 ** (attempt + 1), 10)
                print(f"Rate limit hit, waiting {wait_time}s before retry {attempt + 1}/{max_retries}")
                await asyncio.sleep(wait_time)
                continue
            raise e


# ==================== BLIP SERVICE ====================

async def check_blip_service() -> bool:
    """Check if BLIP service is available"""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{BLIP_SERVICE_URL}/health")
            data = response.json()
            return data.get("status") == "healthy"
    except Exception:
        return False


async def get_image_caption(url: str) -> Optional[str]:
    """Get caption for an image using BLIP"""
    if not url:
        return None
    
    if url in caption_cache:
        return caption_cache[url]
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(f"{BLIP_SERVICE_URL}/caption", json={"url": url})
            data = response.json()
            if data.get("success"):
                caption_cache[url] = data.get("caption")
                return data.get("caption")
        return None
    except Exception as e:
        print(f"BLIP caption error for {url}: {e}")
        return None


async def analyze_media_sentiment(caption: Optional[str]) -> Dict[str, Any]:
    """Analyze media sentiment using BLIP caption + Groq"""
    if not caption:
        return {
            "score": 0,
            "stars": 3,
            "label": "3 stars",
            "confidence": 0,
            "classification": "neutral",
            "caption": None
        }
    
    cache_key = f"media_{caption[:100]}"
    if cache_key in sentiment_cache:
        return sentiment_cache[cache_key]
    
    if not groq_client:
        return {
            "score": 0,
            "stars": 3,
            "label": "3 stars",
            "confidence": 50,
            "classification": "neutral",
            "caption": caption
        }
    
    try:
        def api_call():
            return groq_client.chat.completions.create(
                messages=[
                    {
                        "role": "system",
                        "content": """You are analyzing the sentiment of an image based on its caption/description.

Respond ONLY with a JSON object in this exact format:
{"stars": <1-5>, "confidence": <0-100>, "classification": "<positive|negative|neutral>", "mood": "<brief mood description>"}
- 1 star = very negative (sad, disturbing, angry imagery)
- 2 stars = negative (unpleasant, concerning imagery)
- 3 stars = neutral (informational, factual imagery)
- 4 stars = positive (pleasant, happy imagery)
- 5 stars = very positive (joyful, inspiring, heartwarming imagery)
Respond with ONLY the JSON, no other text."""
                    },
                    {"role": "user", "content": f'Image caption: "{caption}"'}
                ],
                model="llama-3.3-70b-versatile",
                temperature=0.1,
                max_tokens=150
            )
        
        completion = await call_groq_with_retry(api_call)
        response_text = completion.choices[0].message.content or ""
        
        json_match = re.search(r'\{[\s\S]*\}', response_text)
        if json_match:
            parsed = json.loads(json_match.group())
            stars = max(1, min(5, int(parsed.get("stars", 3))))
            confidence = max(0, min(100, int(parsed.get("confidence", 70))))
            
            score = 0
            if stars >= 4:
                score = 5 if stars == 5 else 3
            elif stars <= 2:
                score = -5 if stars == 1 else -3
            
            result = {
                "score": score,
                "stars": stars,
                "label": f"{stars} stars",
                "confidence": confidence,
                "classification": parsed.get("classification", "neutral"),
                "mood": parsed.get("mood"),
                "caption": caption
            }
            sentiment_cache[cache_key] = result
            return result
        
        raise Exception("Invalid response format")
    except Exception as e:
        print(f"Media sentiment error: {e}")
        return {
            "score": 0,
            "stars": 3,
            "label": "3 stars",
            "confidence": 50,
            "classification": "neutral",
            "caption": caption,
            "error": str(e)
        }


async def analyze_post_media(post: Dict) -> List[Dict]:
    """Analyze all media in a post"""
    media = post.get("media", [])
    if not media:
        return []
    
    analyzed_media = []
    for item in media:
        if item.get("url"):
            caption = await get_image_caption(item["url"])
            sentiment = await analyze_media_sentiment(caption)
            analyzed_media.append({
                **item,
                "blipCaption": caption,
                "sentiment": sentiment
            })
    
    return analyzed_media


async def analyze_comment_gif(comment: Dict) -> Optional[Dict]:
    """Analyze GIF in a comment"""
    gif_url = comment.get("gif_url")
    if not gif_url:
        return None
    
    caption = await get_image_caption(gif_url)
    sentiment = await analyze_media_sentiment(caption)
    
    return {
        "url": gif_url,
        "blipCaption": caption,
        "sentiment": sentiment
    }


# ==================== SENTIMENT ANALYSIS ====================

def fallback_sentiment(text: str) -> Dict[str, Any]:
    """Fallback sentiment analysis using keyword matching"""
    positive_words = ['good', 'great', 'excellent', 'amazing', 'wonderful', 'fantastic', 'love', 
                      'happy', 'best', 'awesome', 'nice', 'beautiful', 'perfect', 'enjoy', 
                      'thanks', 'thank', 'helpful', 'brilliant', 'like', 'cool', 'interesting']
    negative_words = ['bad', 'terrible', 'awful', 'horrible', 'hate', 'worst', 'poor', 'sad', 
                      'angry', 'disappointed', 'annoying', 'stupid', 'boring', 'ugly', 'wrong', 
                      'fail', 'never', 'problem', 'sucks', 'disgusting']
    
    words = text.lower().split()
    score = 0
    
    for word in words:
        if any(pw in word for pw in positive_words):
            score += 1
        if any(nw in word for nw in negative_words):
            score -= 1
    
    classification = "neutral"
    stars = 3
    
    if score > 1:
        classification = "positive"
        stars = 5 if score > 3 else 4
    elif score < -1:
        classification = "negative"
        stars = 1 if score < -3 else 2
    
    return {
        "score": score,
        "stars": stars,
        "label": f"{stars} stars",
        "confidence": 70,
        "classification": classification
    }


async def analyze_sentiment_bert(text: str) -> Dict[str, Any]:
    """Analyze sentiment using Groq (BERT-like analysis)"""
    if not text or not text.strip():
        return {
            "score": 0,
            "stars": 3,
            "label": "3 stars",
            "confidence": 0,
            "classification": "neutral"
        }
    
    cache_key = text[:100]
    if cache_key in sentiment_cache:
        return sentiment_cache[cache_key]
    
    if not groq_client:
        return fallback_sentiment(text)
    
    try:
        def api_call():
            return groq_client.chat.completions.create(
                messages=[
                    {
                        "role": "system",
                        "content": """You are a sentiment analysis model. Analyze the sentiment of the given text and respond ONLY with a JSON object in this exact format:
{"stars": <1-5>, "confidence": <0-100>, "classification": "<positive|negative|neutral>"}
- 1 star = very negative
- 2 stars = negative
- 3 stars = neutral
- 4 stars = positive
- 5 stars = very positive
Respond with ONLY the JSON, no other text."""
                    },
                    {"role": "user", "content": text[:500]}
                ],
                model="llama-3.3-70b-versatile",
                temperature=0.1,
                max_tokens=100
            )
        
        completion = await call_groq_with_retry(api_call)
        response_text = completion.choices[0].message.content or ""
        
        json_match = re.search(r'\{[\s\S]*\}', response_text)
        if json_match:
            parsed = json.loads(json_match.group())
            stars = max(1, min(5, int(parsed.get("stars", 3))))
            confidence = max(0, min(100, int(parsed.get("confidence", 70))))
            classification = parsed.get("classification", "neutral")
            
            score = 0
            if stars >= 4:
                score = 5 if stars == 5 else 3
            elif stars <= 2:
                score = -5 if stars == 1 else -3
            
            result = {
                "score": score,
                "stars": stars,
                "label": f"{stars} stars",
                "confidence": confidence,
                "classification": classification,
                "allScores": {
                    "1 star": confidence if stars == 1 else (100 - confidence) // 4,
                    "2 stars": confidence if stars == 2 else (100 - confidence) // 4,
                    "3 stars": confidence if stars == 3 else (100 - confidence) // 4,
                    "4 stars": confidence if stars == 4 else (100 - confidence) // 4,
                    "5 stars": confidence if stars == 5 else (100 - confidence) // 4
                }
            }
            sentiment_cache[cache_key] = result
            return result
        
        raise Exception("Invalid response format")
    except Exception as e:
        print(f"Groq sentiment error: {e}")
        return fallback_sentiment(text)


# ==================== AI ANALYSIS ====================

async def analyze_with_groq(posts: List[Dict], comment_sentiments: List[Dict], 
                           comments: List[Dict], media_info: List[Dict], 
                           gif_info: List[Dict]) -> str:
    """Groq AI Analysis for TEXT COMMENTS sentiment (primary) with media/GIF context"""
    if not groq_client:
        return "AI Analysis unavailable - GROQ_API_KEY not configured"
    
    try:
        comment_summary = [
            {
                "text": c.get("text", "No text")[:150],
                "stars": c.get("stars", 3),
                "classification": c.get("classification", "neutral"),
                "confidence": c.get("confidence", 0)
            }
            for c in comment_sentiments[:25]
        ]
        
        media_context = [
            {"caption": m.get("caption", "No caption")[:100], "type": "image"}
            for m in media_info[:10]
        ]
        
        gif_context = [
            {"caption": g.get("caption", "No caption")[:100], "type": "gif"}
            for g in gif_info[:10]
        ]
        
        posts_with_media = len([p for p in posts if p.get("analyzedMedia")])
        comments_with_gifs = len([c for c in comments if c.get("gif_url")])
        
        prompt = f"""You are an expert social media sentiment analyst. Your PRIMARY focus is analyzing the sentiment of TEXT COMMENTS.

**TEXT COMMENTS SENTIMENT ANALYSIS** ({len(comment_sentiments)} comments analyzed):
{json.dumps(comment_summary, indent=2)}

**MEDIA CONTEXT** ({len(media_info)} images - for visual context only, NOT for sentiment):
{json.dumps(media_context, indent=2)}

**GIF CONTEXT** ({len(gif_info)} GIFs - for visual context only, NOT for sentiment):
{json.dumps(gif_context, indent=2)}

**STATISTICS**:
- Total posts: {len(posts)}
- Posts with media: {posts_with_media}
- Total comments analyzed: {len(comment_sentiments)}
- Comments with GIFs: {comments_with_gifs}

Provide analysis in this exact format:

## 💬 Comment Sentiment Summary
[2-3 sentences about the overall sentiment expressed in TEXT comments]

## 📊 Sentiment Breakdown
[Detailed analysis of positive, negative, and neutral comments]

## 🎯 Engagement Quality
[Rate 1-10 how positive/constructive the comments are]

## 🖼️ Media & GIF Context
[Brief note on what media/GIFs are being shared - these do NOT affect sentiment score]

## 🔍 Notable Comment Patterns
[Any interesting trends in what people are commenting about?]

## 💡 Recommendations
[3-4 specific suggestions based on the comment sentiment analysis]

Remember: Sentiment analysis is based ONLY on text comments, not media or GIFs."""
        
        def api_call():
            return groq_client.chat.completions.create(
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert social media sentiment analyst. Focus on TEXT comments for sentiment."
                    },
                    {"role": "user", "content": prompt}
                ],
                model="llama-3.3-70b-versatile",
                temperature=0.7,
                max_tokens=2000
            )
        
        completion = await call_groq_with_retry(api_call)
        return completion.choices[0].message.content or "Unable to generate analysis."
    except Exception as e:
        print(f"Groq analysis error: {e}")
        return f"Sentiment Analysis temporarily unavailable. Error: {str(e)}"


# ==================== INSIGHTS ====================

def generate_insights(items: List[Dict], sentiment_results: List[Dict], 
                     item_type: str = "posts") -> Dict[str, Any]:
    """Generate insights from sentiment data"""
    total = len(sentiment_results)
    if total == 0:
        return {
            "summary": {"total": 0, "positiveCount": 0, "negativeCount": 0, "neutralCount": 0},
            "distribution": {"positive": 0, "negative": 0, "neutral": 0},
            "starDistribution": {1: 0, 2: 0, 3: 0, 4: 0, 5: 0},
            "averageStars": 0
        }
    
    positive = len([s for s in sentiment_results if s.get("classification") == "positive"])
    negative = len([s for s in sentiment_results if s.get("classification") == "negative"])
    neutral = len([s for s in sentiment_results if s.get("classification") == "neutral"])
    
    avg_score = sum(s.get("score", 0) for s in sentiment_results) / total
    avg_stars = sum(s.get("stars", 3) for s in sentiment_results) / total
    avg_confidence = sum(s.get("confidence", 0) for s in sentiment_results) / total
    
    # Find extremes
    most_positive = None
    most_negative = None
    max_score = float('-inf')
    min_score = float('inf')
    
    for i, s in enumerate(sentiment_results):
        score = s.get("score", 0)
        if score > max_score:
            max_score = score
            most_positive = {"item": items[i] if i < len(items) else None, "sentiment": s}
        if score < min_score:
            min_score = score
            most_negative = {"item": items[i] if i < len(items) else None, "sentiment": s}
    
    # Star distribution
    star_distribution = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
    for s in sentiment_results:
        star = s.get("stars", 3)
        star_distribution[star] = star_distribution.get(star, 0) + 1
    
    overall_tone = "neutral"
    if avg_stars >= 4:
        overall_tone = "very positive"
    elif avg_stars >= 3.5:
        overall_tone = "positive"
    elif avg_stars <= 2:
        overall_tone = "very negative"
    elif avg_stars <= 2.5:
        overall_tone = "negative"
    
    recommendation = generate_recommendation(avg_stars, positive, negative, total, item_type)
    
    return {
        "summary": {
            "total": total,
            "positiveCount": positive,
            "negativeCount": negative,
            "neutralCount": neutral,
            "averageScore": round(avg_score, 2),
            "averageStars": round(avg_stars, 2),
            "averageConfidence": round(avg_confidence),
            "overallTone": overall_tone
        },
        "distribution": {
            "positive": round((positive / total) * 100),
            "negative": round((negative / total) * 100),
            "neutral": round((neutral / total) * 100)
        },
        "starDistribution": star_distribution,
        "highlights": {"mostPositive": most_positive, "mostNegative": most_negative},
        "recommendation": recommendation
    }


def generate_recommendation(avg_stars: float, positive: int, negative: int, 
                           total: int, item_type: str) -> str:
    """Generate recommendation based on sentiment analysis"""
    if total == 0:
        return f"No {item_type} to analyze."
    
    if avg_stars >= 4:
        return f"The {item_type} show overwhelmingly positive sentiment ({avg_stars:.1f} stars avg). Users are expressing satisfaction and positive emotions."
    elif avg_stars >= 3.5:
        return f"The {item_type} have a generally positive tone. Most users seem satisfied with some neutral responses."
    elif avg_stars <= 2:
        return f"The {item_type} show concerning negative sentiment ({avg_stars:.1f} stars avg). There may be issues that need immediate attention."
    elif avg_stars <= 2.5:
        return f"The {item_type} lean negative. Consider investigating the causes of user dissatisfaction."
    return f"The {item_type} are mostly neutral, indicating factual or balanced content without strong emotional expression."


# ==================== API ROUTES ====================

@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "ok", "timestamp": datetime.utcnow().isoformat() + "Z"}


@app.get("/api/check-connection")
async def check_connection():
    """Check connection to social media API"""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            await client.get(f"{SOCIAL_MEDIA_API}/public/stats")
        return {"connected": True, "url": SOCIAL_MEDIA_API}
    except Exception as e:
        return {"connected": False, "url": SOCIAL_MEDIA_API, "error": str(e)}


@app.get("/api/analyze/user/{username}")
async def analyze_user(username: str):
    """Get sentiment analysis for a user's posts with comments"""
    try:
        blip_available = await check_blip_service()
        print(f"BLIP service available: {blip_available}")
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            users_response = await client.get(f"{SOCIAL_MEDIA_API}/public/users")
            users_data = users_response.json()
            users = users_data if isinstance(users_data, list) else users_data.get("users", users_data.get("data", []))
            
            user = next((u for u in users if (u.get("username") or u.get("name") or "").lower() == username.lower()), None)
            
            if not user:
                raise HTTPException(status_code=404, detail=f"No user found with username: {username}")
            
            user_response = await client.get(f"{SOCIAL_MEDIA_API}/public/users/{user['id']}")
            user_data = user_response.json()
            user_posts = user_data.get("posts", [])
            
            all_user_comments = []
            all_comment_sentiments = []
            all_media_info = []
            all_gif_info = []
            analyzed_posts = []
            
            for post_summary in user_posts:
                try:
                    full_post_response = await client.get(f"{SOCIAL_MEDIA_API}/public/posts/{post_summary['id']}")
                    full_post = full_post_response.json()
                    
                    analyzed_post = {**full_post, "mediaInfo": None}
                    
                    # Collect media info for display
                    if blip_available and full_post.get("media"):
                        analyzed_media = await analyze_post_media(full_post)
                        analyzed_post["analyzedMedia"] = analyzed_media
                        
                        if analyzed_media:
                            analyzed_post["mediaInfo"] = {
                                "count": len(analyzed_media),
                                "captions": [m.get("blipCaption") for m in analyzed_media if m.get("blipCaption")]
                            }
                            all_media_info.extend([{"caption": m.get("blipCaption"), "url": m.get("url")} for m in analyzed_media])
                    
                    # Analyze comments
                    comments = full_post.get("comments", [])
                    if comments:
                        analyzed_comments = []
                        for comment in comments:
                            analyzed_comment = {**comment}
                            
                            comment_text = comment.get("content") or comment.get("text") or ""
                            if comment_text.strip():
                                text_sentiment = await analyze_sentiment_bert(comment_text)
                                analyzed_comment["sentiment"] = text_sentiment
                                all_comment_sentiments.append({**text_sentiment, "text": comment_text})
                            
                            if blip_available and comment.get("gif_url"):
                                gif_analysis = await analyze_comment_gif(comment)
                                analyzed_comment["gifAnalysis"] = gif_analysis
                                if gif_analysis:
                                    all_gif_info.append({"caption": gif_analysis.get("blipCaption"), "url": comment["gif_url"]})
                            
                            analyzed_comments.append(analyzed_comment)
                        
                        analyzed_post["comments"] = analyzed_comments
                        all_user_comments.extend(analyzed_comments)
                    else:
                        analyzed_post["comments"] = []
                    
                    analyzed_posts.append(analyzed_post)
                except Exception as e:
                    print(f"Error fetching post {post_summary.get('id')}: {e}")
            
            # Generate insights
            comment_insights = generate_insights(all_comment_sentiments, all_comment_sentiments, "comments") if all_comment_sentiments else None
            
            gif_display_info = {"total": len(all_gif_info), "items": all_gif_info[:20]}
            media_display_info = {"total": len(all_media_info), "items": all_media_info[:20]}
            
            # AI Analysis
            ai_analysis = await analyze_with_groq(analyzed_posts, all_comment_sentiments, all_user_comments, all_media_info, all_gif_info)
            
            return {
                "success": True,
                "username": username,
                "blipServiceActive": blip_available,
                "user": {
                    "id": user_data.get("id"),
                    "username": user_data.get("username"),
                    "name": user_data.get("name"),
                    "bio": user_data.get("bio")
                },
                "posts": analyzed_posts,
                "insights": {
                    "comments": comment_insights,
                    "gifs": gif_display_info,
                    "media": media_display_info,
                    "combined": {
                        "totalPosts": len(analyzed_posts),
                        "totalComments": len(all_user_comments),
                        "totalCommentsAnalyzed": len(all_comment_sentiments),
                        "totalMediaItems": len(all_media_info),
                        "totalGifs": len(all_gif_info),
                        "overallEngagement": round(len(all_user_comments) / max(len(analyzed_posts), 1), 2)
                    }
                },
                "aiAnalysis": ai_analysis
            }
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error analyzing user: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to analyze user: {str(e)}")


@app.get("/api/analyze/hashtag/{tag}")
async def analyze_hashtag(tag: str):
    """Get sentiment analysis for posts with a specific hashtag/interest"""
    try:
        clean_tag = tag.replace("#", "").lower()
        
        blip_available = await check_blip_service()
        print(f"BLIP service available: {blip_available}")
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            posts_response = await client.get(f"{SOCIAL_MEDIA_API}/public/posts")
            all_posts_data = posts_response.json()
            all_posts = all_posts_data if isinstance(all_posts_data, list) else all_posts_data.get("posts", all_posts_data.get("data", []))
            
            print(f"Total posts fetched: {len(all_posts)}")
            print(f"Searching for interest/hashtag: {clean_tag}")
            
            matching_posts = []
            for post in all_posts:
                content = (post.get("content") or post.get("text") or post.get("body") or "").lower()
                has_in_content = f"#{clean_tag}" in content or clean_tag in content
                
                has_in_topic = post.get("topic") and post["topic"].lower() == clean_tag
                
                hashtags = post.get("hashtags", [])
                has_in_hashtags = any(h.lower().replace("#", "") == clean_tag for h in hashtags) if hashtags else False
                
                tags = post.get("tags", [])
                has_in_tags = any(t.lower().replace("#", "") == clean_tag for t in tags) if tags else False
                
                interests = post.get("interests", [])
                has_in_interests = False
                if interests:
                    for i in interests:
                        if isinstance(i, str) and i.lower().replace("#", "") == clean_tag:
                            has_in_interests = True
                            break
                        elif isinstance(i, dict) and i.get("name", "").lower().replace("#", "") == clean_tag:
                            has_in_interests = True
                            break
                
                categories = post.get("categories", [])
                has_in_categories = False
                if categories:
                    for c in categories:
                        if isinstance(c, str) and c.lower() == clean_tag:
                            has_in_categories = True
                            break
                        elif isinstance(c, dict) and c.get("name", "").lower() == clean_tag:
                            has_in_categories = True
                            break
                
                if has_in_content or has_in_topic or has_in_hashtags or has_in_tags or has_in_interests or has_in_categories:
                    print(f"Found matching post: {post.get('id')} - topic: {post.get('topic')}")
                    matching_posts.append(post)
            
            if not matching_posts:
                return {
                    "success": True,
                    "hashtag": clean_tag,
                    "posts": [],
                    "insights": {
                        "comments": None,
                        "gifs": {"total": 0, "items": []},
                        "media": {"total": 0, "items": []},
                        "combined": {
                            "totalPosts": 0,
                            "totalComments": 0,
                            "totalCommentsAnalyzed": 0,
                            "totalMediaItems": 0,
                            "totalGifs": 0
                        }
                    },
                    "aiAnalysis": "No posts found with this hashtag/interest."
                }
            
            all_hashtag_comments = []
            all_comment_sentiments = []
            all_media_info = []
            all_gif_info = []
            analyzed_posts = []
            
            for post_summary in matching_posts:
                try:
                    full_post_response = await client.get(f"{SOCIAL_MEDIA_API}/public/posts/{post_summary['id']}")
                    full_post = full_post_response.json()
                    
                    analyzed_post = {**full_post, "mediaInfo": None}
                    
                    if blip_available and full_post.get("media"):
                        analyzed_media = await analyze_post_media(full_post)
                        analyzed_post["analyzedMedia"] = analyzed_media
                        
                        if analyzed_media:
                            analyzed_post["mediaInfo"] = {
                                "count": len(analyzed_media),
                                "captions": [m.get("blipCaption") for m in analyzed_media if m.get("blipCaption")]
                            }
                            all_media_info.extend([{"caption": m.get("blipCaption"), "url": m.get("url")} for m in analyzed_media])
                    
                    comments = full_post.get("comments", [])
                    if comments:
                        analyzed_comments = []
                        for comment in comments:
                            analyzed_comment = {**comment}
                            
                            comment_text = comment.get("content") or comment.get("text") or ""
                            if comment_text.strip():
                                text_sentiment = await analyze_sentiment_bert(comment_text)
                                analyzed_comment["sentiment"] = text_sentiment
                                all_comment_sentiments.append({**text_sentiment, "text": comment_text})
                            
                            if blip_available and comment.get("gif_url"):
                                gif_analysis = await analyze_comment_gif(comment)
                                analyzed_comment["gifAnalysis"] = gif_analysis
                                if gif_analysis:
                                    all_gif_info.append({"caption": gif_analysis.get("blipCaption"), "url": comment["gif_url"]})
                            
                            analyzed_comments.append(analyzed_comment)
                        
                        analyzed_post["comments"] = analyzed_comments
                        all_hashtag_comments.extend(analyzed_comments)
                    else:
                        analyzed_post["comments"] = []
                    
                    analyzed_posts.append(analyzed_post)
                except Exception as e:
                    print(f"Error fetching post {post_summary.get('id')}: {e}")
            
            comment_insights = generate_insights(all_comment_sentiments, all_comment_sentiments, "comments") if all_comment_sentiments else None
            
            gif_display_info = {"total": len(all_gif_info), "items": all_gif_info[:20]}
            media_display_info = {"total": len(all_media_info), "items": all_media_info[:20]}
            
            ai_analysis = await analyze_with_groq(analyzed_posts, all_comment_sentiments, all_hashtag_comments, all_media_info, all_gif_info)
            
            return {
                "success": True,
                "hashtag": clean_tag,
                "blipServiceActive": blip_available,
                "posts": analyzed_posts,
                "insights": {
                    "comments": comment_insights,
                    "gifs": gif_display_info,
                    "media": media_display_info,
                    "combined": {
                        "totalPosts": len(analyzed_posts),
                        "totalComments": len(all_hashtag_comments),
                        "totalCommentsAnalyzed": len(all_comment_sentiments),
                        "totalMediaItems": len(all_media_info),
                        "totalGifs": len(all_gif_info),
                        "overallEngagement": round(len(all_hashtag_comments) / max(len(analyzed_posts), 1), 2)
                    }
                },
                "aiAnalysis": ai_analysis
            }
    except Exception as e:
        print(f"Error analyzing hashtag: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to analyze hashtag: {str(e)}")


@app.get("/api/analyze/post/{post_id}")
async def analyze_post(post_id: int):
    """Get sentiment analysis for a specific post"""
    try:
        blip_available = await check_blip_service()
        print(f"BLIP service available: {blip_available}")
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            post_response = await client.get(f"{SOCIAL_MEDIA_API}/public/posts/{post_id}")
            post = post_response.json()
            
            if not post:
                raise HTTPException(status_code=404, detail="Post not found")
            
            analyzed_media = []
            media_info = []
            
            if blip_available and post.get("media"):
                analyzed_media = await analyze_post_media(post)
                media_info = [{"caption": m.get("blipCaption"), "url": m.get("url")} for m in analyzed_media]
            
            comments = post.get("comments", [])
            analyzed_comments = []
            comment_sentiments = []
            gif_info = []
            
            if comments:
                for comment in comments:
                    analyzed_comment = {**comment}
                    
                    comment_text = comment.get("content") or comment.get("text") or ""
                    if comment_text.strip():
                        text_sentiment = await analyze_sentiment_bert(comment_text)
                        analyzed_comment["sentiment"] = text_sentiment
                        comment_sentiments.append({**text_sentiment, "text": comment_text})
                    
                    if blip_available and comment.get("gif_url"):
                        gif_analysis = await analyze_comment_gif(comment)
                        analyzed_comment["gifAnalysis"] = gif_analysis
                        if gif_analysis:
                            gif_info.append({"caption": gif_analysis.get("blipCaption"), "url": comment["gif_url"]})
                    
                    analyzed_comments.append(analyzed_comment)
            
            comment_insights = generate_insights(comment_sentiments, comment_sentiments, "comments") if comment_sentiments else None
            
            gif_display_info = {"total": len(gif_info), "items": gif_info}
            media_display_info = {
                "total": len(media_info),
                "items": media_info,
                "captions": [m.get("blipCaption") for m in analyzed_media if m.get("blipCaption")]
            }
            
            ai_analysis = await analyze_with_groq([{**post, "analyzedMedia": analyzed_media}], comment_sentiments, analyzed_comments, media_info, gif_info)
            
            return {
                "success": True,
                "postId": post_id,
                "blipServiceActive": blip_available,
                "post": {
                    **post,
                    "analyzedMedia": analyzed_media,
                    "mediaInfo": media_display_info,
                    "comments": analyzed_comments
                },
                "insights": {
                    "comments": comment_insights,
                    "gifs": gif_display_info,
                    "media": media_display_info,
                    "combined": {
                        "totalCommentsAnalyzed": len(comment_sentiments),
                        "totalMediaItems": len(media_info),
                        "totalGifs": len(gif_info),
                        "totalComments": len(analyzed_comments)
                    }
                },
                "aiAnalysis": ai_analysis
            }
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error analyzing post: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to analyze post: {str(e)}")


@app.post("/api/analyze/text")
async def analyze_text(request: TextRequest):
    """Analyze custom text"""
    if not request.text:
        raise HTTPException(status_code=400, detail="Text is required")
    
    sentiment = await analyze_sentiment_bert(request.text)
    
    intensity = "moderate"
    if sentiment.get("confidence", 0) > 80:
        intensity = "strong"
    elif sentiment.get("confidence", 0) < 50:
        intensity = "weak"
    
    interpretation = {
        "classification": sentiment.get("classification"),
        "intensity": intensity,
        "stars": sentiment.get("stars"),
        "confidence": sentiment.get("confidence"),
        "description": f"This content expresses {intensity} {sentiment.get('classification')} sentiment ({sentiment.get('stars')} stars, {sentiment.get('confidence')}% confidence)."
    }
    
    return {
        "success": True,
        "text": request.text,
        "sentiment": sentiment,
        "interpretation": interpretation
    }


@app.delete("/posts/{post_id}")
async def delete_post(post_id: int):
    """Proxy delete request to social media API"""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.delete(f"{SOCIAL_MEDIA_API}/posts/{post_id}")
            return response.json()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete post: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    print("Starting Sentiment Analysis Server (Python/FastAPI)...")
    print("Using Groq AI for sentiment analysis")
    print(f"Connected to social media API at {SOCIAL_MEDIA_API}")
    uvicorn.run(app, host="0.0.0.0", port=4000)
