from flask import Flask, request, jsonify
from flask_cors import CORS
from transformers import BlipProcessor, BlipForConditionalGeneration
from PIL import Image
import requests
import torch
import io
import os

app = Flask(__name__)
CORS(app)

# Load BLIP model (will download on first run)
print("Loading BLIP model... This may take a few minutes on first run.")
processor = BlipProcessor.from_pretrained("Salesforce/blip-image-captioning-base")
model = BlipForConditionalGeneration.from_pretrained("Salesforce/blip-image-captioning-base")

# Use GPU if available
device = "cuda" if torch.cuda.is_available() else "cpu"
model = model.to(device)
print(f"BLIP model loaded on {device}")

def get_image_from_url(url):
    """Fetch image from URL and return PIL Image"""
    try:
        # Handle relative URLs from the social media API
        if url.startswith('/'):
            url = f"http://localhost:8000{url}"
        
        headers = {'User-Agent': 'Mozilla/5.0'}
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        
        image = Image.open(io.BytesIO(response.content)).convert('RGB')
        return image
    except Exception as e:
        print(f"Error fetching image from {url}: {e}")
        return None

def generate_caption(image):
    """Generate caption for an image using BLIP"""
    try:
        # Prepare image for model
        inputs = processor(image, return_tensors="pt").to(device)
        
        # Generate caption
        with torch.no_grad():
            output = model.generate(**inputs, max_length=100, num_beams=5)
        
        caption = processor.decode(output[0], skip_special_tokens=True)
        return caption
    except Exception as e:
        print(f"Error generating caption: {e}")
        return None

@app.route('/health', methods=['GET'])
def health():
    return jsonify({"status": "healthy", "model": "BLIP", "device": device})

@app.route('/caption', methods=['POST'])
def caption_image():
    """Generate caption for an image URL"""
    data = request.json
    
    if not data or 'url' not in data:
        return jsonify({"error": "No URL provided"}), 400
    
    url = data['url']
    
    # Fetch image
    image = get_image_from_url(url)
    if image is None:
        return jsonify({"error": "Failed to fetch image", "url": url}), 400
    
    # Generate caption
    caption = generate_caption(image)
    if caption is None:
        return jsonify({"error": "Failed to generate caption"}), 500
    
    return jsonify({
        "success": True,
        "url": url,
        "caption": caption
    })

@app.route('/caption/batch', methods=['POST'])
def caption_batch():
    """Generate captions for multiple image URLs"""
    data = request.json
    
    if not data or 'urls' not in data:
        return jsonify({"error": "No URLs provided"}), 400
    
    urls = data['urls']
    results = []
    
    for url in urls:
        image = get_image_from_url(url)
        if image:
            caption = generate_caption(image)
            results.append({
                "url": url,
                "caption": caption or "Unable to generate caption",
                "success": caption is not None
            })
        else:
            results.append({
                "url": url,
                "caption": None,
                "success": False,
                "error": "Failed to fetch image"
            })
    
    return jsonify({
        "success": True,
        "results": results
    })

if __name__ == '__main__':
    print("Starting BLIP Image Captioning Service on port 5000...")
    app.run(host='0.0.0.0', port=5000, debug=False)
