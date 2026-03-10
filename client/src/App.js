import React, { useState, useEffect } from 'react';
import axios from 'axios';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  BarElement,
  Title,
  Tooltip,
  Legend,
  ArcElement,
  PointElement,
  LineElement,
} from 'chart.js';
import { Pie, Bar, Doughnut } from 'react-chartjs-2';

ChartJS.register(
  CategoryScale,
  LinearScale,
  BarElement,
  Title,
  Tooltip,
  Legend,
  ArcElement,
  PointElement,
  LineElement
);

const API_BASE = 'http://localhost:4000/api';

function App() {
  const [searchType, setSearchType] = useState('user');
  const [searchQuery, setSearchQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [results, setResults] = useState(null);
  const [connected, setConnected] = useState(null);

  useEffect(() => {
    checkConnection();
  }, []);

  const checkConnection = async () => {
    try {
      const response = await axios.get(`${API_BASE}/check-connection`);
      setConnected(response.data.connected);
    } catch (err) {
      setConnected(false);
    }
  };

  const handleSearch = async () => {
    if (!searchQuery.trim()) return;

    setLoading(true);
    setError(null);
    setResults(null);

    try {
      let endpoint = '';
      switch (searchType) {
        case 'user':
          endpoint = `/analyze/user/${encodeURIComponent(searchQuery)}`;
          break;
        case 'hashtag':
          endpoint = `/analyze/hashtag/${encodeURIComponent(searchQuery.replace('#', ''))}`;
          break;
        case 'post':
          endpoint = `/analyze/post/${encodeURIComponent(searchQuery)}`;
          break;
        default:
          endpoint = `/analyze/user/${encodeURIComponent(searchQuery)}`;
      }

      const response = await axios.get(`${API_BASE}${endpoint}`);
      setResults(response.data);
    } catch (err) {
      setError(err.response?.data?.message || err.message || 'Failed to analyze');
    } finally {
      setLoading(false);
    }
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter') handleSearch();
  };

  const getPlaceholder = () => {
    switch (searchType) {
      case 'user': return 'Enter username...';
      case 'hashtag': return 'Enter interest/hashtag (e.g., technology, fitness)...';
      case 'post': return 'Enter post ID...';
      default: return 'Search...';
    }
  };

  return (
    <div className="app">
      <header className="header">
        <h1>📊 AI Sentiment Analysis Dashboard</h1>
        <p>Powered by BERT & Groq AI - Analyze social media sentiment</p>
        <div className={`connection-status ${connected ? 'connected' : 'disconnected'}`}>
          <span className="status-dot"></span>
          {connected ? 'Connected to Social Media API' : 'Social Media API Disconnected'}
        </div>
      </header>

      <div className="search-section">
        <div className="search-tabs">
          <button className={`tab-btn ${searchType === 'user' ? 'active' : ''}`} onClick={() => setSearchType('user')}>
            👤 By Username
          </button>
          <button className={`tab-btn ${searchType === 'hashtag' ? 'active' : ''}`} onClick={() => setSearchType('hashtag')}>
            # By Interest/Hashtag
          </button>
          <button className={`tab-btn ${searchType === 'post' ? 'active' : ''}`} onClick={() => setSearchType('post')}>
            📝 By Post ID
          </button>
        </div>

        <div className="search-box">
          <input
            type="text"
            placeholder={getPlaceholder()}
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            onKeyPress={handleKeyPress}
          />
          <button className="search-btn" onClick={handleSearch} disabled={loading || !searchQuery.trim()}>
            {loading ? 'Analyzing...' : 'Analyze'}
          </button>
        </div>
      </div>

      <div className="results-container">
        {loading && (
          <div className="loading">
            <div className="loading-spinner"></div>
            <p>Analyzing sentiment with BERT model...</p>
            <p className="loading-sub">This may take a moment for AI analysis</p>
          </div>
        )}

        {error && <div className="error-message"><p>⚠️ {error}</p></div>}

        {results && (
          searchType === 'post' ? (
            <SinglePostResults data={results} />
          ) : (
            <MultiPostResults data={results} searchType={searchType} />
          )
        )}
      </div>
    </div>
  );
}

// Star Rating Component
function StarRating({ stars, size = 'medium' }) {
  const fullStars = Math.floor(stars);
  const sizeClass = size === 'large' ? 'star-large' : '';
  
  return (
    <div className={`star-rating ${sizeClass}`}>
      {[1, 2, 3, 4, 5].map(i => (
        <span key={i} className={i <= fullStars ? 'star filled' : 'star'}>★</span>
      ))}
      <span className="star-text">({stars?.toFixed(1) || 'N/A'})</span>
    </div>
  );
}

// Post Menu Component (Three dots menu)
function PostMenu({ postId, onDelete }) {
  const [isOpen, setIsOpen] = useState(false);
  const [copied, setCopied] = useState(false);

  const handleCopyId = () => {
    navigator.clipboard.writeText(postId?.toString() || '');
    setCopied(true);
    setTimeout(() => {
      setCopied(false);
      setIsOpen(false);
    }, 1500);
  };

  const handleDelete = async () => {
    if (window.confirm('Are you sure you want to delete this post?')) {
      try {
        await axios.delete(`http://localhost:8000/posts/${postId}`);
        if (onDelete) onDelete(postId);
        alert('Post deleted successfully');
      } catch (err) {
        alert('Failed to delete post: ' + (err.response?.data?.detail || err.message));
      }
    }
    setIsOpen(false);
  };

  return (
    <div className="post-menu">
      <button className="menu-trigger" onClick={() => setIsOpen(!isOpen)}>
        ⋮
      </button>
      {isOpen && (
        <>
          <div className="menu-backdrop" onClick={() => setIsOpen(false)}></div>
          <div className="menu-dropdown">
            <button onClick={handleCopyId}>
              {copied ? '✓ Copied!' : '📋 Copy Post ID'}
            </button>
            <button onClick={handleDelete} className="delete-btn">
              🗑️ Delete Post
            </button>
          </div>
        </>
      )}
    </div>
  );
}

// AI Analysis Component
function AIAnalysis({ analysis }) {
  if (!analysis) return null;

  return (
    <div className="card ai-analysis-card">
      <h3><span className="card-icon">🤖</span> Groq AI Deep Analysis</h3>
      <div className="ai-content">
        {analysis.split('\n').map((line, i) => {
          if (line.startsWith('## ')) {
            return <h4 key={i} className="ai-section-title">{line.replace('## ', '')}</h4>;
          } else if (line.startsWith('**') && line.endsWith('**')) {
            return <strong key={i}>{line.replace(/\*\*/g, '')}</strong>;
          } else if (line.trim()) {
            return <p key={i}>{line}</p>;
          }
          return null;
        })}
      </div>
    </div>
  );
}

// Comments List Component
function CommentsList({ comments, title = 'Comments' }) {
  if (!comments || comments.length === 0) return null;

  return (
    <div className="comments-section">
      <h4>{title} ({comments.length})</h4>
      <div className="comments-list">
        {comments.map((comment, index) => (
          <div key={comment.id || index} className="comment-item">
            <div className="comment-header">
              <span className="comment-author">
                {comment.author_username || comment.author?.username || comment.author?.full_name || comment.username || comment.user?.name || `User ${index + 1}`}
              </span>
              <div className="comment-sentiment">
                <StarRating stars={comment.sentiment?.stars || 3} size="small" />
                <span className={`sentiment-badge small ${comment.sentiment?.classification || 'neutral'}`}>
                  {comment.sentiment?.classification || 'neutral'}
                </span>
              </div>
            </div>
            <div className="comment-content">
              {comment.content || comment.text || comment.body || 'No content'}
            </div>
            {/* Display GIF if present */}
            {comment.gif_url && (
              <div className="comment-gif">
                <img 
                  src={comment.gif_url} 
                  alt="Comment GIF" 
                  className="gif-image"
                  onError={(e) => { e.target.style.display = 'none'; }}
                />
              </div>
            )}
            <div className="comment-confidence">
              Confidence: {comment.sentiment?.confidence || 0}%
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

// Multi Post Results (User/Hashtag) - Comment Text Sentiment Analysis
function MultiPostResults({ data, searchType }) {
  const { insights, posts, aiAnalysis, blipServiceActive } = data;

  if (!posts || posts.length === 0) {
    return (
      <div className="card">
        <h3>No posts found</h3>
        <p>No posts were found for this {searchType === 'user' ? 'username' : 'interest/hashtag'}.</p>
      </div>
    );
  }

  const commentInsights = insights?.comments || {};
  const gifInfo = insights?.gifs || {};
  const mediaInfo = insights?.media || {};
  const combined = insights?.combined || {};

  // Pie chart for COMMENT sentiment distribution (main sentiment)
  const commentPieData = {
    labels: ['Positive', 'Negative', 'Neutral'],
    datasets: [{
      data: [
        commentInsights.distribution?.positive || 0,
        commentInsights.distribution?.negative || 0,
        commentInsights.distribution?.neutral || 0,
      ],
      backgroundColor: ['#48bb78', '#f56565', '#a0aec0'],
      borderWidth: 0,
    }],
  };

  // Bar chart for comment star distribution
  const commentStarData = {
    labels: ['1 Star', '2 Stars', '3 Stars', '4 Stars', '5 Stars'],
    datasets: [{
      label: 'Comments',
      data: [
        commentInsights.starDistribution?.[1] || 0,
        commentInsights.starDistribution?.[2] || 0,
        commentInsights.starDistribution?.[3] || 0,
        commentInsights.starDistribution?.[4] || 0,
        commentInsights.starDistribution?.[5] || 0,
      ],
      backgroundColor: ['#f56565', '#ed8936', '#ecc94b', '#68d391', '#48bb78'],
      borderRadius: 5,
    }],
  };

  const chartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: { legend: { position: 'bottom' } },
  };

  const barOptions = {
    ...chartOptions,
    scales: { y: { beginAtZero: true } },
  };

  return (
    <div className="dashboard">
      {/* BLIP Service Status */}
      <div className={`blip-status ${blipServiceActive ? 'active' : 'inactive'}`}>
        <span className="blip-dot"></span>
        {blipServiceActive 
          ? '🖼️ BLIP Image Analysis Active' 
          : '⚠️ BLIP Service Offline - Start blip_service for image analysis'}
      </div>

      {/* Overall Sentiment Card */}
      <div className="overall-sentiment-card">
        <div className="overall-sentiment-content">
          <div className="overall-label">🎯 Overall Sentiment</div>
          <div className={`overall-sentiment ${(commentInsights.summary?.overallTone || 'neutral').toLowerCase().replace(' ', '-')}`}>
            {commentInsights.summary?.overallTone || 'Neutral'}
          </div>
          <div className="overall-stats">
            <span>⭐ {(commentInsights.summary?.averageStars || 0).toFixed(1)} avg</span>
            <span>•</span>
            <span>💬 {combined.totalCommentsAnalyzed || 0} comments</span>
            <span>•</span>
            <span>📝 {posts.length} posts</span>
          </div>
        </div>
      </div>

      {/* Overview Section */}
      <div className="summary-section">
        {/* MAIN: Comments Sentiment Overview (Text-based analysis) */}
        <div className="card main-sentiment-card">
          <h3><span className="card-icon">💬</span> Comments Sentiment Overview</h3>
          <p className="card-subtitle">Based on text analysis of {combined.totalCommentsAnalyzed || 0} comments</p>
          <div className="stat-grid">
            <div className="stat-item">
              <div className="stat-value">{combined.totalCommentsAnalyzed || 0}</div>
              <div className="stat-label">Comments Analyzed</div>
            </div>
            <div className="stat-item">
              <StarRating stars={commentInsights.summary?.averageStars || 0} size="large" />
              <div className="stat-label">Avg. Rating</div>
            </div>
            <div className="stat-item">
              <div className="stat-value positive">{commentInsights.summary?.positiveCount || 0}</div>
              <div className="stat-label">Positive</div>
            </div>
            <div className="stat-item">
              <div className="stat-value negative">{commentInsights.summary?.negativeCount || 0}</div>
              <div className="stat-label">Negative</div>
            </div>
          </div>
          {commentInsights.summary?.overallTone && (
            <div style={{ marginTop: '15px', textAlign: 'center' }}>
              <span className={`tone-badge ${(commentInsights.summary?.overallTone || 'neutral').replace(' ', '-')}`}>
                {commentInsights.summary?.overallTone || 'neutral'}
              </span>
            </div>
          )}
        </div>

        {/* GIFs Overview (Display only - no sentiment) */}
        {gifInfo.total > 0 && (
          <div className="card">
            <h3><span className="card-icon">🎭</span> GIFs Overview</h3>
            <p className="card-subtitle">Visual context only - not used for sentiment</p>
            <div className="stat-grid">
              <div className="stat-item">
                <div className="stat-value">{gifInfo.total || 0}</div>
                <div className="stat-label">GIFs Found</div>
              </div>
            </div>
          </div>
        )}

        {/* Media Overview (Display only - no sentiment) */}
        {mediaInfo.total > 0 && (
          <div className="card">
            <h3><span className="card-icon">🖼️</span> Media Overview</h3>
            <p className="card-subtitle">Visual context only - not used for sentiment</p>
            <div className="stat-grid">
              <div className="stat-item">
                <div className="stat-value">{mediaInfo.total || 0}</div>
                <div className="stat-label">Images Found</div>
              </div>
            </div>
          </div>
        )}

        <div className="card">
          <h3><span className="card-icon">⚡</span> Analysis Stats</h3>
          <div className="engagement-stats">
            <div className="engagement-item">
              <div className="engagement-value">{combined.totalPosts || 0}</div>
              <div className="engagement-label">Total Posts</div>
            </div>
            <div className="engagement-item">
              <div className="engagement-value">{combined.totalCommentsAnalyzed || 0}</div>
              <div className="engagement-label">Comments Analyzed</div>
            </div>
            <div className="engagement-item">
              <div className="engagement-value">{combined.totalGifs || 0}</div>
              <div className="engagement-label">GIFs</div>
            </div>
            <div className="engagement-item">
              <div className="engagement-value">{combined.totalMediaItems || 0}</div>
              <div className="engagement-label">Media Items</div>
            </div>
          </div>
        </div>
      </div>

      {/* Charts Section - Based on COMMENT sentiment */}
      {combined.totalCommentsAnalyzed > 0 && (
        <div className="charts-section">
          <div className="card">
            <h3><span className="card-icon">🥧</span> Comment Sentiment Distribution</h3>
            <div className="chart-container">
              <Doughnut data={commentPieData} options={chartOptions} />
            </div>
          </div>

          <div className="card">
            <h3><span className="card-icon">⭐</span> Comment Star Distribution</h3>
            <div className="chart-container">
              <Bar data={commentStarData} options={barOptions} />
            </div>
          </div>
        </div>
      )}

      {/* AI Analysis */}
      <AIAnalysis analysis={aiAnalysis} />

      {/* Posts with Comments Analysis */}
      <div className="card">
        <h3><span className="card-icon">📝</span> Analyzed Posts ({posts.length})</h3>
        <div className="posts-list">
          {posts.map((post, index) => (
            <div key={post.id || index} className="post-item-expanded">
              <div className="post-main">
                <div className="post-header">
                  <span className="post-author">
                    {post.author?.username || post.author?.full_name || post.username || post.user?.name || `Post #${index + 1}`}
                  </span>
                  <PostMenu postId={post.id} />
                </div>
                <div className="post-content">
                  {post.content || post.text || post.body || (post.media?.length > 0 ? '' : 'No content')}
                </div>
                
                {/* Post Media/Images (Display only - no sentiment) */}
                {post.analyzedMedia && post.analyzedMedia.length > 0 && (
                  <div className="post-media">
                    {post.analyzedMedia.map((media, mediaIndex) => (
                      <div key={media.id || mediaIndex} className="media-item analyzed">
                        {media.media_type === 'image' && (
                          <>
                            <img 
                              src={`http://localhost:8000${media.url}`} 
                              alt={media.blipCaption || media.image_description || 'Post image'} 
                              className="post-image"
                              onError={(e) => { e.target.style.display = 'none'; }}
                            />
                            {/* BLIP Caption */}
                            {media.blipCaption && (
                              <p className="blip-caption">🤖 BLIP: {media.blipCaption}</p>
                            )}
                          </>
                        )}
                        {media.media_type === 'video' && (
                          <video controls className="post-video" src={`http://localhost:8000${media.url}`} />
                        )}
                      </div>
                    ))}
                  </div>
                )}
                
                {/* Fallback for non-analyzed media */}
                {(!post.analyzedMedia || post.analyzedMedia.length === 0) && post.media && post.media.length > 0 && (
                  <div className="post-media">
                    {post.media.map((media, mediaIndex) => (
                      <div key={media.id || mediaIndex} className="media-item">
                        {media.media_type === 'image' && (
                          <>
                            <img 
                              src={`http://localhost:8000${media.url}`} 
                              alt={media.image_description || 'Post image'} 
                              className="post-image"
                              onError={(e) => { e.target.style.display = 'none'; }}
                            />
                            {media.image_description && (
                              <p className="image-description">📷 {media.image_description}</p>
                            )}
                          </>
                        )}
                        {media.media_type === 'video' && (
                          <video controls className="post-video" src={`http://localhost:8000${media.url}`} />
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
              
              {/* Comments with Text Sentiment Analysis */}
              {post.comments && post.comments.length > 0 && (
                <div className="post-comments">
                  <div className="comments-summary">
                    <strong>Comments ({post.comments.length})</strong>
                  </div>
                  <div className="comments-list">
                    {post.comments.map((comment, cIndex) => (
                      <div key={comment.id || cIndex} className="comment-item">
                        <div className="comment-header">
                          <span className="comment-author">
                            {comment.author_username || comment.author?.username || `User ${cIndex + 1}`}
                          </span>
                          {/* Show TEXT sentiment (main sentiment analysis) */}
                          {comment.sentiment && (
                            <div className="comment-sentiment">
                              <StarRating stars={comment.sentiment.stars || 3} size="small" />
                              <span className={`sentiment-badge small ${comment.sentiment.classification || 'neutral'}`}>
                                {comment.sentiment.classification || 'neutral'}
                              </span>
                            </div>
                          )}
                        </div>
                        <div className="comment-content">
                          {comment.content || comment.text || 'No content'}
                        </div>
                        {/* Display GIF (visual context only) */}
                        {comment.gif_url && (
                          <div className="comment-gif">
                            <img 
                              src={comment.gif_url} 
                              alt="Comment GIF" 
                              className="gif-image"
                              onError={(e) => { e.target.style.display = 'none'; }}
                            />
                            {comment.gifAnalysis?.blipCaption && (
                              <p className="blip-caption small">🤖 {comment.gifAnalysis.blipCaption}</p>
                            )}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

// Single Post Results - Comment Text Sentiment Analysis
function SinglePostResults({ data }) {
  const { post, insights, aiAnalysis, blipServiceActive } = data;

  if (!post) {
    return <div className="card"><h3>Post not found</h3></div>;
  }

  const commentInsights = insights?.comments;
  const mediaInfo = insights?.media || {};
  const gifInfo = insights?.gifs || {};
  const comments = post.comments || [];
  const combined = insights?.combined || {};

  // Comment sentiment pie chart (main sentiment)
  const commentPieData = commentInsights ? {
    labels: ['Positive', 'Negative', 'Neutral'],
    datasets: [{
      data: [
        commentInsights.distribution?.positive || 0,
        commentInsights.distribution?.negative || 0,
        commentInsights.distribution?.neutral || 0,
      ],
      backgroundColor: ['#48bb78', '#f56565', '#a0aec0'],
      borderWidth: 0,
    }],
  } : null;

  const chartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: { legend: { position: 'bottom' } },
  };

  return (
    <div className="dashboard single-post-analysis">
      {/* BLIP Service Status */}
      <div className={`blip-status ${blipServiceActive ? 'active' : 'inactive'}`}>
        <span className="blip-dot"></span>
        {blipServiceActive 
          ? '🖼️ BLIP Image Analysis Active' 
          : '⚠️ BLIP Service Offline - Start blip_service for image analysis'}
      </div>

      <div className="card">
        <div className="post-header-single">
          <h3><span className="card-icon">📝</span> Post Content</h3>
          <PostMenu postId={post.id} />
        </div>
        <div className="post-content" style={{ fontSize: '1.1rem', lineHeight: '1.8' }}>
          {post.content || post.text || post.body || (post.analyzedMedia?.length > 0 ? '' : 'No content')}
        </div>
        
        {/* Post Media/Images (Display only - no sentiment) */}
        {post.analyzedMedia && post.analyzedMedia.length > 0 && (
          <div className="post-media single-post-media">
            {post.analyzedMedia.map((media, mediaIndex) => (
              <div key={media.id || mediaIndex} className="media-item analyzed">
                {media.media_type === 'image' && (
                  <>
                    <img 
                      src={`http://localhost:8000${media.url}`} 
                      alt={media.blipCaption || media.image_description || 'Post image'} 
                      className="post-image"
                      onError={(e) => { e.target.style.display = 'none'; }}
                    />
                    {/* BLIP Caption */}
                    {media.blipCaption && (
                      <p className="blip-caption">🤖 BLIP Caption: {media.blipCaption}</p>
                    )}
                  </>
                )}
                {media.media_type === 'video' && (
                  <video controls className="post-video" src={`http://localhost:8000${media.url}`} />
                )}
              </div>
            ))}
          </div>
        )}
        
        <div style={{ marginTop: '15px', color: '#666' }}>
          By: {post.author?.username || post.author?.full_name || post.username || post.user?.name || 'Unknown'}
        </div>
      </div>

      {/* Overall Sentiment Card */}
      {commentInsights && (
        <div className="overall-sentiment-card">
          <div className="overall-sentiment-content">
            <div className="overall-label">🎯 Overall Sentiment for Post #{post.id}</div>
            <div className={`overall-sentiment ${(commentInsights.summary?.overallTone || 'neutral').toLowerCase().replace(' ', '-')}`}>
              {commentInsights.summary?.overallTone || 'Neutral'}
            </div>
            <div className="overall-stats">
              <span>⭐ {(commentInsights.summary?.averageStars || 0).toFixed(1)} avg</span>
              <span>•</span>
              <span>💬 {combined.totalCommentsAnalyzed || 0} comments analyzed</span>
            </div>
          </div>
        </div>
      )}

      <div className="summary-section">
        {/* MAIN: Comment Text Sentiment Overview */}
        {commentInsights && (
          <div className="card main-sentiment-card">
            <h3><span className="card-icon">💬</span> Comments Sentiment (Text Analysis)</h3>
            <p className="card-subtitle">Based on {combined.totalCommentsAnalyzed || 0} comment texts</p>
            <div className="stat-grid">
              <div className="stat-item">
                <div className="stat-value">{combined.totalCommentsAnalyzed || 0}</div>
                <div className="stat-label">Comments Analyzed</div>
              </div>
              <div className="stat-item">
                <StarRating stars={commentInsights.summary?.averageStars || 0} size="large" />
                <div className="stat-label">Avg. Rating</div>
              </div>
              <div className="stat-item">
                <div className="stat-value positive">{commentInsights.summary?.positiveCount || 0}</div>
                <div className="stat-label">Positive</div>
              </div>
              <div className="stat-item">
                <div className="stat-value negative">{commentInsights.summary?.negativeCount || 0}</div>
                <div className="stat-label">Negative</div>
              </div>
            </div>
            {commentInsights.summary?.overallTone && (
              <div style={{ marginTop: '15px', textAlign: 'center' }}>
                <span className={`tone-badge ${(commentInsights.summary?.overallTone || 'neutral').replace(' ', '-')}`}>
                  {commentInsights.summary?.overallTone || 'neutral'}
                </span>
              </div>
            )}
          </div>
        )}

        {/* GIFs Overview (Display only) */}
        {gifInfo.total > 0 && (
          <div className="card">
            <h3><span className="card-icon">🎭</span> GIFs Overview</h3>
            <p className="card-subtitle">Visual context only - not used for sentiment</p>
            <div className="stat-grid">
              <div className="stat-item">
                <div className="stat-value">{gifInfo.total || 0}</div>
                <div className="stat-label">GIFs Found</div>
              </div>
            </div>
          </div>
        )}

        {/* Media Overview (Display only) */}
        {mediaInfo.total > 0 && (
          <div className="card">
            <h3><span className="card-icon">🖼️</span> Media Overview</h3>
            <p className="card-subtitle">Visual context only - not used for sentiment</p>
            <div className="stat-grid">
              <div className="stat-item">
                <div className="stat-value">{mediaInfo.total || 0}</div>
                <div className="stat-label">Images Found</div>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Charts Section for Single Post */}
      {commentInsights && combined.totalCommentsAnalyzed > 0 && (
        <div className="charts-section">
          <div className="card">
            <h3><span className="card-icon">🥧</span> Comment Sentiment Distribution</h3>
            <div className="chart-container">
              <Doughnut data={commentPieData} options={chartOptions} />
            </div>
          </div>

          <div className="card">
            <h3><span className="card-icon">⭐</span> Comment Star Distribution</h3>
            <div className="chart-container">
              <Bar 
                data={{
                  labels: ['1 Star', '2 Stars', '3 Stars', '4 Stars', '5 Stars'],
                  datasets: [{
                    label: 'Comments',
                    data: [
                      commentInsights.starDistribution?.[1] || 0,
                      commentInsights.starDistribution?.[2] || 0,
                      commentInsights.starDistribution?.[3] || 0,
                      commentInsights.starDistribution?.[4] || 0,
                      commentInsights.starDistribution?.[5] || 0,
                    ],
                    backgroundColor: ['#f56565', '#ed8936', '#ecc94b', '#68d391', '#48bb78'],
                    borderRadius: 5,
                  }],
                }} 
                options={{
                  responsive: true,
                  maintainAspectRatio: false,
                  plugins: { legend: { position: 'bottom' } },
                  scales: { y: { beginAtZero: true } },
                }} 
              />
            </div>
          </div>
        </div>
      )}

      {/* AI Analysis */}
      <AIAnalysis analysis={aiAnalysis} />

      {/* Comments with Text Sentiment */}
      {comments.length > 0 && (
        <div className="card">
          <h3><span className="card-icon">💬</span> Comments ({comments.length})</h3>
          <div className="comments-list">
            {comments.map((comment, cIndex) => (
              <div key={comment.id || cIndex} className="comment-item">
                <div className="comment-header">
                  <span className="comment-author">
                    {comment.author_username || comment.author?.username || `User ${cIndex + 1}`}
                  </span>
                  {/* Show TEXT sentiment (main sentiment) */}
                  {comment.sentiment && (
                    <div className="comment-sentiment">
                      <StarRating stars={comment.sentiment.stars || 3} size="small" />
                      <span className={`sentiment-badge small ${comment.sentiment.classification || 'neutral'}`}>
                        {comment.sentiment.classification || 'neutral'}
                      </span>
                    </div>
                  )}
                </div>
                <div className="comment-content">
                  {comment.content || comment.text || 'No content'}
                </div>
                {/* Display GIF (visual context only) */}
                {comment.gif_url && (
                  <div className="comment-gif">
                    <img 
                      src={comment.gif_url} 
                      alt="Comment GIF" 
                      className="gif-image"
                      onError={(e) => { e.target.style.display = 'none'; }}
                    />
                    {comment.gifAnalysis?.blipCaption && (
                      <p className="blip-caption small">🤖 {comment.gifAnalysis.blipCaption}</p>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
