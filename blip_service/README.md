# BLIP Image Captioning Service

This service uses the BLIP (Bootstrapped Language-Image Pre-training) model to analyze images and GIFs, generating captions that are then used for sentiment analysis.

## Setup

1. **Create a virtual environment** (recommended):
   ```bash
   cd blip_service
   python -m venv venv
   
   # Windows
   .\venv\Scripts\activate
   
   # Linux/Mac
   source venv/bin/activate
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

   Note: PyTorch installation may vary based on your system. Visit https://pytorch.org for the correct command.

3. **Run the service**:
   ```bash
   python app.py
   ```

   The service will start on `http://localhost:5000`

## First Run

On the first run, the BLIP model will be downloaded from Hugging Face (~1GB). This may take a few minutes depending on your internet connection.

## API Endpoints

### Health Check
```
GET /health
```
Returns the service status and device (CPU/CUDA).

### Single Image Caption
```
POST /caption
Content-Type: application/json

{
  "url": "http://localhost:8000/uploads/files/image.jpg"
}
```

### Batch Captioning
```
POST /caption/batch
Content-Type: application/json

{
  "urls": [
    "http://localhost:8000/uploads/files/image1.jpg",
    "http://localhost:8000/uploads/files/image2.jpg"
  ]
}
```

## GPU Support

If you have a CUDA-compatible GPU, the service will automatically use it for faster inference. Install PyTorch with CUDA support:

```bash
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu118
```

## Integration

The Node.js backend automatically checks if this service is running and uses it for:
- Analyzing images in posts
- Analyzing GIFs in comments
- Generating captions for sentiment analysis

If the BLIP service is not running, the frontend will show a warning and skip image/GIF analysis.
