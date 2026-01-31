"""
圖床服務 - Image Hosting with URL Shortener
Domain: 20260207-marry.me
Storage: Cloudflare R2
"""

from flask import Flask, request, jsonify, send_from_directory, redirect
from flask_cors import CORS
import os
import hashlib
import string
import random
from datetime import datetime
from werkzeug.utils import secure_filename
import json
import boto3
from botocore.config import Config

app = Flask(__name__)
CORS(app)

# ===== 配置 =====
# Cloudflare R2 設定（從環境變數讀取）
R2_ACCOUNT_ID = os.environ.get('R2_ACCOUNT_ID', '')
R2_ACCESS_KEY_ID = os.environ.get('R2_ACCESS_KEY_ID', '')
R2_SECRET_ACCESS_KEY = os.environ.get('R2_SECRET_ACCESS_KEY', '')
R2_BUCKET_NAME = os.environ.get('R2_BUCKET_NAME', 'marry-me-images')
R2_PUBLIC_URL = os.environ.get('R2_PUBLIC_URL', '')  # 例如: https://pub-xxx.r2.dev 或自訂網域

# 本地備用（開發用）
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'uploads')
DATA_FILE = os.path.join(os.path.dirname(__file__), 'data.json')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp', 'svg', 'ico'}
MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_CONTENT_LENGTH

# 確保上傳資料夾存在
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ===== R2 Client =====
def get_r2_client():
    """取得 R2 客戶端"""
    if not all([R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY]):
        return None
    
    return boto3.client(
        's3',
        endpoint_url=f'https://{R2_ACCOUNT_ID}.r2.cloudflarestorage.com',
        aws_access_key_id=R2_ACCESS_KEY_ID,
        aws_secret_access_key=R2_SECRET_ACCESS_KEY,
        config=Config(signature_version='s3v4'),
        region_name='auto'
    )

def is_r2_enabled():
    """檢查 R2 是否已設定"""
    return all([R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_PUBLIC_URL])

# ===== 資料管理 =====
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

def get_content_type(filename):
    """根據副檔名取得 Content-Type"""
    ext = filename.rsplit('.', 1)[1].lower()
    content_types = {
        'png': 'image/png',
        'jpg': 'image/jpeg',
        'jpeg': 'image/jpeg',
        'gif': 'image/gif',
        'webp': 'image/webp',
        'svg': 'image/svg+xml',
        'ico': 'image/x-icon'
    }
    return content_types.get(ext, 'application/octet-stream')

# ===== Routes =====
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
    
    # 生成唯一檔名
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    random_suffix = generate_short_code(4)
    new_filename = f"{timestamp}_{random_suffix}.{ext}"
    
    # 生成短碼
    short_code = get_unique_short_code(data)
    
    # 決定儲存方式
    if is_r2_enabled():
        # 上傳到 R2
        try:
            r2 = get_r2_client()
            file_content = file.read()
            
            r2.put_object(
                Bucket=R2_BUCKET_NAME,
                Key=new_filename,
                Body=file_content,
                ContentType=get_content_type(new_filename)
            )
            
            # R2 公開 URL
            image_url = f"{R2_PUBLIC_URL.rstrip('/')}/{new_filename}"
            file_size = len(file_content)
            storage_type = 'r2'
            
        except Exception as e:
            return jsonify({'error': f'R2 上傳失敗: {str(e)}'}), 500
    else:
        # 本地儲存（開發用）
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], new_filename)
        file.save(filepath)
        image_url = None  # 使用本地路由
        file_size = os.path.getsize(filepath)
        storage_type = 'local'
    
    # 儲存記錄
    image_info = {
        'original_name': original_filename,
        'filename': new_filename,
        'short_code': short_code,
        'upload_time': datetime.now().isoformat(),
        'size': file_size,
        'storage': storage_type,
        'r2_url': image_url if storage_type == 'r2' else None
    }
    
    data['images'][new_filename] = image_info
    data['urls'][short_code] = new_filename
    save_data(data)
    
    # 回傳結果
    base_url = request.host_url.rstrip('/')
    short_url = f"{base_url}/i/{short_code}"
    
    # 如果是 R2，直接連結到 R2
    if storage_type == 'r2':
        direct_url = image_url
    else:
        direct_url = f"{base_url}/img/{new_filename}"
    
    return jsonify({
        'success': True,
        'short_code': short_code,
        'short_url': short_url,
        'direct_url': direct_url,
        'markdown': f"![image]({short_url})",
        'html': f'<img src="{short_url}" alt="image">',
        'filename': new_filename,
        'original_name': original_filename,
        'storage': storage_type
    })

@app.route('/i/<short_code>')
def redirect_image(short_code):
    """短網址重導向到圖片"""
    data = load_data()
    if short_code not in data['urls']:
        return jsonify({'error': '找不到圖片'}), 404
    
    filename = data['urls'][short_code]
    image_info = data['images'].get(filename, {})
    
    # 如果是 R2 儲存，重導向到 R2 URL
    if image_info.get('storage') == 'r2' and image_info.get('r2_url'):
        return redirect(image_info['r2_url'])
    
    # 否則從本地提供
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

@app.route('/img/<filename>')
def serve_image(filename):
    """直接存取圖片（本地儲存用）"""
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

@app.route('/list')
def list_images():
    """列出所有圖片"""
    data = load_data()
    images = []
    base_url = request.host_url.rstrip('/')
    
    for filename, info in data['images'].items():
        short_url = f"{base_url}/i/{info['short_code']}"
        
        # 決定預覽 URL
        if info.get('storage') == 'r2' and info.get('r2_url'):
            preview_url = info['r2_url']
        else:
            preview_url = f"{base_url}/img/{filename}"
        
        images.append({
            **info,
            'short_url': short_url,
            'direct_url': preview_url,
            'preview_url': preview_url
        })
    
    # 按上傳時間排序
    images.sort(key=lambda x: x['upload_time'], reverse=True)
    return jsonify({'images': images, 'storage_mode': 'r2' if is_r2_enabled() else 'local'})

@app.route('/delete/<short_code>', methods=['DELETE'])
def delete_image(short_code):
    """刪除圖片"""
    data = load_data()
    if short_code not in data['urls']:
        return jsonify({'error': '找不到圖片'}), 404
    
    filename = data['urls'][short_code]
    image_info = data['images'].get(filename, {})
    
    # 從 R2 刪除
    if image_info.get('storage') == 'r2' and is_r2_enabled():
        try:
            r2 = get_r2_client()
            r2.delete_object(Bucket=R2_BUCKET_NAME, Key=filename)
        except Exception as e:
            print(f"R2 刪除失敗: {e}")
    
    # 從本地刪除
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    if os.path.exists(filepath):
        os.remove(filepath)
    
    # 刪除記錄
    del data['images'][filename]
    del data['urls'][short_code]
    save_data(data)
    
    return jsonify({'success': True, 'message': '已刪除'})

@app.route('/status')
def status():
    """檢查服務狀態"""
    return jsonify({
        'r2_enabled': is_r2_enabled(),
        'r2_bucket': R2_BUCKET_NAME if is_r2_enabled() else None,
        'r2_public_url': R2_PUBLIC_URL if is_r2_enabled() else None
    })

if __name__ == '__main__':
    print(f"🖼️  圖床服務啟動中...")
    print(f"📦 儲存模式: {'Cloudflare R2' if is_r2_enabled() else '本地儲存 (開發模式)'}")
    if is_r2_enabled():
        print(f"🪣 R2 Bucket: {R2_BUCKET_NAME}")
        print(f"🌐 R2 公開 URL: {R2_PUBLIC_URL}")
    app.run(host='0.0.0.0', port=5050, debug=True)
