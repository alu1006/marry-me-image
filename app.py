"""
圖床服務 - Image Hosting with URL Shortener
Domain: 20260207-marry.me
"""

from flask import Flask, request, jsonify, send_from_directory, redirect, render_template
from flask_cors import CORS
import os
import hashlib
import string
import random
from datetime import datetime
from werkzeug.utils import secure_filename
import json

app = Flask(__name__)
CORS(app)

# 配置
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'uploads')
DATA_FILE = os.path.join(os.path.dirname(__file__), 'data.json')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp', 'svg', 'ico'}
MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_CONTENT_LENGTH

# 確保上傳資料夾存在
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# 載入或初始化資料
def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {'images': {}, 'urls': {}}

def save_data(data):
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def generate_short_code(length=6):
    """生成隨機短碼"""
    chars = string.ascii_letters + string.digits
    return ''.join(random.choice(chars) for _ in range(length))

def get_unique_short_code(data):
    """確保短碼唯一"""
    while True:
        code = generate_short_code()
        if code not in data['urls']:
            return code

@app.route('/')
def index():
    return send_from_directory('static', 'index.html')

@app.route('/static/<path:filename>')
def serve_static(filename):
    return send_from_directory('static', filename)

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': '沒有檔案'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': '沒有選擇檔案'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'error': '不支援的檔案格式'}), 400
    
    data = load_data()
    
    # 安全的檔案名稱
    original_filename = secure_filename(file.filename)
    ext = original_filename.rsplit('.', 1)[1].lower()
    
    # 生成唯一檔名（使用時間戳 + 隨機碼）
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    random_suffix = generate_short_code(4)
    new_filename = f"{timestamp}_{random_suffix}.{ext}"
    
    # 儲存檔案
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], new_filename)
    file.save(filepath)
    
    # 生成短碼
    short_code = get_unique_short_code(data)
    
    # 儲存記錄
    image_info = {
        'original_name': original_filename,
        'filename': new_filename,
        'short_code': short_code,
        'upload_time': datetime.now().isoformat(),
        'size': os.path.getsize(filepath)
    }
    
    data['images'][new_filename] = image_info
    data['urls'][short_code] = new_filename
    save_data(data)
    
    # 回傳結果
    base_url = request.host_url.rstrip('/')
    return jsonify({
        'success': True,
        'short_code': short_code,
        'short_url': f"{base_url}/i/{short_code}",
        'direct_url': f"{base_url}/img/{new_filename}",
        'markdown': f"![image]({base_url}/i/{short_code})",
        'html': f'<img src="{base_url}/i/{short_code}" alt="image">',
        'filename': new_filename,
        'original_name': original_filename
    })

@app.route('/i/<short_code>')
def redirect_image(short_code):
    """短網址重導向到圖片"""
    data = load_data()
    if short_code in data['urls']:
        filename = data['urls'][short_code]
        return send_from_directory(app.config['UPLOAD_FOLDER'], filename)
    return jsonify({'error': '找不到圖片'}), 404

@app.route('/img/<filename>')
def serve_image(filename):
    """直接存取圖片"""
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

@app.route('/list')
def list_images():
    """列出所有圖片"""
    data = load_data()
    images = []
    base_url = request.host_url.rstrip('/')
    
    for filename, info in data['images'].items():
        images.append({
            **info,
            'short_url': f"{base_url}/i/{info['short_code']}",
            'direct_url': f"{base_url}/img/{filename}"
        })
    
    # 按上傳時間排序（最新的在前）
    images.sort(key=lambda x: x['upload_time'], reverse=True)
    return jsonify({'images': images})

@app.route('/delete/<short_code>', methods=['DELETE'])
def delete_image(short_code):
    """刪除圖片"""
    data = load_data()
    if short_code not in data['urls']:
        return jsonify({'error': '找不到圖片'}), 404
    
    filename = data['urls'][short_code]
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    
    # 刪除檔案
    if os.path.exists(filepath):
        os.remove(filepath)
    
    # 刪除記錄
    del data['images'][filename]
    del data['urls'][short_code]
    save_data(data)
    
    return jsonify({'success': True, 'message': '已刪除'})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5050, debug=True)
